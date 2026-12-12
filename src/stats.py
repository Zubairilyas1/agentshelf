"""Statistics for AgentRank Lab: Wilson CIs, Fisher exact, sign test, position bias, run-count suggestion."""
from __future__ import annotations

import math

from scipy.stats import binomtest, fisher_exact, norm
from statsmodels.stats.proportion import proportion_confint

from src.schemas import ChoiceRun, Rate

PRELIMINARY_BELOW = 30  # NFR-V1


def rate(num: int, den: int) -> Rate:
    """Proportion with 95% Wilson CI. den == 0 gives rate 0 and CI [0, 1]."""
    if den <= 0:
        return Rate(numerator=0, denominator=0, rate=0.0, ci_low=0.0, ci_high=1.0, preliminary=True)
    num = max(0, min(num, den))
    lo, hi = proportion_confint(num, den, alpha=0.05, method="wilson")
    return Rate(numerator=num, denominator=den, rate=num / den, ci_low=float(lo), ci_high=float(hi),
                preliminary=den < PRELIMINARY_BELOW)


def fisher_p(b_num: int, b_den: int, a_num: int, a_den: int) -> float:
    """Two-sided Fisher exact p for before vs after proportions."""
    if b_den <= 0 or a_den <= 0:
        return 1.0
    _, p = fisher_exact([[b_num, b_den - b_num], [a_num, a_den - a_num]], alternative="two-sided")
    return float(p)


def sign_test(before: dict[str, float], after: dict[str, float]) -> tuple[int, int, float]:
    """Per-task sign test over shared keys. Returns (improved, worse, two-sided p). Ties are dropped."""
    keys = set(before) & set(after)
    improved = sum(1 for k in keys if after[k] > before[k])
    worse = sum(1 for k in keys if after[k] < before[k])
    n = improved + worse
    p = 1.0 if n == 0 else float(binomtest(improved, n, 0.5).pvalue)
    return improved, worse, p


def position_bias_index(runs: list[ChoiceRun], n: int) -> float:
    """P(chosen option was in slot 1) - P(chosen option was in slot n), over valid runs."""
    valid = [r for r in runs if r.valid and r.chosen_slot is not None]
    if not valid or n < 2:
        return 0.0
    first = sum(1 for r in valid if r.chosen_slot == 1)
    last = sum(1 for r in valid if r.chosen_slot == n)
    return (first - last) / len(valid)


def suggested_runs(p1: float, p2: float, alpha: float = 0.05, power: float = 0.8) -> int:
    """Runs per arm to detect p1 -> p2 (two-sided, normal approximation)."""
    p1 = min(max(p1, 1e-3), 1 - 1e-3)
    p2 = min(max(p2, 1e-3), 1 - 1e-3)
    if abs(p1 - p2) < 1e-6:
        return 999
    z_a = norm.ppf(1 - alpha / 2)
    z_b = norm.ppf(power)
    pbar = (p1 + p2) / 2
    num = (z_a * math.sqrt(2 * pbar * (1 - pbar)) + z_b * math.sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return int(math.ceil(num / (p1 - p2) ** 2))
