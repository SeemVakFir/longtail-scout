"""Solana JSON-RPC client — on-chain cross-checks for CoinGecko data.

Plain JSON-RPC over HTTP, no SDK. Calls used:
- getAccountInfo(mint, encoding=jsonParsed)  -> mint/freeze authority still live?
- getTokenSupply(mint)                       -> total supply
- getTokenLargestAccounts(mint)              -> holder concentration cross-check
- getSignaturesForAddress(mint)              -> recent activity count

Everything degrades gracefully: an RPC failure returns None fields plus an
error note, never an exception the pipeline can't handle — the public RPC
endpoint rate-limits, and a missing cross-check must lower confidence in the
report, not crash the scan.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Any

import httpx

from .config import env_proxy_url, ssl_context

log = logging.getLogger(__name__)

SOURCE = "Solana JSON-RPC"


@dataclass
class MintInfo:
    mint: str
    decimals: int | None = None
    supply_raw: int | None = None
    supply_ui: float | None = None
    mint_authority: str | None = None
    freeze_authority: str | None = None
    authorities_known: bool = False  # False when the account couldn't be parsed
    error: str | None = None


@dataclass
class LargestAccounts:
    mint: str
    accounts: list[dict[str, Any]] = field(default_factory=list)
    top1_pct: float | None = None
    top10_pct: float | None = None
    error: str | None = None


class _RateLimited(Exception):
    """The public RPC asked us to slow down — worth retrying with backoff."""


class SolanaRpcClient:
    """Minimal JSON-RPC client for the reads listed above."""

    def __init__(
        self,
        rpc_url: str,
        transport: httpx.BaseTransport | None = None,
        min_interval_seconds: float = 0.15,
    ) -> None:
        self._rpc_url = rpc_url
        # Local endpoints (e.g. a local validator) must not go via the proxy.
        is_local = "localhost" in rpc_url or "127.0.0.1" in rpc_url
        self._http = httpx.Client(
            timeout=30.0,
            transport=transport,
            proxy=None if (transport is not None or is_local) else env_proxy_url(),
            trust_env=False,
            verify=ssl_context(),
        )
        self._min_interval = min_interval_seconds
        self._last_call_at = 0.0
        self._id = 0

    def _call(self, method: str, params: list[Any]) -> Any:
        # The public RPC rate-limits aggressively (HTTP 429 / error -32429),
        # especially getTokenLargestAccounts — retry those with backoff
        # instead of giving up on the first burst limit.
        last_exc: Exception | None = None
        for attempt in range(4):
            wait = self._min_interval - (time.monotonic() - self._last_call_at)
            if wait > 0:
                time.sleep(wait)
            self._last_call_at = time.monotonic()
            self._id += 1
            try:
                resp = self._http.post(
                    self._rpc_url,
                    json={
                        "jsonrpc": "2.0",
                        "id": self._id,
                        "method": method,
                        "params": params,
                    },
                )
                if resp.status_code == 429:
                    raise _RateLimited(f"HTTP 429 from RPC ({method})")
                resp.raise_for_status()
                payload = resp.json()
            except (_RateLimited, httpx.HTTPError) as exc:
                # Rate limits AND transient transport errors (the public RPC
                # drops connections under load) both deserve a backoff retry.
                last_exc = exc
                delay = min(2.0**attempt, 8.0)
                log.info("RPC call %s failed (%s); retrying in %.0fs", method, exc, delay)
                time.sleep(delay)
                continue
            if "error" in payload:
                err = payload["error"]
                code = err.get("code") if isinstance(err, dict) else None
                if code in (429, -32429):
                    last_exc = _RateLimited(f"RPC error {err}")
                    delay = min(2.0**attempt, 8.0)
                    log.info("RPC rate-limited on %s; retrying in %.0fs", method, delay)
                    time.sleep(delay)
                    continue
                raise RuntimeError(f"RPC {method} error: {err}")
            return payload.get("result")
        raise RuntimeError(f"RPC {method} still rate-limited after retries: {last_exc}")

    # -- reads ---------------------------------------------------------------

    def mint_info(self, mint: str) -> MintInfo:
        """Parse the SPL mint account (jsonParsed) + supply in one object."""
        info = MintInfo(mint=mint)
        try:
            result = self._call(
                "getAccountInfo",
                [mint, {"encoding": "jsonParsed", "commitment": "confirmed"}],
            )
        except Exception as exc:  # RPC down / rate-limited — degrade, don't crash
            info.error = f"getAccountInfo failed: {exc}"
            return info
        value = (result or {}).get("value") if isinstance(result, dict) else None
        if not value:
            info.error = "mint account not found on-chain"
            return info
        parsed = ((value.get("data") or {}).get("parsed") or {}).get("info") or {}
        if not parsed:
            info.error = "mint account is not a parsed SPL mint"
            return info
        info.decimals = parsed.get("decimals")
        info.mint_authority = parsed.get("mintAuthority")
        info.freeze_authority = parsed.get("freezeAuthority")
        supply = parsed.get("supply")
        try:
            info.supply_raw = int(supply) if supply is not None else None
        except (TypeError, ValueError):
            info.supply_raw = None
        if info.supply_raw is not None and info.decimals is not None:
            info.supply_ui = info.supply_raw / (10 ** info.decimals)
        info.authorities_known = True
        return info

    def token_supply(self, mint: str) -> dict[str, Any] | None:
        try:
            result = self._call("getTokenSupply", [mint])
        except Exception as exc:
            log.info("getTokenSupply failed for %s: %s", mint, exc)
            return None
        return (result or {}).get("value") if isinstance(result, dict) else None

    def largest_accounts(self, mint: str, supply_raw: int | None = None) -> LargestAccounts:
        """Top token accounts by balance + concentration percentages.

        Percentages need the total supply; when the caller doesn't pass it we
        fetch it. Note: the largest account is often the DEX pool vault
        itself — the memo states this caveat next to the numbers.
        """
        out = LargestAccounts(mint=mint)
        try:
            result = self._call("getTokenLargestAccounts", [mint])
        except Exception as exc:
            out.error = f"getTokenLargestAccounts failed: {exc}"
            return out
        value = (result or {}).get("value") if isinstance(result, dict) else None
        if not value:
            out.error = "no largest-accounts data returned"
            return out
        out.accounts = value
        if supply_raw is None:
            supply = self.token_supply(mint)
            if supply and supply.get("amount") is not None:
                try:
                    supply_raw = int(supply["amount"])
                except (TypeError, ValueError):
                    supply_raw = None
        if supply_raw:
            amounts: list[float] = []
            for acct in value:
                try:
                    amounts.append(float(acct.get("amount", 0)) / supply_raw * 100.0)
                except (TypeError, ValueError):
                    continue
            amounts.sort(reverse=True)
            if amounts:
                out.top1_pct = amounts[0]
                out.top10_pct = sum(amounts[:10])
        return out

    def recent_signature_count(self, mint: str, limit: int = 25) -> int | None:
        """How many recent signatures touch this mint (activity signal)."""
        try:
            result = self._call(
                "getSignaturesForAddress", [mint, {"limit": limit}]
            )
        except Exception as exc:
            log.info("getSignaturesForAddress failed for %s: %s", mint, exc)
            return None
        return len(result) if isinstance(result, list) else None
