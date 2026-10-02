"""Record algorithm X vs board Y as parent-pointer JSONL."""

from __future__ import annotations

import json


class Recorder:
    def __init__(self, path: str, board, algorithm: str, tiebreaker: str):
        self.board = board
        self.f = open(path, "w")
        self._write({"type": "header", "algorithm": algorithm, "tiebreaker": tiebreaker,
                     "board": board.to_dict()})

    def _write(self, obj):
        self.f.write(json.dumps(obj, separators=(",", ":")) + "\n")

    def expand(self, node, score, tie, backtrack):
        p = node.parent.eid if node.parent is not None else -1
        # ``s`` is the node score (higher was better). ``f`` is the same value
        # kept for older replay viewers that expected a cost field.
        self._write({"type": "expand", "e": node.eid, "p": p, "c": list(self.board.rc(node.head)),
                     "s": score, "f": score, "tie": tie, "bt": backtrack})

    def finish(self, status, solution, stats):
        sol = [list(self.board.rc(c)) for c in solution] if solution else None
        clean = {k: v for k, v in stats.items() if k != "solution"}
        self._write({"type": "end", "status": status, "solution": sol, "stats": clean})
        self.f.close()
