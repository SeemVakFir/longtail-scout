# Examples — real live output

The memos in this folder are **genuine output of the pipeline, generated live
on 7 Dec 2026** — not fixtures, not mock-ups.

They were produced in **keyless public mode** (no `COINGECKO_API_KEY`
configured), which is exactly the degraded mode the README describes:

- CoinGecko's onchain endpoints mostly reject keyless calls with HTTP 401
  (a free Demo key is the minimum; the hackathon Analyst key removes this).
  Each memo records those failures as flags instead of hiding them.
- Solana JSON-RPC data (mint/freeze authority, supply) is keyless and real:
  - `memo_…_So111111…` — Wrapped SOL: authorities renounced on-chain, kept
    and scored on the data that was available.
  - `memo_…_EPjFWdd5…` — USDC: **dropped by the hard rules** because its mint
    and freeze authorities are genuinely still live on-chain (Circle is a
    central issuer — the rule firing on a famous token is the point).

Once the Analyst key is configured, the same commands produce memos with
full CoinGecko pool context (liquidity, volume, age) and holder data.
Synthetic data used by the unit tests lives separately in `tests/fixtures/`
and is labelled as such.

## Live Pro scan — `live-pro/`

On 7 Dec 2026 the Analyst key was connected and the first live Pro scan ran:
`ping` returned 200, `new_pools` (Solana) returned 200 with 20 pools, and the
`megafilter` endpoint returned 200 with 20 pools. The raw responses are in
`live-pro/new_pools.json` and `live-pro/megafilter.json`, and the rendered
brief is `live-pro/brief.md`. Of the 20 newest pools, 3 passed the $5,000
liquidity hard rule and 17 were dropped on that rule alone.
