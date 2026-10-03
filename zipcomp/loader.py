"""Load and validate a participant's ``Cost`` class from a submission folder."""

from __future__ import annotations

import importlib.util
import os
import sys

from .contract import SubmissionRejected, check_folder, check_runtime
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


def load_cost_file(path: str):
    """Import ``search.py`` and return a smoke-tested ``Cost()`` instance."""
    from helpers import CostFunction

    try:
        module = _load_module(path, "submission_cost_" + os.path.basename(os.path.dirname(path)))
    except Exception as e:  # noqa: BLE001
        raise SubmissionRejected(path, [f"import failed: {type(e).__name__}: {e}"]) from e
    cls = getattr(module, "Cost", None)
    if not (isinstance(cls, type) and issubclass(cls, CostFunction)):
        raise SubmissionRejected(path, ["`Cost` must subclass helpers.CostFunction"])
    try:
        instance = cls()
    except Exception as e:  # noqa: BLE001
        raise SubmissionRejected(path, [f"Cost() raised {type(e).__name__}: {e}"]) from e
    problems = check_runtime(instance)
    if problems:
        raise SubmissionRejected(path, problems)
    return instance


def validate_submission(name: str) -> list[str]:
    """All contract problems for ``submissions/<name>/`` (empty list = accepted)."""
    folder = submission_dir(name)
    problems = check_folder(folder)
    if problems:
        return problems
    try:
        load_cost_file(os.path.join(folder, "search.py"))
    except SubmissionRejected as e:
        return e.problems
    return []


def load_submission(name: str):
    """Validate and load ``submissions/<name>/search.py``. Returns (cost_fn, folder)."""
    folder = submission_dir(name)
    problems = check_folder(folder)
    if problems:
        raise SubmissionRejected(folder, problems)
    return load_cost_file(os.path.join(folder, "search.py")), folder
