# LongTail Scout — Live Pro Scan Brief

Date: 2026-12-07 (live run, CoinGecko Analyst Pro API via megafilter + new_pools)
Data source: CoinGecko API (Pro). Attribution: Market and on-chain data by CoinGecko API.

## Megafilter (networks=solana, reserve_in_usd_min=5000, pool_created_hour_max=72)
Pools returned: 20
- Blip / WBTC — reserve $70,416, h24 volume $3,178,439, created 2026-12-06T12:26:44Z, pool 2SsqUyn6b56CVFYPuntD7Yjz9XMZVVjEq6CFySjof46c
- QBTC / SOL — reserve $25,973, h24 volume $348,729, created 2026-12-06T16:47:42Z, pool 8XCYgR5xjribxgmvmLeGD6xtKXwLHfVE9A9bYcJSQUHa
- PumpFrog / SOL — reserve $97,340, h24 volume $1,507,822, created 2026-12-07T02:11:40Z, pool 4jMyuPXzdcK9y2h3RZVNYLvyqvE1RighzCsbwQYVt6NR
- LAURA / SOL — reserve $136,389, h24 volume $2,433,116, created 2026-12-07T00:45:46Z, pool bFFhKc4dHsiBBzgC4NkGWoWvmTQBJkq2NXTFS73PAHN
- MEME / SOL — reserve $59,425, h24 volume $1,414,937, created 2026-12-07T04:30:37Z, pool jHANpdyXRVPzZ8VX7PYWJk2ACNBhYerPhSv2SuqWfe2
- BITCOINER / WBTC — reserve $40,786, h24 volume $3,743,013, created 2026-12-07T01:03:45Z, pool GjEKrkpqLEyWAH8spViksbdXsQBJA3tBsihwih4MEbNn
- SATINU / SOL — reserve $50,137, h24 volume $1,478,195, created 2026-12-07T04:47:44Z, pool EqPDoXhYAgtupSPYUXnGxWyiGNKH1ZiFCVqCDJvQjH9k
- QRL / SOL — reserve $155,946, h24 volume $27,606,210, created 2026-12-07T07:28:14Z, pool F5Y3cT58Mn7DBcoyrejuBRKmyRMH5VRKMWCiMm18aiNJ
- Smug / SOL — reserve $10,253, h24 volume $297,651, created 2026-12-07T09:25:26Z, pool 9MMEuEoKTZCL3ivaRiTrztVHcUN6k8EFUXbSvzazZoQh
- QBTC / SOL — reserve $102,740, h24 volume $3,572,549, created 2026-12-07T11:28:03Z, pool 7ySAqgxFYm1M6LmPtbjEfpD5F5SF1zRN1TTRSunYkSir

## New pools (Solana)
Pools returned: 20
Hard rule liquidity >= $5,000: kept 3, dropped 17

Kept:
- QBTC / SOL — reserve $142,773, h24 volume $15,286, pool EPrPgYXUjMLdkg8y95Z5ZZsf2FRUSESrjrLW6mkMQEec
- KOLO / SOL — reserve $11,543, h24 volume $602, pool 9ZmdgymzccLqwGFnawSvgrXoJSsvDKs3mK5J9iUQMidH
- nice / SOL — reserve $11,807, h24 volume $10,406, pool 4HB65YpemiEDkkqUg2ZNoSKRvr6cv5VeMq7j8q8kopjf

Dropped (liquidity < $5,000):
- fog / SOL — reserve $3,271, pool 3pZVBrABu4Gtgw6NhfXBzhMwoTeyjiDr2Y8LNYHHZba3
- TEST / ACR — reserve $1,368, pool 4oZBMCuYfsaArKXrFNiWyP8UfQYHYrEu2FEx26qetTz2
- Najha / SOL — reserve $1,651, pool 7MnGnGZ5qHtbw54Nsq1fNQ8oLxRD3ES8hhnzxuYYBMez
- $PORN / SOL — reserve $1,403, pool 7b5YTNQoARBsVHyRpcF6ZjbWXH49dm8hztiqfRtw5D9m
- DOOROC / SOL — reserve $1,353, pool H9KYMyyLR5Mwpe3RSLdnKYMnUmYWacDLARzcozhnw9Pn
- BabyP / Bobo — reserve $1,004, pool 76S75jH42Yyw37KYbfmMnU8cXzf8Cd4KoeVYm3dV5UVt
- BSUIT / SOL — reserve $1,381, pool 8J6jK2Hk4U73nnyJntiovM2h1NQKXbijJx8wpm37fEjc
- GETPAID / SOL — reserve $819, pool 5TyYeZ4iPnbnTRB8kc6Fxe3ejjMz5rhKDNVgnvvUcTqV
- plmn / SOL — reserve $310, pool 6BdAbpLaRYjc3a3qZYKXaJnhnkuYypvWw5gcMcibBRNo
- NOJOB / SOL — reserve $1,385, pool 6CaCtGsGAMWW2PsxxrJ6WtLzEKr8Ye9Yyhcex3MNKrrW

Note: Full authority / holder-concentration screening requires per-token Solana RPC enrichment, run by the agent CLI on the shortlist.
