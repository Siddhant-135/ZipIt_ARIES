"""Repo layout helpers. All tools resolve names like ``set_01`` / ``submission_01`` here."""

from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TESTCASES = os.path.join(ROOT, "testcases")
SUBMISSIONS = os.path.join(ROOT, "submissions")
CONFIG = os.path.join(ROOT, "config")
RANKING = os.path.join(ROOT, "ranking")
VISUALISER = os.path.join(ROOT, "visualiser")

SET_RE = re.compile(r"^set_(\d+)$")
SUB_RE = re.compile(r"^submission_(\d+)$")


def set_dir(name: str) -> str:
    if not SET_RE.match(name):
        raise ValueError(f"test set must look like set_01, got {name!r}")
    path = os.path.join(TESTCASES, name)
    if not os.path.isdir(path):
        raise FileNotFoundError(f"unknown test set {name} ({path})")
    return path


def set_boards_path(name: str) -> str:
    return os.path.join(set_dir(name), "boards.json")


def set_baselines_path(name: str) -> str:
    return os.path.join(set_dir(name), "baselines.json")


def submission_dir(name: str) -> str:
    if not SUB_RE.match(name):
        raise ValueError(f"submission must look like submission_01, got {name!r}")
    path = os.path.join(SUBMISSIONS, name)
    if not os.path.isdir(path):
        raise FileNotFoundError(f"unknown submission {name} ({path})")
    return path


def list_sets() -> list[str]:
    if not os.path.isdir(TESTCASES):
        return []
    found = []
    for name in os.listdir(TESTCASES):
        m = SET_RE.match(name)
        if m and os.path.isdir(os.path.join(TESTCASES, name)):
            found.append((int(m.group(1)), name))
    return [n for _, n in sorted(found)]


def list_submissions() -> list[str]:
    if not os.path.isdir(SUBMISSIONS):
        return []
    found = []
    for name in os.listdir(SUBMISSIONS):
        m = SUB_RE.match(name)
        if m and os.path.isdir(os.path.join(SUBMISSIONS, name)):
            found.append((int(m.group(1)), name))
    return [n for _, n in sorted(found)]


def next_set_name() -> str:
    nums = [int(SET_RE.match(n).group(1)) for n in list_sets()]
    nxt = (max(nums) + 1) if nums else 1
    return f"set_{nxt:02d}"
