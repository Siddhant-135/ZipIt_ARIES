"""Deprecated. Use ``python3 cli.py record submission_01 board_01 --set set_01``."""

from __future__ import annotations

import argparse
import sys

from zipcomp.record import record_match


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("submission", help="e.g. submission_01")
    ap.add_argument("board_id")
    ap.add_argument("--set", default="set_01")
    args = ap.parse_args()
    if args.submission.endswith(".py"):
        print("Pass a folder name like submission_01, not a .py path.", file=sys.stderr)
        sys.exit(2)
    info = record_match(args.submission, args.board_id, args.set)
    print(f"{args.submission} vs {args.board_id}: {info['status']}, "
          f"{info['expansions']} expansions -> {info['path']}")


if __name__ == "__main__":
    main()
