"""Subgroup analysis and meta-regression utilities."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from meta_agent.utils.models import EffectMetric, EffectSize


def subgroup_q_test(
    subgroup_results: list[dict],
) -> tuple[float, int, float]:
    """Q-test for subgroup differences (between-group heterogeneity).

    Q_between = Σ w_i * (θ_i - θ_pooled)² for each subgroup i.
    df = n_subgroups - 1.
    """
    n_groups = len(subgroup_results)
    if n_groups < 2:
        return 0.0, 0, 1.0

    # Overall pooled estimate (weighted average of subgroup estimates)
    group_ests = np.array([g["pooled_estimate"] for g in subgroup_results])
    group_ses = np.array([max(g.get("se", 0.01), 1e-10) for g in subgroup_results])
    weights = 1.0 / group_ses ** 2
    theta_pooled = np.average(group_ests, weights=weights)

    q_between = sum(
        weights[i] * (group_ests[i] - theta_pooled) ** 2
        for i in range(n_groups)
    )
    df = n_groups - 1
    p_value = 1 - stats.chi2.cdf(q_between, df) if df > 0 else 1.0

    return q_between, df, p_value


def simple_meta_regression(
    effects: list[EffectSize],
    covariate: list[float],
) -> dict:
    """Simple random-effects meta-regression with one continuous covariate.

    Uses method-of-moments (DerSimonian-Laird) approach:
    1. Estimate tau² via DL on the residuals.
    2. Weighted least squares with RE weights.

    Returns regression coefficients, SEs, p-values, and R².
    """
    k = len(effects)
    if k < 3 or len(covariate) != k:
        return {"error": "Insufficient data for meta-regression"}

    yi = np.array([e.estimate for e in effects])
    vi = np.array([max(e.se ** 2, 1e-12) for e in effects])
    xi = np.array(covariate)

    # Step 1: Fixed-effects regression (weighted by 1/vi)
    wi = 1.0 / vi
    x_weighted_mean = np.average(xi, weights=wi)
    y_weighted_mean = np.average(yi, weights=wi)
    x_centered = xi - x_weighted_mean

    beta = np.sum(wi * x_centered * yi) / np.sum(wi * x_centered ** 2)
    intercept = y_weighted_mean - beta * x_weighted_mean

    # Step 2: Estimate tau² from residuals
    residuals = yi - (intercept + beta * xi)
    q_total = np.sum(wi * (residuals) ** 2)
    df_total = k - 2
    c = np.sum(wi) - np.sum(wi ** 2) / np.sum(wi)

    if q_total <= df_total or c <= 0:
        tau2 = 0.0
    else:
        tau2 = (q_total - df_total) / max(c, 1e-12)

    # Step 3: Re-estimate with RE weights
    wi_re = 1.0 / (vi + tau2)
    x_wm = np.average(xi, weights=wi_re)
    y_wm = np.average(yi, weights=wi_re)
    x_c = xi - x_wm

    beta_re = np.sum(wi_re * x_c * yi) / np.sum(wi_re * x_c ** 2)
    intercept_re = y_wm - beta_re * x_wm

    # SEs
    se_beta = math.sqrt(1.0 / np.sum(wi_re * x_c ** 2))
    se_intercept = math.sqrt(1.0 / np.sum(wi_re) + x_wm ** 2 * se_beta ** 2)

    # P-values
    z_beta = beta_re / se_beta if se_beta > 0 else 0.0
    p_beta = 2 * (1 - stats.norm.cdf(abs(z_beta)))

    z_int = intercept_re / se_intercept if se_intercept > 0 else 0.0
    p_int = 2 * (1 - stats.norm.cdf(abs(z_int)))

    # R² analogue: proportion of tau² explained by covariate
    from meta_agent.analysis.heterogeneity import calc_tau_squared
    tau2_0 = calc_tau_squared(effects)
    r_squared = max(0.0, 1.0 - tau2 / max(tau2_0, 1e-12)) if tau2_0 > 0 else 0.0

    return {
        "intercept": intercept_re,
        "se_intercept": se_intercept,
        "p_intercept": p_int,
        "slope": beta_re,
        "se_slope": se_beta,
        "p_slope": p_beta,
        "tau_squared": tau2,
        "r_squared": r_squared,
        "k": k,
    }
