"""Reporters — turn screening + scores into readable, sourced output.

Outputs:
- Per-token due-diligence memo (Markdown + JSON). Every figure carries the
  source it came from (CoinGecko endpoint or Solana RPC call) and the memo
  states plainly which data could NOT be obtained — an honest memo beats a
  complete-looking fabricated one.
- Daily brief (Markdown): top candidates, notable rejects with reasons,
  screening rules used, and any degradation notes (e.g. megafilter skipped).
- "Why did it move?" notes comparing two pool snapshots (watch loop).

All market data shown is attributed to CoinGecko.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

from .coingecko_client import Pool
from .scoring import ScoreResult
from .screening import (
    MIN_RESERVE_USD,
    TOP10_CONCENTRATION_CEILING_PCT,
    Candidate,
    ScreenResult,
)

ATTRIBUTION = "Market and on-chain data by CoinGecko API (https://www.coingecko.com/en/api)."


def _money(value: float | None) -> str:
    return f"${value:,.0f}" if value is not None else "n/a"


def _pct(value: float | None) -> str:
    return f"{value:.1f}%" if value is not None else "n/a"


# ---------------------------------------------------------------------------
# Memo
# ---------------------------------------------------------------------------


def memo_dict(
    candidate: Candidate,
    screen: ScreenResult,
    score: ScoreResult | None,
    generated_at: datetime,
) -> dict[str, Any]:
    pool = candidate.pool
    mint_info = candidate.mint_info
    top1, top10, conc_source = candidate.concentration()
    return {
        "token": {
            "mint": candidate.mint,
            "symbol": candidate.symbol,
            "name": (candidate.token_info.name if candidate.token_info else None)
            or (pool.base_token.name if pool else None),
        },
        "generated_at": generated_at.isoformat(),
        "discovery_source": candidate.discovery,
        "screening": {
            "kept": screen.kept,
            "drop_reasons": screen.drop_reasons,
            "flags": screen.flags,
        },
        "score": None
        if score is None
        else {
            "total": score.total,
            "verdict": score.verdict,
            "components": [
                {
                    "name": comp.name,
                    "points": comp.points,
                    "max_points": comp.max_points,
                    "reason": comp.reason,
                }
                for comp in score.components
            ],
        },
        "coingecko": {
            "pool_address": pool.address if pool else None,
            "pool_name": pool.name if pool else None,
            "dex": pool.dex_id if pool else None,
            "pool_created_at": pool.created_at.isoformat()
            if pool and pool.created_at
            else None,
            "reserve_in_usd": pool.reserve_in_usd if pool else None,
            "fdv_usd": pool.fdv_usd if pool else None,
            "market_cap_usd": pool.market_cap_usd if pool else None,
            "base_token_price_usd": pool.base_token_price_usd if pool else None,
            "price_change_pct": pool.price_change_pct if pool else {},
            "volume_usd": pool.volume_usd if pool else {},
            "token_price_usd": candidate.token_info.price_usd
            if candidate.token_info
            else None,
            "token_total_supply": candidate.token_info.total_supply
            if candidate.token_info
            else None,
            "gt_score": candidate.token_info.gt_score
            if candidate.token_info
            else None,
        },
        "solana_rpc": {
            "authorities_known": bool(mint_info and mint_info.authorities_known),
            "mint_authority": mint_info.mint_authority if mint_info else None,
            "freeze_authority": mint_info.freeze_authority if mint_info else None,
            "decimals": mint_info.decimals if mint_info else None,
            "supply_ui": mint_info.supply_ui if mint_info else None,
            "error": mint_info.error if mint_info else "not fetched",
            "largest_accounts_error": candidate.largest.error
            if candidate.largest
            else None,
        },
        "concentration": {
            "top1_pct": top1,
            "top10_pct": top10,
            "source": conc_source,
            "supply_denominator_source": candidate.supply_denominator_source,
        },
        "attribution": ATTRIBUTION,
    }


def render_memo(
    candidate: Candidate,
    screen: ScreenResult,
    score: ScoreResult | None,
    generated_at: datetime,
) -> str:
    data = memo_dict(candidate, screen, score, generated_at)
    pool = candidate.pool
    lines: list[str] = []
    lines.append(f"# Due-diligence memo — {data['token']['symbol']} ({data['token']['name'] or 'unknown name'})")
    lines.append("")
    lines.append(f"- **Mint:** `{data['token']['mint']}`")
    lines.append(f"- **Generated:** {generated_at.isoformat()} (all figures as of this moment)")
    lines.append(f"- **Discovered via:** CoinGecko {candidate.discovery}")
    if pool is not None:
        lines.append(
            f"- **Pool:** {pool.name or pool.address} on {pool.dex_id or 'unknown DEX'} "
            f"(`{pool.address}`)"
        )
    lines.append("")
    lines.append("## Screening")
    if screen.kept:
        lines.append("**Kept** — no hard rule triggered.")
    else:
        lines.append("**DROPPED** by hard rules:")
        for reason in screen.drop_reasons:
            lines.append(f"- {reason}")
    for flag in screen.flags:
        lines.append(f"- ⚠️ {flag}")
    lines.append("")
    lines.append("## Score")
    if score is None:
        lines.append("Not scored (dropped at screening).")
    else:
        lines.append(f"**{score.total:.0f}/100 — {score.verdict}**")
        lines.append("")
        for comp in score.components:
            lines.append(f"- **{comp.name}** {comp.points:.0f}/{comp.max_points:.0f} — {comp.reason}")
    lines.append("")
    lines.append("## Market data (CoinGecko)")
    if pool is None:
        lines.append("No pool context available for this memo.")
    else:
        lines.append(f"- Liquidity (reserve_in_usd): {_money(pool.reserve_in_usd)}")
        lines.append(f"- FDV: {_money(pool.fdv_usd)} · Market cap: {_money(pool.market_cap_usd)}")
        lines.append(f"- Base token price: {pool.base_token_price_usd if pool.base_token_price_usd is not None else 'n/a'} USD")
        lines.append(f"- Volume h24: {_money(pool.volume_usd.get('h24'))} · h24 trades: {pool.tx_count('h24') if pool.tx_count('h24') is not None else 'n/a'}")
        change = pool.price_change_pct.get("h24")
        lines.append(f"- Price change h24: {change:+.1f}% " if change is not None else "- Price change h24: n/a")
        lines.append(f"- Pool created: {pool.created_at.isoformat() if pool.created_at else 'n/a'}")
    lines.append("")
    lines.append("## On-chain cross-check (Solana RPC)")
    mint_info = candidate.mint_info
    if mint_info is None:
        lines.append("Not fetched in this run.")
    elif not mint_info.authorities_known:
        lines.append(f"Unavailable: {mint_info.error or 'unknown error'}")
    else:
        lines.append(f"- Mint authority: {mint_info.mint_authority or 'renounced (null)'}")
        lines.append(f"- Freeze authority: {mint_info.freeze_authority or 'renounced (null)'}")
        if mint_info.supply_ui:
            lines.append(f"- Supply: {mint_info.supply_ui:,.0f} (decimals {mint_info.decimals}, Solana RPC)")
        elif candidate.token_info and candidate.token_info.total_supply:
            lines.append(
                "- Supply: mint account reports 0 (Solana RPC); CoinGecko aggregated "
                f"total_supply = {candidate.token_info.total_supply:,.0f} raw units"
            )
        else:
            lines.append("- Supply: n/a")
    top1, top10, source = candidate.concentration()
    if top10 is not None:
        denom = (
            f" Supply denominator: {candidate.supply_denominator_source}."
            if candidate.supply_denominator_source
            else ""
        )
        lines.append(
            f"- Holder concentration: top-1 {_pct(top1)}, top-10 {_pct(top10)} ({source}). "
            f"Caveat: the largest account is often the DEX pool vault itself.{denom}"
        )
    else:
        why = (
            f" ({candidate.largest.error})"
            if candidate.largest and candidate.largest.error
            else ""
        )
        lines.append(
            f"- Holder concentration: unavailable from both CoinGecko and Solana RPC{why}."
        )
    lines.append("")
    lines.append(f"_{ATTRIBUTION}_")
    lines.append("")
    return "\n".join(lines)


def write_memo(
    out_dir: Path,
    candidate: Candidate,
    screen: ScreenResult,
    score: ScoreResult | None,
    generated_at: datetime,
) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"memo_{candidate.symbol}_{candidate.mint[:8]}"
    md_path = out_dir / f"{stem}.md"
    json_path = out_dir / f"{stem}.json"
    md_path.write_text(render_memo(candidate, screen, score, generated_at))
    json_path.write_text(
        json.dumps(memo_dict(candidate, screen, score, generated_at), indent=2)
    )
    return md_path, json_path


# ---------------------------------------------------------------------------
# Daily brief
# ---------------------------------------------------------------------------


def render_daily_brief(
    entries: list[tuple[ScreenResult, ScoreResult | None]],
    generated_at: datetime,
    *,
    discovery_note: str | None = None,
) -> str:
    kept = [(s, sc) for s, sc in entries if s.kept]
    dropped = [(s, sc) for s, sc in entries if not s.kept]
    kept.sort(key=lambda pair: pair[1].total if pair[1] else 0.0, reverse=True)
    lines: list[str] = []
    lines.append(f"# LongTail Scout — daily brief {generated_at.date().isoformat()}")
    lines.append("")
    lines.append(
        f"Scanned {len(entries)} candidate(s): {len(kept)} kept, {len(dropped)} dropped. "
        f"Rules: liquidity floor ${_money(MIN_RESERVE_USD)}, live mint/freeze authority = drop, "
        f"top-10 concentration ceiling {TOP10_CONCENTRATION_CEILING_PCT:.0f}%."
    )
    if discovery_note:
        lines.append(f"\n> Note: {discovery_note}")
    lines.append("")
    lines.append("## Top candidates")
    if not kept:
        lines.append("None survived screening in this run.")
    for screen, score in kept[:10]:
        cand = screen.candidate
        total = f"{score.total:.0f}/100" if score else "unscored"
        lines.append(
            f"- **{cand.symbol}** ({total}, {score.verdict if score else '—'}) — "
            f"liquidity {_money(cand.pool.reserve_in_usd if cand.pool else None)}, "
            f"mint `{cand.mint}`"
        )
        if score:
            for reason in score.reasons():
                lines.append(f"  - {reason}")
        for flag in screen.flags:
            lines.append(f"  - ⚠️ {flag}")
    lines.append("")
    lines.append("## Notable rejects")
    if not dropped:
        lines.append("Nothing was dropped in this run.")
    for screen, _ in dropped[:10]:
        cand = screen.candidate
        first = screen.drop_reasons[0] if screen.drop_reasons else "dropped"
        lines.append(f"- **{cand.symbol}** (`{cand.mint}`) — {first}")
    lines.append("")
    lines.append(f"_{ATTRIBUTION}_")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Watch: "why did it move?"
# ---------------------------------------------------------------------------


def explain_move(before: Pool, after: Pool, threshold_pct: float = 20.0) -> str | None:
    """Explain a sharp price move using only the two snapshots' own numbers.

    Returns None when the move is below the threshold. Every claim in the
    note is arithmetic on the snapshots — no external narrative is invented.
    """
    p0, p1 = before.base_token_price_usd, after.base_token_price_usd
    if not p0 or p1 is None:
        return None
    change_pct = (p1 - p0) / p0 * 100.0
    if abs(change_pct) < threshold_pct:
        return None
    direction = "up" if change_pct > 0 else "down"
    parts = [
        f"{after.base_token.symbol or after.name or after.base_mint} moved "
        f"{direction} {change_pct:+.1f}% ({p0} → {p1} USD, CoinGecko pool price)"
    ]
    v0, v1 = before.volume_usd.get("m5"), after.volume_usd.get("m5")
    if v0 and v1:
        parts.append(f"5m volume changed {v1 / v0:.1f}x (${v0:,.0f} → ${v1:,.0f})")
    t0, t1 = before.transactions.get("m5") or {}, after.transactions.get("m5") or {}
    b0, s0 = t0.get("buys"), t0.get("sells")
    b1, s1 = t1.get("buys"), t1.get("sells")
    if None not in (b0, s0, b1, s1):
        parts.append(
            f"5m flow flipped from {b0} buys/{s0} sells to {b1} buys/{s1} sells"
        )
    r0, r1 = before.reserve_in_usd, after.reserve_in_usd
    if r0 and r1:
        parts.append(f"liquidity ${r0:,.0f} → ${r1:,.0f} over the same window")
    return "; ".join(parts) + "."
