"""Scoring engine — deterministic, rule-based, fully explainable.

Score 0–100 across five components (weights in parentheses):
- Liquidity depth (25)        — CoinGecko reserve_in_usd, log scale
- Trading activity (20)       — CoinGecko h24 volume/reserve + tx count
- Holder distribution (20)    — CoinGecko top_holders, Solana RPC fallback
- Authority safety (20)       — Solana RPC mint/freeze authority state
- Age & stability (15)        — CoinGecko pool age + price-move sanity

Every component returns its points AND a human-readable reason containing the
actual numbers and the source they came from. Missing data earns a low,
explicitly-flagged neutral value — it is never guessed or invented. Given the
same inputs (and the same `now`), the score is always identical.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

from .screening import Candidate


@dataclass
class Component:
    name: str
    points: float
    max_points: float
    reason: str


@dataclass
class ScoreResult:
    total: float
    verdict: str
    components: list[Component] = field(default_factory=list)

    def reasons(self) -> list[str]:
        return [f"{c.name}: {c.reason}" for c in self.components]


def _verdict(total: float) -> str:
    if total >= 70:
        return "priority review"
    if total >= 45:
        return "watch"
    return "pass"


def _liquidity(c: Candidate) -> Component:
    pool = c.pool
    reserve = pool.reserve_in_usd if pool else None
    if reserve is None:
        return Component(
            "Liquidity", 0.0, 25.0,
            "no reserve_in_usd reported by CoinGecko — scored 0, not guessed",
        )
    # Log scale: $1k -> 0 pts, $1M -> full 25 pts.
    frac = (math.log10(max(reserve, 1.0)) - 3.0) / 3.0
    points = round(25.0 * min(1.0, max(0.0, frac)), 1)
    return Component(
        "Liquidity", points, 25.0,
        f"reserve_in_usd ${reserve:,.0f} (CoinGecko onchain pool data), "
        "log-scaled $1k→$1M",
    )


def _activity(c: Candidate) -> Component:
    pool = c.pool
    if pool is None:
        return Component("Activity", 0.0, 20.0, "no pool context — scored 0")
    volume = pool.volume_usd.get("h24")
    reserve = pool.reserve_in_usd
    txs = pool.tx_count("h24")
    parts: list[str] = []
    points = 0.0
    if volume is not None and reserve:
        ratio = volume / reserve
        # Turnover: 0x -> 0 pts, >=3x daily turnover -> full 12 pts.
        points += 12.0 * min(1.0, ratio / 3.0)
        parts.append(
            f"h24 volume ${volume:,.0f} = {ratio:.2f}x reserve (CoinGecko)"
        )
    else:
        parts.append("h24 volume/reserve unavailable from CoinGecko")
    if txs is not None:
        # Trade count: 0 -> 0 pts, >=1000 h24 trades -> full 8 pts (log-ish).
        points += 8.0 * min(1.0, math.log10(txs + 1) / 3.0)
        parts.append(f"{txs} trades in h24 (CoinGecko transactions)")
    else:
        parts.append("h24 trade count unavailable from CoinGecko")
    return Component("Activity", round(points, 1), 20.0, "; ".join(parts))


def _distribution(c: Candidate) -> Component:
    top1, top10, source = c.concentration()
    if top10 is None:
        return Component(
            "Distribution", 8.0, 20.0,
            "holder concentration unavailable from CoinGecko and Solana RPC — "
            "neutral 8/20, flagged as unknown rather than assumed safe",
        )
    # top-10 share: <=30% -> full marks, >=90% -> 0.
    frac = (90.0 - top10) / 60.0
    points = round(20.0 * min(1.0, max(0.0, frac)), 1)
    top1_txt = f"top-1 {top1:.1f}%, " if top1 is not None else ""
    return Component(
        "Distribution", points, 20.0,
        f"{top1_txt}top-10 accounts hold {top10:.1f}% of supply ({source}); "
        "note the largest account is often the DEX pool vault itself",
    )


def _authority(c: Candidate) -> Component:
    info = c.mint_info
    if info is None or not info.authorities_known:
        detail = info.error if info and info.error else "no RPC data"
        return Component(
            "Authority safety", 8.0, 20.0,
            f"mint/freeze authority could not be verified on-chain ({detail}) — "
            "neutral 8/20, unverified is not treated as safe",
        )
    points = 0.0
    parts: list[str] = []
    if info.mint_authority is None:
        points += 10.0
        parts.append("mint authority renounced (null on-chain)")
    else:
        parts.append(f"mint authority LIVE: {info.mint_authority}")
    if info.freeze_authority is None:
        points += 10.0
        parts.append("freeze authority renounced (null on-chain)")
    else:
        parts.append(f"freeze authority LIVE: {info.freeze_authority}")
    return Component(
        "Authority safety", points, 20.0,
        "; ".join(parts) + " (Solana RPC getAccountInfo)",
    )


def _age_stability(c: Candidate, now: datetime) -> Component:
    pool = c.pool
    if pool is None:
        return Component("Age & stability", 0.0, 15.0, "no pool context — scored 0")
    age = pool.age_hours(now)
    if age is None:
        return Component(
            "Age & stability", 5.0, 15.0,
            "pool_created_at missing from CoinGecko data — neutral 5/15",
        )
    if age < 1:
        points, band = 3.0, "under 1h old — brand new, highest risk band"
    elif age < 6:
        points, band = 7.0, "1–6h old"
    elif age < 24:
        points, band = 11.0, "6–24h old"
    else:
        points, band = 15.0, "over 24h old — survived its first day"
    reason = f"pool age {age:.1f}h ({band}, CoinGecko pool_created_at)"
    change = pool.price_change_pct.get("h24")
    if change is not None and abs(change) > 500:
        points = max(0.0, points - 5.0)
        reason += (
            f"; h24 price change {change:+.0f}% is extreme (>500%) — "
            "5 points deducted for instability (CoinGecko)"
        )
    return Component("Age & stability", round(points, 1), 15.0, reason)


def score_candidate(c: Candidate, now: datetime) -> ScoreResult:
    components = [
        _liquidity(c),
        _activity(c),
        _distribution(c),
        _authority(c),
        _age_stability(c, now),
    ]
    total = round(sum(comp.points for comp in components), 1)
    return ScoreResult(total=total, verdict=_verdict(total), components=components)
