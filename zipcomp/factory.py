"""Generate the next testcases/set_NN folder from testcases/config.json."""

from __future__ import annotations

import json
import os
import random
import time

from .baselines import BASELINES
from .eval import time_baselines_for_board
from .game import validate_solution
from .generator import generate_board
from .paths import TESTCASES, next_set_name


def load_factory_config(path: str | None = None) -> dict:
    path = path or os.path.join(TESTCASES, "config.json")
    with open(path) as f:
        cfg = json.load(f)
    return cfg


def _board_hw(cfg: dict) -> tuple[int, int]:
    size = cfg.get("board_size", 8)
    if isinstance(size, list):
        if len(size) == 1:
            return int(size[0]), int(size[0])
        return int(size[0]), int(size[1])
    return int(size), int(size)


def _inclusive_pair(value, default) -> tuple[int, int]:
    if value is None:
        value = default
    if isinstance(value, list):
        lo, hi = int(value[0]), int(value[-1])
        if lo > hi:
            lo, hi = hi, lo
        return lo, hi
    v = int(value)
    return v, v


def generate_set(config_path: str | None = None, out_name: str | None = None,
                 time_baselines: bool = True) -> str:
    cfg = load_factory_config(config_path)
    n_cases = int(cfg.get("n_cases", 20))
    height, width = _board_hw(cfg)
    cp_lo, cp_hi = _inclusive_pair(cfg.get("checkpoints", [8, 16]), [8, 16])
    wall_lo, wall_hi = _inclusive_pair(cfg.get("walls", [0, 6]), [0, 6])
    seed = int(cfg.get("seed", 20261003))
    rng = random.Random(seed)

    name = out_name or next_set_name()
    folder = os.path.join(TESTCASES, name)
    os.makedirs(folder, exist_ok=True)

    boards = []
    for k in range(1, n_cases + 1):
        n_cp = rng.randint(cp_lo, cp_hi)
        n_walls = rng.randint(wall_lo, wall_hi)
        board_seed = seed + k * 1009
        board, path = generate_board(
            seed=board_seed,
            width=width,
            height=height,
            num_checkpoints=n_cp,
            num_walls=n_walls,
            board_id=f"board_{k:02d}",
        )
        flat = [board.idx(i, j) for i, j in path]
        ok, msg = validate_solution(board, flat)
        if not ok:
            raise RuntimeError(f"{board.board_id} generator path invalid: {msg}")
        d = board.to_dict()
        d["seed"] = board_seed
        d["num_checkpoints"] = n_cp
        d["num_walls"] = n_walls
        d["reference_solution"] = [list(c) for c in path]
        boards.append(d)

    boards_path = os.path.join(folder, "boards.json")
    with open(boards_path, "w") as f:
        json.dump({
            "size": [height, width],
            "checkpoints": [cp_lo, cp_hi],
            "walls": [wall_lo, wall_hi],
            "boards": boards,
        }, f, indent=1)

    meta = {
        "set": name,
        "config": cfg,
        "seed": seed,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "n_boards": n_cases,
        "board_size": [height, width],
        "checkpoint_range": [cp_lo, cp_hi],
        "wall_range": [wall_lo, wall_hi],
    }
    with open(os.path.join(folder, "meta.json"), "w") as f:
        json.dump(meta, f, indent=1)

    if time_baselines:
        from .game import Board
        b_runs = int(cfg.get("baseline_runs", 2))
        b_tl = float(cfg.get("baseline_time_limit", 15.0))
        b_exp = int(cfg.get("baseline_max_expansions", 2_000_000))
        cache = {
            "tag": f"{name}|runs={b_runs}|tl={b_tl}|exp={b_exp}",
            "boards": {},
            "timed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        print(f"timing baselines ({', '.join(BASELINES)}) × {b_runs} runs, time_limit={b_tl}s")
        for d in boards:
            board = Board.from_dict(d)
            print(f"  {board.board_id} ...", flush=True)
            cache["boards"][board.board_id] = time_baselines_for_board(board, b_runs, b_tl, b_exp)
        with open(os.path.join(folder, "baselines.json"), "w") as f:
            json.dump(cache, f, indent=1)
    else:
        with open(os.path.join(folder, "baselines.json"), "w") as f:
            json.dump({"tag": "deferred", "boards": {}}, f, indent=1)

    print(f"wrote {n_cases} boards to {folder}")
    return folder
