"""Publication bias tests: Egger regression, Begg rank, trim-and-fill."""

from __future__ import annotations

import math
from typing import Optional

import numpy as np
from scipy import stats

from meta_agent.utils.models import EffectSize


def egger_test(effects: list[EffectSize]) -> tuple[float, float]:
    """Egger's linear regression test for funnel plot asymmetry.

    Regression: estimate/SE = intercept + slope * (1/SE)
    Significant intercept → potential small-study effects / publication bias.
    """
    k = len(effects)
    if k < 3:
        return 0.0, 1.0

    # Standardized normal deviate
    yi = np.array([e.estimate for e in effects])
    sei = np.array([max(e.se, 1e-10) for e in effects])
    precision = 1.0 / sei

    # Weighted linear regression
    es_norm = yi * precision  # SND = estimate / SE = yi * prec

    # y = a + b * x, where y = SND, x = precision
    weights = precision  # weight by inverse variance
    x_mean = np.average(precision, weights=weights)
    y_mean = np.average(es_norm, weights=weights)

    numerator = np.sum(weights * (precision - x_mean) * (es_norm - y_mean))
    denominator = np.sum(weights * (precision - x_mean) ** 2)

    if denominator <= 0:
        return 0.0, 1.0

    slope = numerator / denominator
    intercept = y_mean - slope * x_mean
    se_intercept = math.sqrt(1.0 / np.sum(weights))

    t_val = intercept / se_intercept if se_intercept > 0 else 0.0
    p_val = 2 * (1 - stats.t.cdf(abs(t_val), k - 2))

    return intercept, p_val


def begg_test(effects: list[EffectSize]) -> float:
    """Begg and Mazumdar rank correlation test for funnel plot asymmetry.

    Kendall's tau correlation between standardized effect and variance.
    """
    k = len(effects)
    if k < 3:
        return 1.0

    yi = np.array([e.estimate for e in effects])
    vi = np.array([max(e.se ** 2, 1e-12) for e in effects])

    # Fixed-effects pooled estimate
    weights = 1.0 / vi
    theta_fe = np.average(yi, weights=weights)

    # Standardized effect sizes
    z_scores = (yi - theta_fe) / np.sqrt(vi)

    # Kendall rank correlation between z and v
    tau, p_val = stats.kendalltau(z_scores, vi)

    return p_val if p_val is not None and not math.isnan(p_val) else 1.0


def trim_and_fill(
    effects: list[EffectSize],
    side: str = "left",
) -> tuple[int, Optional[float]]:
    """Duval & Tweedie trim-and-fill for publication bias adjustment.

    Estimates number of missing studies (k0) and adjusted pooled effect.
    side='left' means we expect missing small/negative-effect studies.
    """
    k = len(effects)
    if k < 3:
        return 0, None

    yi = np.array([e.estimate for e in effects])
    sei = np.array([max(e.se, 1e-10) for e in effects])

    # Sort by effect size
    sort_idx = np.argsort(yi)
    yi_sorted = yi[sort_idx]
    sei_sorted = sei[sort_idx]

    # Step 1: Initial fixed-effects estimate
    weights = 1.0 / sei_sorted ** 2
    theta0 = np.average(yi_sorted, weights=weights)

    # Step 2: Center effects
    centered = yi_sorted - theta0

    # Step 3: Empirical L-estimator for number of trimmed studies
    signs = np.sign(centered)
    if side == "left":
        ranks = np.arange(1, k + 1)
        # R0 estimator
        gamma_star = -1
        for j in range(k - 1, -1, -1):
            if signs[j] < 0:
                gamma_star = j
                break

        if gamma_star < 0:
            return 0, float(theta0)  # No asymmetry detected

        # k0 = trunc(4 * Tn - k)
        n_above = k - gamma_star - 1
        k0 = max(0, 4 * n_above - k)
        k0 = min(k0, k - 2)  # Can't trim more than k-2
    else:
        k0 = 0  # Symmetric: skip

    if k0 <= 0:
        return 0, float(theta0)

    # Step 4: Trim k0 most extreme studies, re-estimate
    if side == "left":
        trimmed_idx = np.arange(k0, k)
        yi_trimmed = yi_sorted[trimmed_idx]
        sei_trimmed = sei_sorted[trimmed_idx]
        w_trim = 1.0 / sei_trimmed ** 2
        theta_trimmed = np.average(yi_trimmed, weights=w_trim)

        # Step 5: Fill — create mirrored studies and re-pool
        filled = np.concatenate([
            yi_trimmed,
            2 * theta_trimmed - yi_sorted[:k0],  # Mirror
        ])
        se_filled = np.concatenate([sei_trimmed, sei_sorted[:k0]])
        w_fill = 1.0 / se_filled ** 2
        theta_adjusted = np.average(filled, weights=w_fill)

    return k0, float(theta_adjusted)
