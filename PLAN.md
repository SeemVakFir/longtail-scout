# PLAN — LongTail Scout (CoinGecko "Long Tail: AI Agents" track)

## Hard deadlines (WIB)

| What | Deadline | Notes |
| --- | --- | --- |
| Claim free Analyst API key | **Sat 13 Dec 2026, 06:59 WIB** (12 Dec 23:59 UTC) | Form: https://tally.so/r/4arjxO — do it ASAP, key arrives by email |
| Submit project on Superteam Earn | **Tue 16 Dec 2026, 06:59 WIB** (15 Dec 23:59 UTC) | Target: submit Mon 15 Dec evening WIB for buffer |
| Winners announced | 22 Dec 2026 | Plan prizes activated by 15 Jan 2027 |

## Daily milestones

- **Mon 7 Dec — Fase 0 (done by agent).** Listing requirements extracted, concept
  locked, repo scaffolded. Sem: register Superteam Earn + submit API claim form.
  **Update (7 Dec, build pulled forward):** the 8–11 Dec engineering is DONE —
  data layer (CoinGecko client, pro/public modes, megafilter path confirmed
  against docs), Solana RPC enrichment, screening + scoring, reporters, CLI,
  28 unit tests passing, live keyless smoke test with real memos in
  `examples/`. Analyst key not yet in hand (Sem claimed it; vault entry was
  erroring) — the full keyed scan is the first task once the key lands.
  Remaining: keyed live scan + screenshots (was 12 Dec), demo video (14 Dec),
  submit (15 Dec).
- **Tue 8 Dec — Data layer.** CoinGecko client (REST, rate-limit aware, disk cache),
  `new_pools` + token info fetching end-to-end. If the Analyst key hasn't arrived,
  build against recorded fixtures + docs so nothing blocks.
- **Wed 9 Dec — Screening + scoring.** Megafilter screening, hard risk rules,
  0–100 scoring engine with traceable reasons. Unit tests on fixtures.
- **Thu 10 Dec — Solana enrichment.** JSON-RPC cross-checks (mint/freeze authority,
  token supply, largest accounts), memo reporter (Markdown + JSON).
- **Fri 11 Dec — Watch + brief.** Watch loop, "why did it move?" notes, daily brief
  renderer, CLI polish (`scan / memo / watch / brief`).
- **Sat 12 Dec — End-to-end + assets.** Full live run, screenshots/GIFs for README,
  README completed (CoinGecko + Solana sections final). ⚠️ Claim deadline passes
  06:59 this morning — key must already be claimed.
- **Sun 13 Dec — Buffer + public.** Fix day. Build-in-public post on X
  (tag @coingecko_api and @superteam) — posted by Sem. Demo dry run.
- **Mon 14 Dec — Demo video.** Record ≤ 3 min demo per script in PLAN notes,
  upload unlisted/public (YouTube/Loom/X) by Sem, link into README + submission draft.
- **Tue 15 Dec — Submit.** Final checks (no keys in repo, attribution present,
  judge can run from README), submit on Superteam Earn in the evening WIB.
- **Wed 16 Dec 06:59 WIB — hard deadline.** No work planned past this line.

## Bagian Sem (only Sem can do these)

- [ ] **Register a Superteam Earn account** (superteam.fun/earn) — the claim form
      requires a Superteam Earn profile link, so this comes first.
- [ ] **Fill the API claim form**: https://tally.so/r/4arjxO — fields: email (the API
      key is emailed here), name, X handle (optional), Superteam Earn profile link,
      GitHub profile URL (optional), country of residence (Indonesia — not on
      CoinGecko's excluded-countries list, verified 7 Dec 2026).
      Deadline **13 Dec 06:59 WIB** — best done 7–8 Dec.
- [ ] **Create the public GitHub repo** under Sem's account (SeemVakFir) when the
      agent says the code is ready to push (agent prepares all contents).
- [ ] **Post build-in-public updates on X** (drafts prepared by agent), tagging
      @coingecko_api and @superteam — recommended by the listing, not mandatory.
- [ ] **Upload the demo video** (YouTube/Loom/X, viewable by anyone with the link).
- [ ] **Submit on Superteam Earn** before 16 Dec 06:59 WIB — the submission form
      asks for project name, links (repo, video, live demo/repo), and team X
      name(s); agent pre-fills a checklist of exact values to paste.
- [ ] If we win: provide the CoinGecko account email for plan activation within
      14 days of the 22 Dec announcement (and USDC payout goes through Earn).

## Demo video script (≤ 3 min)

1. **0:00–0:20** Problem: thousands of new Solana pools daily, most are rugs;
   manual due diligence doesn't scale.
2. **0:20–1:20** Live `scan`: new pools stream in, hard rules drop obvious risks,
   shortlist appears with scores and reasons.
3. **1:20–2:10** Open one memo: accepted token vs rejected rug side by side —
   every figure linked to CoinGecko / Solana RPC sources.
4. **2:10–2:45** Watch loop catches a sharp move → "why did it move?" note;
   show the daily brief output.
5. **2:45–3:00** Recap: CoinGecko API at the core, Solana on-chain cross-checks,
   attribution, repo link.

## Risks & mitigations

- **API key delivery time unknown** after the claim form → build client against
  fixtures/docs first; swap in key when it lands. Megafilter is Analyst-only, so
  screening must degrade gracefully to basic filters without it.
- **KYC / payout mechanics not stated on the listing page** → USDC is paid by
  Superteam through Earn; assume a Solana wallet must be connected to the Earn
  profile. Confirm during registration.
- **"Builder Kit recipe with a new skin" is explicitly not considered** → the
  concept differentiates via Solana RPC cross-checks + scoring-with-reasons +
  move explanations; do not copy the Builder Kit's new-pool scout as-is.
- **Leaked keys / fabricated results = disqualification** → `.env` gitignored,
  fixtures clearly labelled as test fixtures, all reported numbers from live data.
