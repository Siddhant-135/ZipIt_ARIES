"""Record one match (algorithm X vs board Y) to replays/<X>__<Y>.jsonl.

  python record_match.py submissions/example_search.py board_07
"""

import argparse
import os

from zipcomp.engine import best_cost_search
from zipcomp.game import load_suite
from zipcomp.loader import load_search, load_tiebreaker
from zipcomp.replay import Recorder

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("search")
    ap.add_argument("board_id")
    ap.add_argument("--tiebreaker", default=os.path.join(HERE, "tiebreakers", "greater_ij.py"))
    ap.add_argument("--suite", default=os.path.join(HERE, "testcases", "boards.json"))
    ap.add_argument("--max-expansions", type=int, default=50_000)
    args = ap.parse_args()

    search = load_search(args.search)
    tb = load_tiebreaker(args.tiebreaker)
    name = getattr(search, "name", os.path.splitext(os.path.basename(args.search))[0])
    tb_name = getattr(tb, "name", os.path.basename(args.tiebreaker))
    board = next((b for b in load_suite(args.suite) if b.board_id == args.board_id), None)
    if board is None:
        raise SystemExit(f"unknown board {args.board_id}")

    os.makedirs(os.path.join(HERE, "replays"), exist_ok=True)
    out = os.path.join(HERE, "replays", f"{name}__{board.board_id}.jsonl")
    rec = Recorder(out, board, name, tb_name)
    stats = best_cost_search(board, search, tb, args.max_expansions, recorder=rec)
    print(f"{name} vs {board.board_id}: {stats['status']}, {stats['expansions']} expansions -> {out}")


if __name__ == "__main__":
    main()
