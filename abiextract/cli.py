"""Command line entry point for abiextract."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .abi import load_abi, selectors, topics
from .store import AbiStore


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="abiextract",
        description="Pull selectors and event topics out of an ABI JSON file.",
    )
    parser.add_argument("abi", help="path to the ABI JSON file")
    parser.add_argument("--selectors", action="store_true", help="only print function selectors")
    parser.add_argument("--events", action="store_true", help="only print event topics")
    parser.add_argument("--db", help="persist rows into this sqlite file")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    return parser


def collect(abi: list[dict], want_selectors: bool, want_events: bool) -> list[dict]:
    rows: list[dict] = []
    if want_selectors:
        rows.extend(selectors(abi))
    if want_events:
        rows.extend(topics(abi))
    return rows


def render_text(rows: list[dict]) -> str:
    width = max((len(row["signature"]) for row in rows), default=0)
    lines = []
    for row in rows:
        lines.append(
            "%s  %s  %s" % (row["hash"], row["signature"].ljust(width), row["kind"])
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    neither = not (args.selectors or args.events)
    want_selectors = args.selectors or neither
    want_events = args.events or neither
    try:
        abi = load_abi(args.abi)
    except (OSError, ValueError) as exc:
        print("abiextract: %s" % exc, file=sys.stderr)
        return 2
    rows = collect(abi, want_selectors, want_events)
    if args.db:
        with AbiStore(args.db) as store:
            store.save(rows, Path(args.abi).name)
    if args.format == "json":
        print(json.dumps(rows, indent=2))
    else:
        print(render_text(rows))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
