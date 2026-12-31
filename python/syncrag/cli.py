from __future__ import annotations

import argparse
import sys
from pathlib import Path

from syncrag.exceptions import SyncragError
from syncrag.index import Index


def _cmd_sync(args: argparse.Namespace) -> int:
    with Index(args.path, embedding_provider=args.provider) as idx:
        stats = idx.sync()
        print(stats)
    return 0


def _cmd_query(args: argparse.Namespace) -> int:
    with Index(args.path, embedding_provider=args.provider) as idx:
        results = idx.query(args.text, top_k=args.top_k)
        if not results:
            print("no results")
            return 0
        for result in results:
            print(result)
    return 0


def _cmd_status(args: argparse.Namespace) -> int:
    with Index(args.path, embedding_provider=args.provider) as idx:
        stats = idx.stats()
        for key, value in stats.items():
            print(f"{key}: {value}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="syncrag")
    parser.add_argument(
        "--provider",
        default=None,
        help="embedding provider name (default: from config, else sentence_transformers)",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    sync_parser = subparsers.add_parser("sync", help="sync the index with the folder")
    sync_parser.add_argument("path", help="path to the folder to index")
    sync_parser.set_defaults(func=_cmd_sync)

    query_parser = subparsers.add_parser("query", help="query the index")
    query_parser.add_argument("path", help="path to the indexed folder")
    query_parser.add_argument("text", help="query text")
    query_parser.add_argument("--top-k", type=int, default=None)
    query_parser.set_defaults(func=_cmd_query)

    status_parser = subparsers.add_parser("status", help="show index statistics")
    status_parser.add_argument("path", help="path to the indexed folder")
    status_parser.set_defaults(func=_cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        return args.func(args)
    except SyncragError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
