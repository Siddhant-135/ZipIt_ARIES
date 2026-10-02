"""Match recording (algorithm X vs board Y) for replay.

Storage format: JSON Lines, one event per line, so the file can be written
incrementally and streamed line-by-line to a viewer.

  {"type":"header", "algorithm":..., "tiebreaker":..., "board":{...}}
  {"type":"expand", "e":7, "p":3, "c":[i,j], "f":12.0, "tie":true, "bt":true}
  ...
  {"type":"end", "status":"solved", "solution":[[i,j],...], "stats":{...}}

Each expand event is a delta: the expansion id ``e``, the expansion id of its
parent ``p`` (-1 for the start) and the single cell ``c`` the snake moved
into. The search tree is therefore stored as a parent-pointer table, O(1) per
step instead of O(path length). A viewer keeps ``node[e] = (p, c)`` in memory
and rebuilds the snake at any frame by following parent pointers (at most
H*W hops), which also makes seeking/rewinding cheap.
"""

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

    def expand(self, node, cost, tie, backtrack):
        p = node.parent.eid if node.parent is not None else -1
        self._write({"type": "expand", "e": node.eid, "p": p, "c": list(self.board.rc(node.head)),
                     "f": cost, "tie": tie, "bt": backtrack})

    def finish(self, status, solution, stats):
        sol = [list(self.board.rc(c)) for c in solution] if solution else None
        clean = {k: v for k, v in stats.items() if k != "solution"}
        self._write({"type": "end", "status": status, "solution": sol, "stats": clean})
        self.f.close()
