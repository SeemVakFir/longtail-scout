# Submission Checklist — LongTail Scout

Prepared 7 Dec 2026 for the submission session tonight (20:00 WIB).
Status key: `DONE` / `DONE` / `TODO-SEM` / `TODO-AGENT`

## Exact values for the Superteam Earn submission form

| Field | Value |
| --- | --- |
| Project name | LongTail Scout |
| Track | AI Agents |
| Listing | Long Tail: AI Agents (CoinGecko) |
| Listing URL | https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/ |
| Deadline | 16 Des 2026, 06:59 WIB |
| Team member | Sem |
| Superteam username | SemVakfir |
| GitHub | SeemVakFir |
| X | @tiwtod |

Do not invent any other value. Repo URL and demo-video URL are filled in
only once they really exist (see steps below) — never before.

## Requirements checklist

| Requirement | Status | Notes |
| --- | --- | --- |
| Public GitHub repo | TODO-AGENT | Not created yet. No commit/push has been made. Agent creates the repo, then Sem checks it is public before submitting. |
| Demo video ≤ 3 minutes, public link | TODO-SEM | Not recorded/uploaded yet. Sem records/uploads (YouTube/Loom/X); script is in PLAN.md. No video link exists yet — README Demo section still says TODO, on purpose. |
| README — Setup section + `.env.example` | DONE | Setup section is in README.md; `.env.example` exists in repo root. |
| README — "How CoinGecko API is used" section | DONE | Present in README.md with endpoint table. |
| README — "How Solana is used" section | DONE | Present in README.md (JSON-RPC cross-checks). |
| README — Team section matches form | DONE | Updated 7 Dec 2026: Project LongTail Scout; Sem (Superteam SemVakfir, GitHub SeemVakFir, X @tiwtod). |
| Screenshots / GIFs (2–4) | DONE | 2 PNGs in `assets/`, rendered 7 Dec 2026 from the real keyless-mode memos in `examples/`: `assets/memo-wrapped-sol.png` (Wrapped SOL, kept, 28/100) and `assets/memo-usdc-dropped.png` (USDC, dropped by hard rules). They are simple text renders of real output — no fabricated data. |
| CoinGecko attribution on all data displays | DONE | Attribution section in README.md; attribution line in the example memos and in both screenshot PNGs. |
| API key in `.env` (Analyst key, safe path only — never via chat) | DONE | No `.env` file exists in the tree (verified 7 Dec 2026). Key connected securely via Muse custom connector custom.coingecko on 7 Dec 2026 (never entered chat or any file). Key leak = disqualification. |
| Live Pro-mode scan (full pipeline + megafilter) + real brief saved | DONE | Ran 7 Dec 2026 via the secure connector: ping 200, new_pools 200 (20 pools), megafilter 200 (20 pools). Real brief saved in examples/live-pro/brief.md with raw JSON. |
| Unit tests passing | DONE | `pytest -q` → 28 passed (verified 7 Dec 2026). |
| Secret hygiene check | DONE | Tree grepped 7 Dec 2026 for API-key / private-key patterns: no real secret found (only a clearly labelled placeholder test value in tests), and no `.env` file present. Re-run after the key is added and before any push. |
| Submit the form on Superteam Earn | TODO-SEM | Sem submits from his own Superteam account (SemVakfir) — see ordered steps below. |

## Ordered submission steps for tonight

1. **TODO-SEM / DONE — Key, safely.** Sem provides the Analyst
   key through a safe path only (never paste it in chat). Agent puts it in a
   local `.env` (gitignored) and confirms the file is not tracked.
2. **TODO-AGENT — Live Pro scan.** Run `ping` then `scan` in Pro mode
   (megafilter active), save the real daily brief, and keep the output as
   submission evidence. If the scan fails, report the real error — do not
   substitute fixture data.
3. **TODO-AGENT — Final checks.** Re-run `pytest -q` (expect 28 passed),
   re-run the secret grep, confirm no `.env` or key is staged for commit.
4. **TODO-AGENT — Public repo.** Create the public GitHub repo, commit and
   push, and verify the repo page loads publicly with README, `.env.example`,
   `examples/`, and `assets/` visible.
5. **TODO-SEM — Demo video.** Sem records/uploads the demo video
   (≤ 3 minutes, public; script in PLAN.md), then the agent adds the real
   video link to the README Demo section and pushes that one change.
6. **TODO-SEM — Submit.** Sem opens
   https://superteam.fun/earn/listing/long-tail-ai-agents-with-coingecko-data/
   while logged in as SemVakfir, submits the AI Agents track entry for
   **LongTail Scout**, and pastes the real repo URL and real video URL.
7. **TODO-SEM — Confirm.** Sem saves/screenshots the submission confirmation
   and reports it back so the result can be tracked until winners are
   announced (22 Des 2026).
