"""Shared test helpers. All data comes from tests/fixtures/ — synthetic
payloads mirroring the documented API shapes, never live results."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from longtail_scout.config import Settings  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"
NOW = datetime(2026, 12, 7, 12, 0, 0, tzinfo=timezone.utc)

GOOD_MINT = "4Nd1mPzQ8vRtY2sXwK7hJcVbN3fGdEaS9uLpMqT6yW"
THIN_MINT = "8QwErTyU2iOpAsDfGhJkLzXcVbNmQ3wErTyU6iOpA"
MOD_MINT = "5HgJkLzX9cVbNmQ2wErTyU7iOpAsDfGhJkL4zXcVb"


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return Settings(
        coingecko_api_key=None,
        cache_dir=tmp_path / "cache",
        data_dir=tmp_path / "data",
        pro_min_interval_seconds=0.0,
        public_min_interval_seconds=0.0,
    )


def rpc_transport(mint_fixture: str = "solana_mint_good.json") -> httpx.MockTransport:
    """A Solana RPC stub that answers by method from the fixture files."""

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        method = body.get("method")
        if method == "getAccountInfo":
            return httpx.Response(200, json=load_fixture(mint_fixture))
        if method == "getTokenLargestAccounts":
            return httpx.Response(200, json=load_fixture("solana_largest_accounts.json"))
        if method == "getTokenSupply":
            return httpx.Response(200, json=load_fixture("solana_supply.json"))
        if method == "getSignaturesForAddress":
            return httpx.Response(
                200, json={"jsonrpc": "2.0", "id": body.get("id"), "result": [{"signature": "x"}] * 7}
            )
        return httpx.Response(400, json={"error": f"unexpected method {method}"})

    return httpx.MockTransport(handler)
