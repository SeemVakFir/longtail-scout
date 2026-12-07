"""Config: mode selection must be exact — the whole keyless story depends on it."""

from longtail_scout.config import PUBLIC_BASE_URL, PRO_BASE_URL, Settings


def test_no_key_means_public_mode() -> None:
    s = Settings(coingecko_api_key=None)
    assert s.mode == "public"
    assert s.coingecko_base_url == PUBLIC_BASE_URL


def test_key_means_pro_mode() -> None:
    s = Settings(coingecko_api_key="not-a-real-key")
    assert s.mode == "pro"
    assert s.coingecko_base_url == PRO_BASE_URL


def test_placeholder_key_counts_as_missing(monkeypatch) -> None:
    from longtail_scout.config import load_settings

    monkeypatch.setenv("COINGECKO_API_KEY", "your_key_here")
    assert load_settings().mode == "public"


def test_clients_survive_hostile_no_proxy_env(monkeypatch, tmp_path) -> None:
    """Regression: some sandboxes export no_proxy entries (bare IPv6 forms)
    that crash httpx's trust_env parsing. Client construction must not."""
    from longtail_scout.coingecko_client import CoinGeckoClient
    from longtail_scout.solana_rpc import SolanaRpcClient

    monkeypatch.setenv("no_proxy", "localhost,::1,[::1],fd8b:4f84:7d32:99::1")
    monkeypatch.setenv("HTTPS_PROXY", "http://proxy.invalid:8080")
    settings = Settings(coingecko_api_key=None, cache_dir=tmp_path / "cache")
    CoinGeckoClient(settings)  # must not raise
    SolanaRpcClient("https://api.mainnet-beta.solana.com")  # must not raise
