"""CoinGecko client: parsing of documented response shapes + mode behaviour."""

import httpx
import pytest

from conftest import GOOD_MINT, load_fixture
from longtail_scout.coingecko_client import (
    CoinGeckoClient,
    CoinGeckoError,
    MegafilterUnavailable,
    parse_pools,
    parse_token_info,
    parse_top_holders,
)
from longtail_scout.config import Settings


def test_parse_pools_from_fixture() -> None:
    pools = parse_pools(load_fixture("new_pools_solana.json"))
    assert len(pools) == 3
    good = pools[0]
    assert good.base_mint == GOOD_MINT
    assert good.base_token.symbol == "GOOD"
    assert good.quote_token.symbol == "SOL"
    assert good.dex_id == "raydium"
    assert good.reserve_in_usd == 250_000.0
    assert good.volume_usd["h24"] == 900_000.0
    assert good.tx_count("h24") == 7_300
    assert good.price_change_pct["h24"] == 45.0


def test_parse_token_info_from_fixture() -> None:
    info = parse_token_info(load_fixture("token_info_good.json"), GOOD_MINT)
    assert info.symbol == "GOOD"
    assert info.total_supply == 1_000_000_000.0
    assert info.gt_score == 72.5
    assert info.volume_h24_usd == 900_000.0


def test_parse_top_holders_percentages() -> None:
    holders = parse_top_holders(load_fixture("top_holders.json"))
    assert holders is not None
    assert holders.top1_pct == 12.0
    assert holders.top10_pct == pytest.approx(38.0)


def _fixture_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/new_pools"):
            return httpx.Response(200, json=load_fixture("new_pools_solana.json"))
        return httpx.Response(404, json={"error": "not found"})

    return httpx.MockTransport(handler)


def test_client_new_pools_via_transport(settings: Settings) -> None:
    client = CoinGeckoClient(settings, transport=_fixture_transport())
    pools = client.new_pools()
    assert len(pools) == 3


def test_client_sends_pro_header_only_with_key(tmp_path) -> None:
    seen: dict[str, str | None] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["header"] = request.headers.get("x-cg-pro-api-key")
        seen["host"] = request.url.host
        return httpx.Response(200, json={"gecko_says": "(V3) To the Moon!"})

    pro = Settings(
        coingecko_api_key="test-key-not-real",
        cache_dir=tmp_path / "c1",
        pro_min_interval_seconds=0.0,
        public_min_interval_seconds=0.0,
    )
    assert CoinGeckoClient(pro, transport=httpx.MockTransport(handler)).ping() is True
    assert seen["header"] == "test-key-not-real"
    assert seen["host"] == "pro-api.coingecko.com"

    public = Settings(
        coingecko_api_key=None,
        cache_dir=tmp_path / "c2",
        pro_min_interval_seconds=0.0,
        public_min_interval_seconds=0.0,
    )
    assert CoinGeckoClient(public, transport=httpx.MockTransport(handler)).ping() is True
    assert seen["header"] is None
    assert seen["host"] == "api.coingecko.com"


def test_client_401_raises_clear_error(settings: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401,
            json={"status": {"error_message": "Requests without API key are not allowed"}},
        )

    client = CoinGeckoClient(settings, transport=httpx.MockTransport(handler))
    with pytest.raises(CoinGeckoError) as excinfo:
        client.new_pools()
    assert excinfo.value.status == 401


def test_megafilter_failure_degrades_to_specific_error(settings: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"error": "plan too low"})

    client = CoinGeckoClient(settings, transport=httpx.MockTransport(handler))
    with pytest.raises(MegafilterUnavailable):
        client.megafilter(reserve_in_usd_min=1_000)
