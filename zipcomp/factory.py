"""Generate ``testcases/suite_N_K/`` folders from ``testcases/suites.json``.

Every board in a suite is N x N with exactly K numbers; walls vary per board
within the suite's ``walls`` range and never cut the hidden solution.
"""

from __future__ import annotations

import json
import os
import random
import shutil
import time

from .baselines import time_baselines
from .game import Board, validate_solution
from .generator import generate_board
from .paths import SUITES_CONFIG, TESTCASES, suite_name


def load_suites_config(path: str | None = None) -> dict:
    with open(path or SUITES_CONFIG) as f:
        return json.load(f)


def suite_specs(cfg: dict | None = None) -> list[dict]:
    """Suites from the config, each with its ``name`` filled in."""
    cfg = cfg or load_suites_config()
    return [dict(spec, name=suite_name(spec["n"], spec["k"])) for spec in cfg["suites"]]


def suite_weights() -> dict[str, float]:
    return {s["name"]: float(s["weight"]) for s in suite_specs()}


def generate_suite(spec: dict, n_boards: int, baseline_time_limit: float,
                   baseline_max_expansions: int, time_baselines_too: bool = True) -> str:
    n, k, name = int(spec["n"]), int(spec["k"]), spec["name"]
    wall_lo, wall_hi = spec.get("walls", [0, 0])
    seed = int(spec["seed"])
    rng = random.Random(seed)

    folder = os.path.join(TESTCASES, name)
    shutil.rmtree(folder, ignore_errors=True)
    os.makedirs(folder)

    boards = []
    for b in range(1, n_boards + 1):
        board_seed = seed + b * 1009
        board, path = generate_board(seed=board_seed, width=n, height=n, num_checkpoints=k,
                                     num_walls=rng.randint(wall_lo, wall_hi), board_id=f"board_{b:02d}")
        ok, msg = validate_solution(board, [board.idx(i, j) for i, j in path])
        if not ok:
            raise RuntimeError(f"{name}/{board.board_id}: generator path invalid: {msg}")
        d = board.to_dict()
        d["seed"] = board_seed
        d["reference_solution"] = [list(c) for c in path]
        boards.append(d)

    with open(os.path.join(folder, "boards.json"), "w") as f:
        json.dump({"suite": name, "n": n, "k": k, "boards": boards}, f, indent=1)
    with open(os.path.join(folder, "meta.json"), "w") as f:
        json.dump({"suite": name, "n": n, "k": k, "walls": [wall_lo, wall_hi], "seed": seed,
                   "n_boards": n_boards, "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S")}, f, indent=1)

    cache = {"boards": {}}
    if time_baselines_too:
        for d in boards:
            cache["boards"][d["id"]] = time_baselines(Board.from_dict(d), baseline_time_limit,
                                                      baseline_max_expansions)
    with open(os.path.join(folder, "baselines.json"), "w") as f:
        json.dump(cache, f, indent=1)
    print(f"wrote {n_boards} boards to {folder}")
    return folder


def generate_suites(only: list[str] | None = None, time_baselines_too: bool = True) -> list[str]:
    cfg = load_suites_config()
    out = []
    for spec in suite_specs(cfg):
        if only and spec["name"] not in only:
            continue
        out.append(generate_suite(spec, int(cfg.get("boards_per_suite", 10)),
                                  float(cfg.get("baseline_time_limit", 8.0)),
                                  int(cfg.get("baseline_max_expansions", 400_000)),
                                  time_baselines_too))
    return out
