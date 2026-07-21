"""Command line entry point for abiextract."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from .abi import collect, load_abi
from .store import SelectorStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="abiextract",
        description="Extract function selectors and event topics from an ABI JSON file.",
    )
    parser.add_argument("abi", nargs="?", help="path to the ABI JSON file")
    parser.add_argument("--selectors", action="store_true", help="print function selectors only")
    parser.add_argument("--events", action="store_true", help="print event topics only")
    parser.add_argument("--json", dest="as_json", action="store_true", help="emit JSON instead of a table")
    parser.add_argument("--db", help="sqlite database used with --save or --list")
    parser.add_argument("--save", action="store_true", help="store the results in the database")
    parser.add_argument("--list", dest="list_saved", action="store_true", help="print rows stored in the database")
    return parser


def _render(records: list[dict], as_json: bool) -> str:
    if as_json:
        return json.dumps(records, indent=2)
    lines = [f"{row['hash']}  {row['kind']:<8} {row['signature']}" for row in records]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_saved:
        if not args.db:
            print("--list needs --db", file=sys.stderr)
            return 2
        with SelectorStore(args.db) as store:
            rows = store.all()
        print(_render(rows, args.as_json) or "no rows stored")
        return 0

    if not args.abi:
        print("an ABI file is required", file=sys.stderr)
        return 2

    try:
        abi = load_abi(Path(args.abi))
    except OSError as exc:
        print(f"cannot read {args.abi}: {exc}", file=sys.stderr)
        return 2
    except ValueError as exc:
        print(f"invalid ABI in {args.abi}: {exc}", file=sys.stderr)
        return 2

    want_selectors = args.selectors or not args.events
    want_events = args.events or not args.selectors
    records = collect(abi, want_selectors=want_selectors, want_events=want_events)

    if not records:
        print("no functions or events found", file=sys.stderr)
        return 1

    print(_render(records, args.as_json))

    if args.save:
        if not args.db:
            print("--save needs --db", file=sys.stderr)
            return 2
        with SelectorStore(args.db) as store:
            written = store.save(records, source=str(args.abi))
        print(f"stored {written} rows in {args.db}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
