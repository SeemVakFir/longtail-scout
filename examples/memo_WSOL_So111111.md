# Due-diligence memo — ? (unknown name)

- **Mint:** `So11111111111111111111111111111111111111112`
- **Generated:** 2026-12-07T08:29:41.315894+00:00 (all figures as of this moment)
- **Discovered via:** CoinGecko manual (memo command)

## Screening
**Kept** — no hard rule triggered.
- ⚠️ CoinGecko token_info: CoinGecko /onchain/networks/solana/tokens/So11111111111111111111111111111111111111112 -> HTTP 401: {"status":{"timestamp":"2026-12-07T08:29:42.646Z","error_code":401,"error_message":"Requests without API key are not allowed for this endpoint. Sign up for an API plan at: https://www.coingecko.com/en
- ⚠️ CoinGecko token_pools: CoinGecko /onchain/networks/solana/tokens/So11111111111111111111111111111111111111112/pools -> HTTP 401: {"status":{"timestamp":"2026-12-07T08:29:48.670Z","error_code":401,"error_message":"Requests without API key are not allowed for this endpoint. Sign up for an API plan at: https://www.coingecko.com/en

## Score
**28/100 — pass**

- **Liquidity** 0/25 — no reserve_in_usd reported by CoinGecko — scored 0, not guessed
- **Activity** 0/20 — no pool context — scored 0
- **Distribution** 8/20 — holder concentration unavailable from CoinGecko and Solana RPC — neutral 8/20, flagged as unknown rather than assumed safe
- **Authority safety** 20/20 — mint authority renounced (null on-chain); freeze authority renounced (null on-chain) (Solana RPC getAccountInfo)
- **Age & stability** 0/15 — no pool context — scored 0

## Market data (CoinGecko)
No pool context available for this memo.

## On-chain cross-check (Solana RPC)
- Mint authority: renounced (null)
- Freeze authority: renounced (null)
- Supply: n/a
- Holder concentration: unavailable from both CoinGecko and Solana RPC (getTokenLargestAccounts failed: RPC getTokenLargestAccounts still rate-limited after retries: HTTP 429 from RPC (getTokenLargestAccounts)).

_Market and on-chain data by CoinGecko API (https://www.coingecko.com/en/api)._
