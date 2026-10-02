"""Load participant Score + TieBreaker from a submission folder."""

from __future__ import annotations

import importlib.util
import os
import sys

from .paths import ROOT, submission_dir


def _ensure_path():
    if ROOT not in sys.path:
        sys.path.insert(0, ROOT)


def _load_module(path: str, name: str):
    _ensure_path()
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ValueError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_score_file(path: str):
    module = _load_module(path, "submission_score_" + os.path.splitext(os.path.basename(path))[0])
    cls = getattr(module, "Score", None)
    if cls is None or not callable(getattr(cls, "score", None)):
        raise ValueError(f"{path}: must define `class Score` with `score(self, node, board)`")
    scorer = cls()
    prune = getattr(scorer, "prune", None)
    if prune is not None and not callable(prune):
        raise ValueError(f"{path}: `prune` must be callable if defined")
    return scorer


def load_tiebreaker_file(path: str):
    module = _load_module(path, "submission_tb_" + os.path.splitext(os.path.basename(path))[0])
    cls = getattr(module, "TieBreaker", None)
    if cls is None or not callable(getattr(cls, "key", None)):
        raise ValueError(f"{path}: must define `class TieBreaker` with `key(self, node, board)`")
    return cls()


def load_submission(name: str):
    """Load ``submissions/<name>/search.py`` + ``tiebreaker.py``."""
    folder = submission_dir(name)
    search_py = os.path.join(folder, "search.py")
    tb_py = os.path.join(folder, "tiebreaker.py")
    if not os.path.isfile(search_py):
        raise FileNotFoundError(f"{folder} needs search.py (class Score)")
    if not os.path.isfile(tb_py):
        raise FileNotFoundError(f"{folder} needs tiebreaker.py (class TieBreaker)")
    scorer = load_score_file(search_py)
    tb = load_tiebreaker_file(tb_py)
    return scorer, tb, folder
