"""Generate the 20-board test suite (7x7, 8 checkpoints).

Boards 01-10 have no walls; boards 11-20 have 2-6 walls. Seeds are fixed, so
the suite is reproducible. The hidden generator path is stored only to prove
solvability; solvers never see it.
"""

import argparse
import json
import os

from zipcomp.game import validate_solution
from zipcomp.generator import generate_board

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--size", type=int, default=7)
    ap.add_argument("--checkpoints", type=int, default=8)
    ap.add_argument("--out", default=os.path.join(HERE, "testcases", "boards.json"))
    args = ap.parse_args()

    boards = []
    for k in range(1, args.count + 1):
        walls = 0 if k <= args.count // 2 else 2 + (k % 5)
        board, path = generate_board(seed=1000 + k, width=args.size, height=args.size,
                                     num_checkpoints=args.checkpoints, num_walls=walls,
                                     board_id=f"board_{k:02d}")
        ok, msg = validate_solution(board, [board.idx(i, j) for i, j in path])
        assert ok, msg
        d = board.to_dict()
        d["seed"] = 1000 + k
        d["reference_solution"] = [list(c) for c in path]
        boards.append(d)

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as f:
        json.dump({"size": [args.size, args.size], "checkpoints": args.checkpoints, "boards": boards}, f, indent=1)
    print(f"wrote {len(boards)} boards to {args.out}")


if __name__ == "__main__":
    main()
