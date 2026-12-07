# LongTail Scout — Solana New-Pool Due-Diligence Agent

> An autonomous agent that screens newly launched Solana DEX pools, scores them with
> fully traceable reasons, and writes due-diligence memos and a daily brief —
> powered by CoinGecko API data and Solana on-chain data.

<!-- Working title. Rename before submission if desired. -->

## The problem

Thousands of new pools launch on Solana DEXes every day. Most are illiquid, concentrated,
or outright rugs — and manual due diligence on each one is impossible. LongTail Scout does
the first pass automatically: it screens new pools against hard risk rules, scores the
survivors, and explains every number with a link back to the data behind it.

## What it does

1. **Scans** new Solana pools via the CoinGecko Onchain API (network: `solana`).
2. **Screens** them with the CoinGecko megafilter and hard rules (mint/freeze authority
   still live, thin liquidity, extreme holder concentration → dropped, with reasons).
3. **Enriches** each survivor with Solana JSON-RPC data (mint account, largest token
   accounts, supply, recent signatures) to cross-check what the API reports.
4. **Scores** each token 0–100 across liquidity, holder concentration, authority risk,
   pool age, and trading activity — every point traceable to a source.
5. **Reports**: a per-token due-diligence memo (Markdown + JSON) and a daily brief of
   the top candidates and the worst rejects, plus a watch loop that explains sharp
   moves ("why did it move?") using price action + category/trending data.

## Demo

- 🎥 Demo video (≤ 3 min): _TODO — add YouTube/Loom/X link before submission_
- 📸 Screenshots:

![Wrapped SOL memo — kept, score 28/100](assets/memo-wrapped-sol.png)

![USDC memo — dropped by hard rules](assets/memo-usdc-dropped.png)

- 📊 Live Pro scan (7 Dec 2026, Analyst key): [`examples/live-pro/brief.md`](examples/live-pro/brief.md) — megafilter returned 20 Solana pools, the new-pools feed returned 20 pools of which 3 passed the $5,000 liquidity hard rule.

## Setup

```bash
git clone <this repo>
cd coingecko-longtail-agent
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
pip install -e .       # makes the longtail_scout package importable
cp .env.example .env   # then fill in COINGECKO_API_KEY
```

**Keyless mode:** without `COINGECKO_API_KEY` the agent still runs — it talks
to the public CoinGecko host and the public Solana RPC — but CoinGecko's
onchain endpoints require at least a free Demo key, so pool discovery reports
HTTP 401 and memos fall back to Solana RPC data only, with every gap stated in
the output. Real keyless-mode output is in [`examples/`](examples/). With a
key (the hackathon Analyst key), the Pro host + megafilter unlock the full
pipeline with no other change.

## Usage

```bash
python -m longtail_scout.cli scan            # screen today's new Solana pools
python -m longtail_scout.cli memo <MINT>     # due-diligence memo for one token
python -m longtail_scout.cli watch           # watch loop + move explanations
python -m longtail_scout.cli brief           # render the daily brief
```

## How CoinGecko API is used

CoinGecko API is the core data source — the agent does not work without it.

| Purpose | Endpoint (Onchain / REST) |
| --- | --- |
| Discover new Solana pools | `GET /onchain/networks/solana/new_pools` |
| Screen pools by criteria | `GET /onchain/pools/megafilter` (Analyst plan; params used: `networks=solana`, `reserve_in_usd_min`, `h24_volume_usd_min`, `pool_created_hour_max` — path/params confirmed against docs.coingecko.com, Dec 2026). Screening falls back to the new_pools feed whenever the megafilter is unavailable. |
| Token metadata + security info | `GET /onchain/networks/solana/tokens/{address}` |
| Holder concentration | `GET /onchain/networks/solana/tokens/{address}/top_holders` |
| Pool trades & price action | `GET /onchain/networks/solana/pools/{address}/trades`, `.../ohlcv` |
| Market context for move explanations | `GET /onchain/networks/solana/trending_pools`, categories, top gainers/losers |

Market data shown in memos/briefs is attributed to CoinGecko (see Attribution).

## How Solana is used

- All screened markets are **Solana** DEX pools (CoinGecko network ID `solana`).
- The agent reads **Solana on-chain data** directly via Solana JSON-RPC
  (`getAccountInfo` on the mint to verify mint/freeze authority, `getTokenSupply`,
  `getTokenLargestAccounts` for holder concentration, `getSignaturesForAddress`
  for activity history) and cross-checks it against CoinGecko's reported figures.
- _Stretch (optional): anchor the daily brief's hash in a Solana Memo transaction
  so any brief can be verified against an on-chain timestamp._

## Scoring model

Deterministic and rule-based — the same inputs always produce the same score.
Hard rules drop a candidate before scoring (live mint authority, live freeze
authority, liquidity below $5,000, top-10 holder concentration above 95%).
Survivors are scored 0–100:

| Component | Max | Basis |
| --- | --- | --- |
| Liquidity depth | 25 | CoinGecko `reserve_in_usd`, log scale $1k→$1M |
| Trading activity | 20 | CoinGecko h24 volume/reserve turnover + h24 trade count |
| Holder distribution | 20 | Top-10 supply share (CoinGecko top_holders, Solana RPC fallback); ≤30% → full marks, ≥90% → 0 |
| Authority safety | 20 | Solana RPC: mint authority renounced (10) + freeze authority renounced (10) |
| Age & stability | 15 | CoinGecko pool age bands; −5 for extreme (>500%) h24 price moves |

Missing data is never guessed: the affected component takes a low, explicitly
flagged neutral value and the memo says the data was unavailable. Every score
ships with per-component reasons quoting the actual numbers and their source.
Unit tests (28, fixture-based) live in `tests/` — run `python -m pytest`.

## Built during the hackathon

This project was built from scratch during the CoinGecko × Superteam "Long Tail"
hackathon (1–15 December 2026).

- **7 Dec** — Concept, requirements extraction, scaffold. Full build pulled
  forward: CoinGecko client (pro/public modes, throttle + 429 backoff + disk
  cache), Solana RPC client (authority/supply/largest-accounts with rate-limit
  retries), hard-rule screening, deterministic scoring, memo + brief reporters,
  CLI (`ping / scan / memo / watch / brief`), 28 fixture-based unit tests
  (all passing), and a live keyless-mode smoke test — real memos in
  [`examples/`](examples/), including the hard rules firing on the real USDC
  mint. The Analyst-key live Pro scan ran the same day (megafilter +
  new_pools, both 200, brief in `examples/live-pro/`) and screenshots were
  added in `assets/`. Remaining before submission: demo video.

## Attribution

Market and on-chain data by [CoinGecko API](https://www.coingecko.com/en/api),
used in line with the CoinGecko attribution guide.

## Team

- **Project:** LongTail Scout
- **Team member:** Sem — Superteam username: SemVakfir, GitHub: SeemVakFir, X: @tiwtod
