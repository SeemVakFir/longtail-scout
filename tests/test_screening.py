"""Screening: hard rules must drop the right candidates, with reasons."""

from conftest import GOOD_MINT, load_fixture, rpc_transport
from longtail_scout.coingecko_client import parse_pools, parse_top_holders
from longtail_scout.screening import Candidate, screen_candidate
from longtail_scout.solana_rpc import MintInfo, SolanaRpcClient


def _pools():
    return parse_pools(load_fixture("new_pools_solana.json"))


def _mint_info(fixture: str) -> MintInfo:
    client = SolanaRpcClient(
        "https://rpc.invalid", transport=rpc_transport(fixture),
        min_interval_seconds=0.0,
    )
    return client.mint_info(GOOD_MINT)


def test_healthy_candidate_is_kept() -> None:
    cand = Candidate(
        pool=_pools()[0],
        mint_info=_mint_info("solana_mint_good.json"),
        holders=parse_top_holders(load_fixture("top_holders.json")),
    )
    result = screen_candidate(cand)
    assert result.kept is True
    assert result.drop_reasons == []


def test_live_mint_and_freeze_authority_drops() -> None:
    cand = Candidate(
        pool=_pools()[0],
        mint_info=_mint_info("solana_mint_risky.json"),
        holders=parse_top_holders(load_fixture("top_holders.json")),
    )
    result = screen_candidate(cand)
    assert result.kept is False
    joined = " ".join(result.drop_reasons)
    assert "mint authority still live" in joined
    assert "freeze authority still live" in joined


def test_thin_liquidity_drops() -> None:
    thin = _pools()[1]
    assert thin.base_token.symbol == "THIN"
    cand = Candidate(pool=thin, mint_info=_mint_info("solana_mint_good.json"))
    result = screen_candidate(cand)
    assert result.kept is False
    assert any("below floor" in r for r in result.drop_reasons)


def test_extreme_concentration_drops() -> None:
    cand = Candidate(
        pool=_pools()[0],
        mint_info=_mint_info("solana_mint_good.json"),
        holders=parse_top_holders(load_fixture("top_holders_concentrated.json")),
    )
    result = screen_candidate(cand)
    assert result.kept is False
    assert any("concentration" in r for r in result.drop_reasons)


def test_unverified_authority_is_flagged_not_dropped() -> None:
    cand = Candidate(pool=_pools()[0], mint_info=MintInfo(mint=GOOD_MINT, error="RPC down"))
    result = screen_candidate(cand)
    assert result.kept is True
    assert any("authority unverified" in f for f in result.flags)
