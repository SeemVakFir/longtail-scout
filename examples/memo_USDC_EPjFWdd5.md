# Due-diligence memo — ? (unknown name)

- **Mint:** `EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v`
- **Generated:** 2026-12-07T08:30:07.613712+00:00 (all figures as of this moment)
- **Discovered via:** CoinGecko manual (memo command)

## Screening
**DROPPED** by hard rules:
- mint authority still live on-chain — supply can be inflated by BJE5MMbqXjVwjAF7oxwPYXnTXDyspzZyt4vwenNw5ruG (Solana RPC getAccountInfo)
- freeze authority still live on-chain — holder accounts can be frozen by 7dGbd2QZcCKcTndnHcTL8q7SMVXAkp688NTQYwrRCrar (Solana RPC getAccountInfo)
- ⚠️ CoinGecko token_info: CoinGecko /onchain/networks/solana/tokens/EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v -> HTTP 401: {"status":{"timestamp":"2026-12-07T08:30:11.813Z","error_code":401,"error_message":"Requests without API key are not allowed for this endpoint. Sign up for an API plan at: https://www.coingecko.com/en
- ⚠️ CoinGecko token_pools: CoinGecko /onchain/networks/solana/tokens/EPjFWdd5AufqSSqeM2qN1xzybapC8G4wEGGkZwyTDt1v/pools -> HTTP 401: {"status":{"timestamp":"2026-12-07T08:30:17.935Z","error_code":401,"error_message":"Requests without API key are not allowed for this endpoint. Sign up for an API plan at: https://www.coingecko.com/en

## Score
Not scored (dropped at screening).

## Market data (CoinGecko)
No pool context available for this memo.

## On-chain cross-check (Solana RPC)
- Mint authority: BJE5MMbqXjVwjAF7oxwPYXnTXDyspzZyt4vwenNw5ruG
- Freeze authority: 7dGbd2QZcCKcTndnHcTL8q7SMVXAkp688NTQYwrRCrar
- Supply: 8,165,793,826 (decimals 6, Solana RPC)
- Holder concentration: unavailable from both CoinGecko and Solana RPC (getTokenLargestAccounts failed: RPC getTokenLargestAccounts still rate-limited after retries: HTTP 429 from RPC (getTokenLargestAccounts)).

_Market and on-chain data by CoinGecko API (https://www.coingecko.com/en/api)._
