"""orphan-index CLI — find abandoned good code on GitHub."""
from __future__ import annotations

import argparse
import json

from orphan_index.core import OrphanIndex


def cmd_scan(args):
    idx = OrphanIndex(args.db, token=args.token)
    if args.language:
        orphans = idx.scan_language(args.query, min_stars=args.min_stars,
                                    dormant_days=args.dormant, max_results=args.limit)
    else:
        orphans = idx.scan_topic(args.query, min_stars=args.min_stars,
                                 dormant_days=args.dormant, max_results=args.limit)
    if args.format == "json":
        print(json.dumps([vars(o) for o in orphans], indent=2))
    else:
        if not orphans:
            print(f"No orphans found for '{args.query}'")
            return 0
        for o in orphans:
            rescue = {"high": "***", "medium": "** ", "low": "*  "}.get(o.rescue_potential, "   ")
            print(f"  {rescue} {o.full_name:40s} {o.stars:>6}★  {o.days_dormant:>5}d  {o.death_cause:20s} {o.language}")
    return 0


def cmd_search(args):
    idx = OrphanIndex(args.db)
    results = idx.search(args.query, limit=args.limit)
    if args.format == "json":
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(f"  {r['full_name']:40s} {r['stars']:>6}★  {r['death_cause']:20s} {r['rescue_potential']}")
    return 0


def cmd_list(args):
    idx = OrphanIndex(args.db)
    results = idx.list_all(limit=args.limit, cause=args.cause, rescue=args.rescue)
    if args.format == "json":
        print(json.dumps(results, indent=2))
    else:
        for r in results:
            print(f"  {r['full_name']:40s} {r['stars']:>6}★  {r['days_dormant']:>5}d  {r['death_cause']:20s} [{r['rescue_potential']}]")
    return 0


def cmd_stats(args):
    idx = OrphanIndex(args.db)
    s = idx.stats()
    if args.format == "json":
        print(json.dumps(s, indent=2))
    else:
        print(f"Total indexed: {s['total_indexed']}")
        if s["by_death_cause"]:
            print("\nDeath causes:")
            for cause, cnt in s["by_death_cause"].items():
                print(f"  {cause}: {cnt}")
        if s["by_rescue_potential"]:
            print("\nRescue potential:")
            for rp, cnt in s["by_rescue_potential"].items():
                print(f"  {rp}: {cnt}")


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="orphan-index",
        description="Rescue shelter for abandoned good code. Find what died and why."
    )
    p.add_argument("--db", default="orphan_index.db")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.add_argument("--token", default="", help="GitHub API token")
    sub = p.add_subparsers(dest="command")

    scan_p = sub.add_parser("scan", help="Scan GitHub for orphaned repos")
    scan_p.add_argument("query", help="Topic or language to scan")
    scan_p.add_argument("--language", action="store_true", help="Treat query as language")
    scan_p.add_argument("--min-stars", type=int, default=50)
    scan_p.add_argument("--dormant", type=int, default=365, help="Days since last push")
    scan_p.add_argument("--limit", type=int, default=50)

    search_p = sub.add_parser("search", help="Search local index")
    search_p.add_argument("query")
    search_p.add_argument("--limit", type=int, default=20)

    list_p = sub.add_parser("list", help="List indexed orphans")
    list_p.add_argument("--limit", type=int, default=50)
    list_p.add_argument("--cause", default="", help="Filter by death cause")
    list_p.add_argument("--rescue", default="", help="Filter by rescue potential")

    sub.add_parser("stats", help="Show index statistics")

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if not args.command:
        parser.print_help()
        return 0
    dispatch = {"scan": cmd_scan, "search": cmd_search, "list": cmd_list, "stats": cmd_stats}
    return dispatch[args.command](args)
