"""Heterogeneity statistics: I², Cochran's Q, tau², H²."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from meta_agent.utils.models import EffectSize


def calc_q_statistic(effects: list[EffectSize]) -> tuple[float, int, float]:
    """Cochran's Q test for heterogeneity.

    H0: all studies share a common true effect (homogeneity).
    Returns: (Q_value, df, p_value)
    """
    k = len(effects)
    if k < 2:
        return 0.0, 0, 1.0

    # Fixed-effects weights
    weights = np.array([1.0 / max(e.se ** 2, 1e-12) for e in effects])
    theta_fe = np.average([e.estimate for e in effects], weights=weights)

    q = sum(weights[i] * (effects[i].estimate - theta_fe) ** 2 for i in range(k))
    df = k - 1
    p_val = 1 - stats.chi2.cdf(q, df) if df > 0 else 1.0

    return q, df, p_val


def calc_i_squared(effects: list[EffectSize]) -> float:
    """I² statistic — proportion of total variability due to heterogeneity.

    I² = max(0, (Q - df) / Q) * 100%
    """
    q, df, _ = calc_q_statistic(effects)
    if q <= 0 or df <= 0:
        return 0.0
    return max(0.0, (q - df) / q) * 100


def calc_i_squared_ci(
    effects: list[EffectSize],
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Approximate confidence interval for I² (Higgins & Thompson, 2002).

    Uses the non-central chi-squared method.
    """
    q, df, _ = calc_q_statistic(effects)
    if q <= 0 or df <= 0:
        return 0.0, 100.0

    # Non-centrality parameter CI
    ncp_lower = stats.ncx2.ppf(alpha / 2, df, q) if q > 0 else 0.0
    ncp_upper = stats.ncx2.ppf(1 - alpha / 2, df, q) if q > 0 else 0.0

    h2_lower = ncp_lower / df if df > 0 else 0.0
    h2_upper = ncp_upper / df if df > 0 else 0.0

    i2_lower = max(0.0, (h2_lower - 1) / max(h2_lower, 1e-12)) * 100
    i2_upper = max(0.0, (h2_upper - 1) / max(h2_upper, 1e-12)) * 100

    return i2_lower, i2_upper


def calc_tau_squared(effects: list[EffectSize]) -> float:
    """DerSimonian-Laird tau-squared between-study variance."""
    from meta_agent.analysis.meta import _dl_tau2
    return _dl_tau2(effects)


def calc_h_squared(effects: list[EffectSize]) -> float:
    """H² = Q / df, the ratio of total to within-study variance."""
    q, df, _ = calc_q_statistic(effects)
    if df <= 0:
        return 1.0
    return q / df


def heterogeneity_report(effects: list[EffectSize]) -> str:
    """Generate a textual heterogeneity summary.

    Interpretation guidelines (Higgins 2003):
    - I² ≈ 0%: might not be important
    - I² ≈ 25%: low heterogeneity
    - I² ≈ 50%: moderate heterogeneity
    - I² ≈ 75%: high heterogeneity
    """
    q, df, q_p = calc_q_statistic(effects)
    i2 = calc_i_squared(effects)
    tau2 = calc_tau_squared(effects)
    h2 = calc_h_squared(effects)

    if i2 < 25:
        level = "low"
    elif i2 < 50:
        level = "moderate"
    elif i2 < 75:
        level = "substantial"
    else:
        level = "high"

    return (
        f"Heterogeneity: I² = {i2:.1f}% ({level}), "
        f"Q({df}) = {q:.2f}, p = {q_p:.4f}, "
        f"τ² = {tau2:.4f}, H² = {h2:.2f}"
    )
