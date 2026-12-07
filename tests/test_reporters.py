"""Reporters: memos/briefs must carry sources + attribution; move notes must
be pure arithmetic on the two snapshots."""

from conftest import GOOD_MINT, NOW, load_fixture, rpc_transport
from longtail_scout.coingecko_client import parse_pools, parse_top_holders
from longtail_scout.reporters import explain_move, render_daily_brief, render_memo
from longtail_scout.scoring import score_candidate
from longtail_scout.screening import Candidate, screen_candidate
from longtail_scout.solana_rpc import SolanaRpcClient


def _good_candidate() -> Candidate:
    pool = parse_pools(load_fixture("new_pools_solana.json"))[0]
    rpc = SolanaRpcClient(
        "https://rpc.invalid", transport=rpc_transport(), min_interval_seconds=0.0
    )
    return Candidate(
        pool=pool,
        mint_info=rpc.mint_info(GOOD_MINT),
        holders=parse_top_holders(load_fixture("top_holders.json")),
    )


def test_memo_contains_score_sources_and_attribution() -> None:
    cand = _good_candidate()
    screen = screen_candidate(cand)
    score = score_candidate(cand, NOW)
    memo = render_memo(cand, screen, score, NOW)
    assert GOOD_MINT in memo
    assert "CoinGecko" in memo
    assert "Solana RPC" in memo
    assert "renounced (null)" in memo
    assert f"{score.total:.0f}/100" in memo


def test_brief_lists_kept_and_rejects() -> None:
    good = _good_candidate()
    good_screen = screen_candidate(good)
    good_score = score_candidate(good, NOW)
    thin_pool = parse_pools(load_fixture("new_pools_solana.json"))[1]
    thin = Candidate(pool=thin_pool)
    thin_screen = screen_candidate(thin)
    brief = render_daily_brief(
        [(good_screen, good_score), (thin_screen, None)], NOW
    )
    assert "GOOD" in brief
    assert "THIN" in brief
    assert "below floor" in brief
    assert "CoinGecko" in brief


def test_explain_move_triggers_and_stays_quiet() -> None:
    pool = parse_pools(load_fixture("new_pools_solana.json"))[0]
    import copy

    moved = copy.deepcopy(pool)
    moved.base_token_price_usd = pool.base_token_price_usd * 1.5
    note = explain_move(pool, moved, threshold_pct=20.0)
    assert note is not None
    assert "+50.0%" in note

    calm = copy.deepcopy(pool)
    calm.base_token_price_usd = pool.base_token_price_usd * 1.05
    assert explain_move(pool, calm, threshold_pct=20.0) is None
