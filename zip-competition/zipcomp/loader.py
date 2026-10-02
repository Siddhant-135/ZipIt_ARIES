"""Load participant-supplied Python files (search class, tie-breaker class)."""

from __future__ import annotations

import importlib.util
import os


def _load_module(path: str):
    name = "submission_" + os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_search(path: str):
    module = _load_module(path)
    cls = getattr(module, "Search", None)
    if cls is None or not callable(getattr(cls, "cost", None)):
        raise ValueError(f"{path}: must define `class Search` with a `cost(self, node, board)` method")
    return cls()


def load_tiebreaker(path: str):
    module = _load_module(path)
    cls = getattr(module, "TieBreaker", None)
    if cls is None or not callable(getattr(cls, "key", None)):
        raise ValueError(f"{path}: must define `class TieBreaker` with a `key(self, node, board)` method")
    return cls()
