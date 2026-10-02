"""Shared numeric summaries (geomean, CV, bootstrap CI)."""

from __future__ import annotations

import math
import random
import statistics


def geomean(xs) -> float | None:
    xs = [x for x in xs if x is not None and x > 0]
    if not xs:
        return None
    return math.exp(statistics.fmean(math.log(x) for x in xs))


def median(xs) -> float | None:
    xs = list(xs)
    if not xs:
        return None
    return float(statistics.median(xs))


def mean_var_std(xs) -> tuple[float, float, float]:
    xs = list(xs)
    if not xs:
        return 0.0, 0.0, 0.0
    if len(xs) == 1:
        return float(xs[0]), 0.0, 0.0
    return statistics.fmean(xs), statistics.variance(xs), statistics.stdev(xs)


def cv(xs) -> float | None:
    """Coefficient of variation (sample std / mean)."""
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return None
    m = statistics.fmean(xs)
    if m == 0:
        return None
    return statistics.stdev(xs) / m


def relative_discrepancy(a: float, b: float) -> float:
    """|a-b| / ((a+b)/2) as in timing.txt. 0 if both are 0."""
    mid = (a + b) / 2.0
    if mid == 0:
        return 0.0
    return abs(a - b) / mid


def bootstrap_ci(xs, stat_fn=None, n_boot: int = 2000, alpha: float = 0.05,
                 seed: int = 0) -> tuple[float | None, float | None, float | None]:
    """Return (point, lo, hi) for a statistic of ``xs``. Default statistic: median."""
    xs = [x for x in xs if x is not None]
    if not xs:
        return None, None, None
    if stat_fn is None:
        stat_fn = statistics.median
    point = float(stat_fn(xs))
    if len(xs) == 1:
        return point, point, point
    rng = random.Random(seed)
    n = len(xs)
    samples = []
    for _ in range(n_boot):
        draw = [xs[rng.randrange(n)] for _ in range(n)]
        samples.append(float(stat_fn(draw)))
    samples.sort()
    lo_i = int(alpha / 2 * (n_boot - 1))
    hi_i = int((1 - alpha / 2) * (n_boot - 1))
    return point, samples[lo_i], samples[hi_i]
