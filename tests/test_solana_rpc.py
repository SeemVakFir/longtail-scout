"""Solana RPC client: jsonParsed mint parsing + concentration maths."""

from conftest import GOOD_MINT, rpc_transport
from longtail_scout.solana_rpc import SolanaRpcClient


def _client(mint_fixture: str = "solana_mint_good.json") -> SolanaRpcClient:
    return SolanaRpcClient(
        "https://rpc.invalid", transport=rpc_transport(mint_fixture),
        min_interval_seconds=0.0,
    )


def test_mint_info_renounced_authorities() -> None:
    info = _client().mint_info(GOOD_MINT)
    assert info.authorities_known is True
    assert info.mint_authority is None
    assert info.freeze_authority is None
    assert info.decimals == 6
    assert info.supply_raw == 1_000_000_000_000_000
    assert info.supply_ui == 1_000_000_000.0


def test_mint_info_live_authorities() -> None:
    info = _client("solana_mint_risky.json").mint_info(GOOD_MINT)
    assert info.authorities_known is True
    assert info.mint_authority == "RiskyAuth1111111111111111111111111111111111"
    assert info.freeze_authority == "RiskyAuth1111111111111111111111111111111111"


def test_largest_accounts_concentration() -> None:
    client = _client()
    largest = client.largest_accounts(GOOD_MINT, supply_raw=1_000_000_000_000_000)
    assert largest.error is None
    assert largest.top1_pct == 40.0
    assert largest.top10_pct == 77.9


def test_recent_signature_count() -> None:
    assert _client().recent_signature_count(GOOD_MINT) == 7


def test_largest_accounts_retries_through_rate_limit(monkeypatch) -> None:
    """Public RPC 429s are transient — the client must back off and retry."""
    import json as _json

    import httpx as _httpx

    from conftest import load_fixture

    monkeypatch.setattr("longtail_scout.solana_rpc.time.sleep", lambda s: None)
    calls = {"n": 0}

    def handler(request: _httpx.Request) -> _httpx.Response:
        body = _json.loads(request.content)
        if body.get("method") == "getTokenLargestAccounts":
            calls["n"] += 1
            if calls["n"] < 3:
                return _httpx.Response(
                    200,
                    json={
                        "jsonrpc": "2.0",
                        "id": body.get("id"),
                        "error": {"code": 429, "message": "Too many requests"},
                    },
                )
            return _httpx.Response(200, json=load_fixture("solana_largest_accounts.json"))
        return _httpx.Response(200, json=load_fixture("solana_supply.json"))

    client = SolanaRpcClient(
        "https://rpc.invalid",
        transport=_httpx.MockTransport(handler),
        min_interval_seconds=0.0,
    )
    largest = client.largest_accounts(GOOD_MINT, supply_raw=1_000_000_000_000_000)
    assert calls["n"] == 3
    assert largest.top1_pct == 40.0
