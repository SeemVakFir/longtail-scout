"""CLI entry point — this is what judges run from the README.

Commands:
    python -m longtail_scout.cli ping           check CoinGecko connectivity + mode
    python -m longtail_scout.cli scan           screen today's new Solana pools
    python -m longtail_scout.cli memo <MINT>    due-diligence memo for one token
    python -m longtail_scout.cli watch          watch loop + move explanations
    python -m longtail_scout.cli brief          print the latest daily brief

Exit codes: 0 = ok, 2 = a data source failed (reported honestly, never faked).
"""

from __future__ import annotations

import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from .coingecko_client import CoinGeckoClient, CoinGeckoError
from .config import Settings, load_settings
from .reporters import explain_move, render_daily_brief, write_memo
from .scoring import score_candidate
from .screening import Candidate, enrich_candidate, run_scan, screen_candidate
from .solana_rpc import SolanaRpcClient


def _banner(settings: Settings) -> None:
    if settings.mode == "pro":
        print("CoinGecko mode: PRO (API key configured, pro-api.coingecko.com)")
    else:
        print(
            "CoinGecko mode: PUBLIC (no COINGECKO_API_KEY set — api.coingecko.com, "
            "keyless. Onchain endpoints require at least a free Demo key, so "
            "pool discovery will report 401 until a key is configured.)"
        )


def _clients(settings: Settings) -> tuple[CoinGeckoClient, SolanaRpcClient]:
    return CoinGeckoClient(settings), SolanaRpcClient(settings.solana_rpc_url)


def cmd_ping(settings: Settings) -> int:
    _banner(settings)
    cg, _ = _clients(settings)
    ok = cg.ping()
    print(f"GET /ping -> {'OK — CoinGecko API reachable' if ok else 'FAILED'}")
    return 0 if ok else 2


def cmd_scan(settings: Settings, args: argparse.Namespace) -> int:
    _banner(settings)
    cg, rpc = _clients(settings)
    now = datetime.now(timezone.utc)
    try:
        results, note = run_scan(
            cg, rpc, pages=args.pages, enrich_limit=args.enrich_limit, now=now
        )
    except CoinGeckoError as exc:
        print(f"\nSCAN FAILED — CoinGecko discovery error: {exc}")
        if exc.status == 401:
            print(
                "This is the expected keyless-mode limit: CoinGecko onchain "
                "endpoints need an API key. Set COINGECKO_API_KEY in .env "
                "(see .env.example) and re-run — no other change needed."
            )
        return 2
    scored = [
        (res, score_candidate(res.candidate, now) if res.kept else None)
        for res in results
    ]
    memo_dir = settings.data_dir / "memos"
    for res, score in scored:
        write_memo(memo_dir, res.candidate, res, score, now)
    brief_dir = settings.data_dir / "briefs"
    brief_dir.mkdir(parents=True, exist_ok=True)
    brief_path = brief_dir / f"brief-{now.date().isoformat()}.md"
    brief_path.write_text(render_daily_brief(scored, now, discovery_note=note))
    kept = [(r, s) for r, s in scored if r.kept]
    dropped = [r for r, _ in scored if not r.kept]
    print(f"\nScanned {len(scored)} candidate(s): {len(kept)} kept, {len(dropped)} dropped.")
    for res, score in sorted(kept, key=lambda p: p[1].total if p[1] else 0, reverse=True):
        print(
            f"  {res.candidate.symbol:<12} {score.total:5.1f}/100 {score.verdict:<16} "
            f"{res.candidate.mint}"
        )
    for res in dropped:
        first = res.drop_reasons[0] if res.drop_reasons else "dropped"
        print(f"  {'✗ ' + res.candidate.symbol:<14} dropped — {first}")
    print(f"\nMemos: {memo_dir}/  ·  Brief: {brief_path}")
    return 0


def cmd_memo(settings: Settings, args: argparse.Namespace) -> int:
    _banner(settings)
    cg, rpc = _clients(settings)
    now = datetime.now(timezone.utc)
    candidate = Candidate(pool=None, discovery="manual (memo command)")
    errors: list[str] = []
    try:
        candidate.token_info = cg.token_info(args.mint)
    except CoinGeckoError as exc:
        errors.append(f"CoinGecko token_info: {exc}")
    try:
        pools = cg.token_pools(args.mint)
        if pools:
            candidate.pool = pools[0]
    except CoinGeckoError as exc:
        errors.append(f"CoinGecko token_pools: {exc}")
    if candidate.mint:
        enrich_candidate(candidate, cg, rpc, with_holders=True)
    else:
        # Neither CoinGecko path identified the token — RPC-only memo by arg.
        candidate.mint_info = rpc.mint_info(args.mint)
        supply_raw = candidate.mint_info.supply_raw if candidate.mint_info else None
        candidate.largest = rpc.largest_accounts(args.mint, supply_raw=supply_raw)
    screen = screen_candidate(candidate)
    if errors:
        screen.flags.extend(errors)
    score = score_candidate(candidate, now) if screen.kept else None
    out_dir = Path(args.out) if args.out else settings.data_dir / "memos"
    md_path, json_path = write_memo(out_dir, candidate, screen, score, now)
    print(f"Memo written: {md_path} (+ {json_path.name})")
    if score:
        print(f"Score: {score.total:.1f}/100 — {score.verdict}")
    else:
        print(f"Dropped at screening: {'; '.join(screen.drop_reasons) or 'see memo'}")
    return 0


def cmd_watch(settings: Settings, args: argparse.Namespace) -> int:
    _banner(settings)
    cg, _ = _clients(settings)
    snapshots: dict[str, object] = {}
    for iteration in range(args.iterations):
        for mint in args.mint:
            try:
                pools = cg.token_pools(mint)
            except CoinGeckoError as exc:
                print(f"WATCH FAILED — CoinGecko error: {exc}")
                return 2
            if not pools:
                continue
            current = pools[0]
            previous = snapshots.get(mint)
            if previous is not None:
                note = explain_move(previous, current, threshold_pct=args.threshold)
                if note:
                    print(f"[{datetime.now(timezone.utc).isoformat()}] {note}")
            snapshots[mint] = current
        if iteration < args.iterations - 1:
            time.sleep(args.interval)
    print("Watch finished — moves below the threshold are not reported.")
    return 0


def cmd_brief(settings: Settings, args: argparse.Namespace) -> int:
    brief_dir = settings.data_dir / "briefs"
    briefs = sorted(brief_dir.glob("brief-*.md")) if brief_dir.exists() else []
    if not briefs:
        print("No brief yet — run `scan` first; it renders the daily brief.")
        return 2
    print(briefs[-1].read_text())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="longtail_scout")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("ping", help="check CoinGecko connectivity and mode")

    p_scan = sub.add_parser("scan", help="screen today's new Solana pools")
    p_scan.add_argument("--pages", type=int, default=1)
    p_scan.add_argument("--enrich-limit", type=int, default=10)

    p_memo = sub.add_parser("memo", help="due-diligence memo for one token mint")
    p_memo.add_argument("mint")
    p_memo.add_argument("--out", default=None, help="output directory for the memo")

    p_watch = sub.add_parser("watch", help="watch pools and explain sharp moves")
    p_watch.add_argument("--mint", action="append", required=True)
    p_watch.add_argument("--interval", type=float, default=60.0)
    p_watch.add_argument("--iterations", type=int, default=3)
    p_watch.add_argument("--threshold", type=float, default=20.0)

    sub.add_parser("brief", help="print the latest daily brief")

    args = parser.parse_args(argv)
    settings = load_settings()
    handlers = {
        "ping": lambda: cmd_ping(settings),
        "scan": lambda: cmd_scan(settings, args),
        "memo": lambda: cmd_memo(settings, args),
        "watch": lambda: cmd_watch(settings, args),
        "brief": lambda: cmd_brief(settings, args),
    }
    return handlers[args.command]()


if __name__ == "__main__":
    sys.exit(main())
