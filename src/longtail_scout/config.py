"""Configuration loading.

Reads settings from environment / .env (see .env.example):

- COINGECKO_API_KEY  (optional — without it the client runs in PUBLIC mode:
  host api.coingecko.com, no auth header, low rate limit. Note: CoinGecko's
  onchain endpoints require at least a free Demo key, so in public mode those
  calls return 401 and the CLI reports that clearly instead of failing
  silently. With a key, the client uses the Pro host + `x-cg-pro-api-key`
  header — which is what the hackathon Analyst key needs.)
- SOLANA_RPC_URL     (optional, defaults to the public mainnet endpoint)
"""

from __future__ import annotations

import os
import ssl
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_SOLANA_RPC_URL = "https://api.mainnet-beta.solana.com"
PRO_BASE_URL = "https://pro-api.coingecko.com/api/v3"
PUBLIC_BASE_URL = "https://api.coingecko.com/api/v3"
_PLACEHOLDER_KEYS = {"", "your_key_here", "your-key-here", "changeme"}


@dataclass
class Settings:
    coingecko_api_key: str | None = None
    solana_rpc_url: str = DEFAULT_SOLANA_RPC_URL
    cache_dir: Path = field(default_factory=lambda: Path("cache"))
    data_dir: Path = field(default_factory=lambda: Path("data"))
    cache_ttl_seconds: int = 300
    # Polite minimum spacing between CoinGecko calls. The public host is
    # rate-limited hard; the Analyst plan allows far more, but the agent
    # never needs to hammer the API, so we stay gentle in both modes.
    pro_min_interval_seconds: float = 0.3
    public_min_interval_seconds: float = 6.0

    @property
    def mode(self) -> str:
        """'pro' when an API key is configured, else 'public'."""
        return "pro" if self.coingecko_api_key else "public"

    @property
    def coingecko_base_url(self) -> str:
        return PRO_BASE_URL if self.mode == "pro" else PUBLIC_BASE_URL

    @property
    def min_interval_seconds(self) -> float:
        return (
            self.pro_min_interval_seconds
            if self.mode == "pro"
            else self.public_min_interval_seconds
        )


def env_proxy_url() -> str | None:
    """The egress proxy URL from the environment, if any.

    Some sandboxes route all traffic through an HTTP proxy and ship a
    no_proxy list whose entries (bare IPv6 forms) crash httpx's pattern
    parser. So clients here take the proxy explicitly via this helper and
    run with trust_env=False instead of letting httpx parse the whole
    proxy environment.
    """
    for name in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        value = os.getenv(name)
        if value:
            return value
    return None


def ssl_context() -> ssl.SSLContext:
    """TLS context backed by the OS trust store.

    httpx otherwise defaults to the certifi bundle, which ignores the
    system store and the SSL_CERT_FILE environment variable — in sandboxes
    with a TLS-intercepting egress proxy that means every call fails with
    CERTIFICATE_VERIFY_FAILED. The OS store (what curl and browsers use)
    works in both worlds.
    """
    return ssl.create_default_context()


def load_settings(env_file: str | Path | None = None) -> Settings:
    """Load settings from the environment (and .env when present).

    Never raises for a missing API key — public mode is a supported,
    explicitly-reported degraded mode, not an error.
    """
    if env_file is not None:
        load_dotenv(env_file)
    else:
        load_dotenv()
    key = os.getenv("COINGECKO_API_KEY") or None
    if key is not None and key.strip().lower() in _PLACEHOLDER_KEYS:
        key = None
    return Settings(
        coingecko_api_key=key,
        solana_rpc_url=os.getenv("SOLANA_RPC_URL") or DEFAULT_SOLANA_RPC_URL,
    )
