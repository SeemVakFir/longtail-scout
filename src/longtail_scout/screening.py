"""Screening pipeline.

Flow: pool discovery (CoinGecko megafilter when an Analyst key is present,
plain new_pools feed otherwise) -> cheap pool-only rules -> Solana RPC
enrichment -> hard risk rules -> survivors that go on to scoring.

Hard rules drop a candidate immediately, always with a recorded reason:
- liquidity (reserve_in_usd) below the floor
- mint authority still live on-chain (creator can print more supply)
- freeze authority still live on-chain (creator can freeze holder accounts)
- extreme holder concentration (top-10 accounts above the ceiling)

When the RPC cross-check is unavailable the authority rules are NOT guessed:
the candidate survives with an explicit "authority unverified" flag and the
scoring engine docks confidence for it. No invented numbers, ever.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime

from .coingecko_client import (
    CoinGeckoClient,
    CoinGeckoError,
    HolderStat,
    MegafilterUnavailable,
    Pool,
    TokenInfo,
)
from .solana_rpc import LargestAccounts, MintInfo, SolanaRpcClient

log = logging.getLogger(__name__)

# Screening thresholds (also shown in every brief so the rules are auditable).
MIN_RESERVE_USD = 5_000.0
TOP10_CONCENTRATION_CEILING_PCT = 95.0


@dataclass
class Candidate:
    """One token/pool under evaluation, with everything we know about it."""

    pool: Pool | None
    token_info: TokenInfo | None = None
    holders: HolderStat | None = None  # from CoinGecko top_holders
    mint_info: MintInfo | None = None  # from Solana RPC
    largest: LargestAccounts | None = None  # from Solana RPC
    discovery: str = "new_pools"  # or "megafilter"
    supply_denominator_source: str | None = None  # where the % denominator came from

    @property
    def mint(self) -> str:
        if self.pool is not None:
            return self.pool.base_mint
        if self.token_info is not None:
            return self.token_info.address
        if self.mint_info is not None:
            return self.mint_info.mint
        return ""

    @property
    def symbol(self) -> str:
        if self.token_info and self.token_info.symbol:
            return self.token_info.symbol
        if self.pool is not None and self.pool.base_token.symbol:
            return self.pool.base_token.symbol
        return "?"

    def concentration(self) -> tuple[float | None, float | None, str | None]:
        """(top1_pct, top10_pct, source) — CoinGecko holders preferred,
        Solana RPC largest-accounts as the cross-check/fallback."""
        if self.holders is not None and self.holders.top10_pct is not None:
            return self.holders.top1_pct, self.holders.top10_pct, self.holders.source
        if self.largest is not None and self.largest.top10_pct is not None:
            return (
                self.largest.top1_pct,
                self.largest.top10_pct,
                "Solana RPC getTokenLargestAccounts",
            )
        return None, None, None


@dataclass
class ScreenResult:
    candidate: Candidate
    kept: bool
    drop_reasons: list[str] = field(default_factory=list)
    flags: list[str] = field(default_factory=list)


def pool_only_reasons(pool: Pool) -> list[str]:
    """Rules that only need CoinGecko pool data (cheap, pre-enrichment)."""
    reasons: list[str] = []
    if pool.reserve_in_usd is None:
        reasons.append("liquidity unknown — CoinGecko reports no reserve_in_usd")
    elif pool.reserve_in_usd < MIN_RESERVE_USD:
        reasons.append(
            f"liquidity ${pool.reserve_in_usd:,.0f} below floor "
            f"${MIN_RESERVE_USD:,.0f} (CoinGecko reserve_in_usd)"
        )
    return reasons


def screen_candidate(candidate: Candidate) -> ScreenResult:
    """Full hard-rule screen. Assumes enrichment was attempted already."""
    result = ScreenResult(candidate=candidate, kept=True)
    pool = candidate.pool
    if pool is not None:
        result.drop_reasons.extend(pool_only_reasons(pool))

    mint_info = candidate.mint_info
    if mint_info is not None and mint_info.authorities_known:
        if mint_info.mint_authority:
            result.drop_reasons.append(
                "mint authority still live on-chain — supply can be inflated "
                f"by {mint_info.mint_authority} (Solana RPC getAccountInfo)"
            )
        if mint_info.freeze_authority:
            result.drop_reasons.append(
                "freeze authority still live on-chain — holder accounts can be "
                f"frozen by {mint_info.freeze_authority} (Solana RPC getAccountInfo)"
            )
    else:
        detail = mint_info.error if mint_info and mint_info.error else "no RPC data"
        result.flags.append(f"authority unverified ({detail})")

    _, top10_pct, source = candidate.concentration()
    if top10_pct is not None and top10_pct > TOP10_CONCENTRATION_CEILING_PCT:
        result.drop_reasons.append(
            f"extreme concentration — top-10 accounts hold {top10_pct:.1f}% of "
            f"supply, above the {TOP10_CONCENTRATION_CEILING_PCT:.0f}% ceiling ({source})"
        )

    result.kept = not result.drop_reasons
    return result


def enrich_candidate(
    candidate: Candidate,
    cg: CoinGeckoClient,
    rpc: SolanaRpcClient,
    *,
    with_holders: bool = True,
) -> Candidate:
    """Attach Solana RPC cross-checks (and CoinGecko holders when cheap)."""
    mint = candidate.mint
    if not mint:
        return candidate
    candidate.mint_info = rpc.mint_info(mint)
    supply_raw = candidate.mint_info.supply_raw if candidate.mint_info else None
    candidate.supply_denominator_source = "Solana RPC mint account supply"
    if not supply_raw and candidate.token_info and candidate.token_info.total_supply:
        # Some mints (e.g. Wrapped SOL's native mint) report supply 0 in the
        # mint account itself; CoinGecko's aggregated total_supply is the
        # honest denominator then — and the memo says so.
        supply_raw = int(candidate.token_info.total_supply)
        candidate.supply_denominator_source = (
            "CoinGecko token total_supply (RPC mint account reports no supply)"
        )
    candidate.largest = rpc.largest_accounts(mint, supply_raw=supply_raw)
    if with_holders and candidate.holders is None:
        candidate.holders = cg.top_holders(mint)
    return candidate


def discover_pools(
    cg: CoinGeckoClient, pages: int = 1
) -> tuple[list[Pool], str, str | None]:
    """Pool discovery with megafilter-first, new_pools fallback.

    Returns (pools, source_label, megafilter_note). The megafilter note is
    surfaced in the brief so a degraded run is always visible, never silent.
    """
    note: str | None = None
    if cg.settings.mode == "pro":
        try:
            pools: list[Pool] = []
            for page in range(1, pages + 1):
                pools.extend(
                    cg.megafilter(
                        reserve_in_usd_min=MIN_RESERVE_USD,
                        pool_created_hour_max=24.0,
                        page=page,
                    )
                )
            return pools, "megafilter", None
        except MegafilterUnavailable as exc:
            note = f"megafilter unavailable ({exc}); fell back to new_pools feed"
            log.warning(note)
    else:
        note = "megafilter skipped — Analyst-only endpoint, no API key configured"
    pools = []
    for page in range(1, pages + 1):
        pools.extend(cg.new_pools(page=page))
    return pools, "new_pools", note


def run_scan(
    cg: CoinGeckoClient,
    rpc: SolanaRpcClient,
    *,
    pages: int = 1,
    enrich_limit: int = 10,
    now: datetime | None = None,
) -> tuple[list[ScreenResult], str | None]:
    """End-to-end scan. Returns (results, megafilter_note).

    Raises CoinGeckoError when discovery itself fails (e.g. keyless onchain
    access) — the CLI turns that into a clear, honest report.
    """
    pools, source, note = discover_pools(cg, pages=pages)
    # De-duplicate by base mint, keep the deepest pool per token.
    best: dict[str, Pool] = {}
    for pool in pools:
        current = best.get(pool.base_mint)
        if current is None or (pool.reserve_in_usd or 0) > (current.reserve_in_usd or 0):
            best[pool.base_mint] = pool
    candidates = [
        Candidate(pool=pool, discovery=source) for pool in best.values()
    ]
    # Cheap rules first so we don't burn RPC calls on obvious rejects.
    results: list[ScreenResult] = []
    to_enrich: list[Candidate] = []
    for cand in candidates:
        cheap = pool_only_reasons(cand.pool) if cand.pool else []
        if cheap:
            results.append(
                ScreenResult(candidate=cand, kept=False, drop_reasons=cheap)
            )
        else:
            to_enrich.append(cand)
    to_enrich.sort(key=lambda c: c.pool.reserve_in_usd or 0, reverse=True)
    for cand in to_enrich[:enrich_limit]:
        enrich_candidate(cand, cg, rpc)
        results.append(screen_candidate(cand))
    for cand in to_enrich[enrich_limit:]:
        res = screen_candidate(cand)
        res.flags.append(
            f"not RPC-enriched — beyond enrich limit of {enrich_limit} for this run"
        )
        results.append(res)
    return results, note
