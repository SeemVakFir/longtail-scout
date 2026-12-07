"""CoinGecko API client — the agent's core data source.

Endpoints used (network ID for Solana is `solana`):
- GET /ping                                                   -> connectivity check (keyless)
- GET /onchain/networks/solana/new_pools                      -> new pool discovery
- GET /onchain/pools/megafilter                               -> server-side screening
  (Analyst plan and above; path/params confirmed against docs.coingecko.com
  and the CoinGecko megafilter guide, Dec 2026)
- GET /onchain/networks/solana/tokens/{address}               -> token info
- GET /onchain/networks/solana/tokens/{address}/pools         -> top pools for a token
- GET /onchain/networks/solana/tokens/{address}/top_holders   -> holder concentration

Auth/mode behaviour (driven by Settings):
- Key present  -> host pro-api.coingecko.com, header `x-cg-pro-api-key`.
- No key       -> host api.coingecko.com, no header, slow polite rate.
  CoinGecko's onchain endpoints reject keyless calls with 401; the client
  surfaces that as a CoinGeckoError and callers degrade gracefully.

The client throttles itself, retries 429s with backoff, and caches successful
GET responses on disk (cache/ dir, TTL from Settings) so re-runs and demos are
cheap and reproducible. The API key is never logged or written to disk.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx

from .config import Settings, env_proxy_url, ssl_context

log = logging.getLogger(__name__)

SOURCE = "CoinGecko API"


class CoinGeckoError(Exception):
    """A CoinGecko call failed (HTTP error or transport error)."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class MegafilterUnavailable(CoinGeckoError):
    """The Analyst-only megafilter endpoint could not be used.

    Screening catches this and falls back to the plain new_pools feed —
    the megafilter is an accelerator, never a single point of failure.
    """


# --------------------------------------------------------------------------
# Parsed data model (numbers in the API arrive as strings; we normalise here)
# --------------------------------------------------------------------------


def _f(value: Any) -> float | None:
    """Best-effort float conversion; None when the API gave us nothing usable."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_ts(value: Any) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


@dataclass
class TokenRef:
    address: str
    name: str | None = None
    symbol: str | None = None
    decimals: int | None = None
    price_usd: float | None = None
    total_supply: float | None = None


@dataclass
class Pool:
    address: str
    name: str | None
    dex_id: str | None
    base_token: TokenRef
    quote_token: TokenRef
    created_at: datetime | None
    reserve_in_usd: float | None
    fdv_usd: float | None
    market_cap_usd: float | None
    base_token_price_usd: float | None
    price_change_pct: dict[str, float | None] = field(default_factory=dict)
    volume_usd: dict[str, float | None] = field(default_factory=dict)
    transactions: dict[str, dict[str, int | None]] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    @property
    def base_mint(self) -> str:
        return self.base_token.address

    def age_hours(self, now: datetime) -> float | None:
        if self.created_at is None:
            return None
        return max(0.0, (now - self.created_at).total_seconds() / 3600.0)

    def tx_count(self, window: str = "h24") -> int | None:
        tx = self.transactions.get(window)
        if not tx:
            return None
        buys, sells = tx.get("buys"), tx.get("sells")
        if buys is None and sells is None:
            return None
        return int(buys or 0) + int(sells or 0)


@dataclass
class TokenInfo:
    address: str
    name: str | None = None
    symbol: str | None = None
    decimals: int | None = None
    price_usd: float | None = None
    fdv_usd: float | None = None
    market_cap_usd: float | None = None
    total_supply: float | None = None
    total_reserve_in_usd: float | None = None
    volume_h24_usd: float | None = None
    gt_score: float | None = None
    raw: dict[str, Any] = field(default_factory=dict, repr=False)


@dataclass
class HolderStat:
    """Holder concentration summary for one token."""

    top1_pct: float | None
    top10_pct: float | None
    holders_seen: int
    source: str  # which endpoint produced this


def _index_included(payload: dict[str, Any]) -> dict[str, dict[str, Any]]:
    index: dict[str, dict[str, Any]] = {}
    for item in payload.get("included") or []:
        if isinstance(item, dict) and item.get("id"):
            index[item["id"]] = item
    return index


def _token_ref(item: dict[str, Any] | None) -> TokenRef:
    if not item:
        return TokenRef(address="")
    attrs = item.get("attributes") or {}
    return TokenRef(
        address=attrs.get("address") or item.get("id", "").split("_", 1)[-1],
        name=attrs.get("name"),
        symbol=attrs.get("symbol"),
        decimals=attrs.get("decimals"),
        price_usd=_f(attrs.get("price_usd")),
        total_supply=_f(attrs.get("total_supply")),
    )


def parse_pool(item: dict[str, Any], included: dict[str, dict[str, Any]]) -> Pool:
    attrs = item.get("attributes") or {}
    rels = item.get("relationships") or {}

    def rel_token(kind: str) -> TokenRef:
        ref = (rels.get(kind) or {}).get("data") or {}
        return _token_ref(included.get(ref.get("id", "")))

    dex_ref = (rels.get("dex") or {}).get("data") or {}
    price_change = {
        k: _f(v) for k, v in (attrs.get("price_change_percentage") or {}).items()
    }
    volume = {k: _f(v) for k, v in (attrs.get("volume_usd") or {}).items()}
    transactions: dict[str, dict[str, int | None]] = {}
    for window, counts in (attrs.get("transactions") or {}).items():
        if isinstance(counts, dict):
            transactions[window] = {
                k: (int(v) if isinstance(v, (int, float)) else None)
                for k, v in counts.items()
            }
    return Pool(
        address=attrs.get("address") or item.get("id", "").split("_", 1)[-1],
        name=attrs.get("name"),
        dex_id=dex_ref.get("id"),
        base_token=rel_token("base_token"),
        quote_token=rel_token("quote_token"),
        created_at=_parse_ts(attrs.get("pool_created_at")),
        reserve_in_usd=_f(attrs.get("reserve_in_usd")),
        fdv_usd=_f(attrs.get("fdv_usd")),
        market_cap_usd=_f(attrs.get("market_cap_usd")),
        base_token_price_usd=_f(attrs.get("base_token_price_usd")),
        price_change_pct=price_change,
        volume_usd=volume,
        transactions=transactions,
        raw=item,
    )


def parse_pools(payload: dict[str, Any]) -> list[Pool]:
    included = _index_included(payload)
    return [
        parse_pool(item, included)
        for item in (payload.get("data") or [])
        if isinstance(item, dict)
    ]


def parse_token_info(payload: dict[str, Any], address: str) -> TokenInfo:
    data = payload.get("data") or {}
    attrs = data.get("attributes") or {}
    volume = attrs.get("volume_usd") or {}
    return TokenInfo(
        address=attrs.get("address") or address,
        name=attrs.get("name"),
        symbol=attrs.get("symbol"),
        decimals=attrs.get("decimals"),
        price_usd=_f(attrs.get("price_usd")),
        fdv_usd=_f(attrs.get("fdv_usd")),
        market_cap_usd=_f(attrs.get("market_cap_usd")),
        total_supply=_f(attrs.get("total_supply")),
        total_reserve_in_usd=_f(attrs.get("total_reserve_in_usd")),
        volume_h24_usd=_f(volume.get("h24")) if isinstance(volume, dict) else None,
        gt_score=_f(attrs.get("gt_score")),
        raw=payload,
    )


def parse_top_holders(payload: dict[str, Any]) -> HolderStat | None:
    """Tolerant parser: holder lists have shipped in a couple of shapes."""
    data = payload.get("data")
    holders: list[dict[str, Any]] = []
    if isinstance(data, dict):
        attrs = data.get("attributes") or {}
        holders = attrs.get("holders") or attrs.get("top_holders") or []
    elif isinstance(data, list):
        holders = [
            (h.get("attributes") or h) if isinstance(h, dict) else {}
            for h in data
        ]
    pcts: list[float] = []
    for h in holders:
        if not isinstance(h, dict):
            continue
        pct = _f(h.get("percentage"))
        if pct is None and h.get("amount") is not None:
            pct = None  # amounts without a total can't become percentages here
        if pct is not None:
            pcts.append(pct)
    if not pcts:
        return None
    pcts.sort(reverse=True)
    return HolderStat(
        top1_pct=pcts[0],
        top10_pct=sum(pcts[:10]),
        holders_seen=len(pcts),
        source="CoinGecko token top_holders",
    )


# --------------------------------------------------------------------------
# Client
# --------------------------------------------------------------------------


class CoinGeckoClient:
    """Cache-aware, rate-limit-aware wrapper around the CoinGecko API."""

    def __init__(
        self,
        settings: Settings,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.settings = settings
        headers = {"accept": "application/json"}
        if settings.coingecko_api_key:
            headers["x-cg-pro-api-key"] = settings.coingecko_api_key
        self._http = httpx.Client(
            base_url=settings.coingecko_base_url,
            headers=headers,
            timeout=30.0,
            transport=transport,
            proxy=env_proxy_url() if transport is None else None,
            trust_env=False,
            verify=ssl_context(),
        )
        self._last_call_at = 0.0

    # -- low-level ---------------------------------------------------------

    def _throttle(self) -> None:
        wait = self.settings.min_interval_seconds - (time.monotonic() - self._last_call_at)
        if wait > 0:
            time.sleep(wait)
        self._last_call_at = time.monotonic()

    def _cache_path(self, path: str, params: dict[str, Any] | None) -> Path:
        key = hashlib.sha256(
            json.dumps([path, params or {}], sort_keys=True).encode()
        ).hexdigest()[:24]
        return self.settings.cache_dir / f"cg_{key}.json"

    def _get(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        use_cache: bool = True,
    ) -> dict[str, Any]:
        cache_path = self._cache_path(path, params)
        if use_cache and cache_path.exists():
            age = time.time() - cache_path.stat().st_mtime
            if age < self.settings.cache_ttl_seconds:
                try:
                    return json.loads(cache_path.read_text())
                except (OSError, json.JSONDecodeError):
                    pass
        last_error: CoinGeckoError | None = None
        for attempt in range(3):
            self._throttle()
            try:
                resp = self._http.get(path, params=params)
            except httpx.HTTPError as exc:
                last_error = CoinGeckoError(f"transport error calling {path}: {exc}")
                break
            if resp.status_code == 429:
                retry_after = _f(resp.headers.get("retry-after")) or (2.0 * (attempt + 1))
                log.warning("CoinGecko rate limit on %s; backing off %.1fs", path, retry_after)
                time.sleep(min(retry_after, 30.0))
                continue
            if resp.status_code >= 400:
                snippet = resp.text[:200].replace("\n", " ")
                last_error = CoinGeckoError(
                    f"CoinGecko {path} -> HTTP {resp.status_code}: {snippet}",
                    status=resp.status_code,
                )
                break
            try:
                payload = resp.json()
            except ValueError as exc:
                last_error = CoinGeckoError(f"CoinGecko {path} returned non-JSON: {exc}")
                break
            if use_cache:
                try:
                    cache_path.parent.mkdir(parents=True, exist_ok=True)
                    cache_path.write_text(json.dumps(payload))
                except OSError:
                    pass
            return payload
        assert last_error is not None
        raise last_error

    # -- endpoints ----------------------------------------------------------

    def ping(self) -> bool:
        """Keyless connectivity check (GET /ping)."""
        try:
            payload = self._get("/ping", use_cache=False)
        except CoinGeckoError:
            return False
        return "gecko_says" in payload

    def new_pools(self, network: str = "solana", page: int = 1) -> list[Pool]:
        payload = self._get(
            f"/onchain/networks/{network}/new_pools",
            params={"include": "base_token,quote_token,dex", "page": page},
        )
        return parse_pools(payload)

    def megafilter(
        self,
        *,
        networks: str = "solana",
        reserve_in_usd_min: float | None = None,
        h24_volume_usd_min: float | None = None,
        pool_created_hour_max: float | None = None,
        page: int = 1,
    ) -> list[Pool]:
        """Analyst-only server-side pool screening.

        Raises MegafilterUnavailable on any failure (no key, plan too low,
        endpoint error) so screening can fall back to the new_pools feed.
        """
        params: dict[str, Any] = {
            "networks": networks,
            "include": "base_token,quote_token,dex",
            "page": page,
        }
        if reserve_in_usd_min is not None:
            params["reserve_in_usd_min"] = reserve_in_usd_min
        if h24_volume_usd_min is not None:
            params["h24_volume_usd_min"] = h24_volume_usd_min
        if pool_created_hour_max is not None:
            params["pool_created_hour_max"] = pool_created_hour_max
        try:
            payload = self._get("/onchain/pools/megafilter", params=params)
        except CoinGeckoError as exc:
            raise MegafilterUnavailable(str(exc), status=exc.status) from exc
        return parse_pools(payload)

    def token_info(self, address: str, network: str = "solana") -> TokenInfo:
        payload = self._get(f"/onchain/networks/{network}/tokens/{address}")
        return parse_token_info(payload, address)

    def token_pools(self, address: str, network: str = "solana") -> list[Pool]:
        payload = self._get(
            f"/onchain/networks/{network}/tokens/{address}/pools",
            params={"include": "base_token,quote_token,dex"},
        )
        return parse_pools(payload)

    def top_holders(self, address: str, network: str = "solana") -> HolderStat | None:
        """Best-effort: returns None when the endpoint/plan can't provide it."""
        try:
            payload = self._get(
                f"/onchain/networks/{network}/tokens/{address}/top_holders"
            )
        except CoinGeckoError as exc:
            log.info("top_holders unavailable for %s: %s", address, exc)
            return None
        return parse_top_holders(payload)

    def fetched_at(self) -> datetime:
        return datetime.now(timezone.utc)
