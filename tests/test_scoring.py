"""Scoring engine tests — deterministic, explainable, fixture-driven.

All inputs are synthetic fixtures (see tests/fixtures/README.md); nothing here
is a live result.
"""

from conftest import GOOD_MINT, NOW, load_fixture, rpc_transport
from longtail_scout.coingecko_client import parse_pools, parse_top_holders
from longtail_scout.scoring import score_candidate
from longtail_scout.screening import Candidate
from longtail_scout.solana_rpc import SolanaRpcClient


def _candidate(pool_idx: int, mint_fixture: str | None, holders_fixture: str | None) -> Candidate:
    pool = parse_pools(load_fixture("new_pools_solana.json"))[pool_idx]
    mint_info = None
    if mint_fixture:
        rpc = SolanaRpcClient(
            "https://rpc.invalid", transport=rpc_transport(mint_fixture),
            min_interval_seconds=0.0,
        )
        mint_info = rpc.mint_info(GOOD_MINT)
    holders = parse_top_holders(load_fixture(holders_fixture)) if holders_fixture else None
    return Candidate(pool=pool, mint_info=mint_info, holders=holders)


def test_score_is_deterministic() -> None:
    cand = _candidate(0, "solana_mint_good.json", "top_holders.json")
    first = score_candidate(cand, NOW)
    second = score_candidate(cand, NOW)
    assert first.total == second.total
    assert first.reasons() == second.reasons()


def test_healthy_candidate_scores_high_with_sourced_reasons() -> None:
    cand = _candidate(0, "solana_mint_good.json", "top_holders.json")
    score = score_candidate(cand, NOW)
    assert score.total >= 70
    assert score.verdict == "priority review"
    for reason in score.reasons():
        assert reason  # every component explains itself
    joined = " ".join(score.reasons())
    assert "CoinGecko" in joined
    assert "Solana RPC" in joined


def test_moderate_unverified_candidate_scores_lower() -> None:
    healthy = score_candidate(
        _candidate(0, "solana_mint_good.json", "top_holders.json"), NOW
    )
    moderate = score_candidate(_candidate(2, None, None), NOW)
    assert moderate.total < healthy.total
    joined = " ".join(moderate.reasons())
    assert "unavailable" in joined  # missing data is said out loud, not hidden


def test_score_bounds() -> None:
    for idx in range(3):
        score = score_candidate(_candidate(idx, None, None), NOW)
        assert 0.0 <= score.total <= 100.0
        assert sum(c.points for c in score.components) == score.total
