"""Core meta-analysis — fixed-effects and random-effects models."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

import numpy as np
from scipy import stats
from scipy.optimize import minimize_scalar

from meta_agent.analysis.effects import batch_compute_effects
from meta_agent.analysis.heterogeneity import (
    calc_i_squared,
    calc_i_squared_ci,
    calc_q_statistic,
    calc_tau_squared,
)
from meta_agent.analysis.bias import (
    egger_test,
    begg_test,
    trim_and_fill,
)
from meta_agent.analysis.sensitivity import (
    leave_one_out,
    cumulative_meta,
)
from meta_agent.config import AnalysisConfig, PlotConfig
from meta_agent.utils.logger import log
from meta_agent.utils.models import (
    EffectSize,
    ExtractionResult,
    MetaModel,
    MetaResult,
    REMethod,
    SubgroupResult,
)


# ── Fixed-effects (inverse variance) ───────────────────────────────

def fixed_effects(effects: list[EffectSize]) -> tuple[float, float, float, float, float, float]:
    """Fixed-effects inverse-variance meta-analysis.

    Returns: (pooled_estimate, SE, z, p_value, CI_lower, CI_upper)
    """
    if not effects:
        raise ValueError("No effect sizes to pool")

    weights = np.array([1.0 / max(e.se ** 2, 1e-12) for e in effects])
    w_sum = weights.sum()
    pooled = np.average([e.estimate for e in effects], weights=weights)
    se_pooled = math.sqrt(1.0 / w_sum)
    z = pooled / se_pooled if se_pooled > 0 else 0.0
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))

    ci_lower = pooled - 1.96 * se_pooled
    ci_upper = pooled + 1.96 * se_pooled

    # Store weights in effect objects
    for i, e in enumerate(effects):
        e.weight_fixed = weights[i] / w_sum * 100
        e.weight_random = e.weight_fixed

    return pooled, se_pooled, z, p_value, ci_lower, ci_upper


# ── Random-effects methods ─────────────────────────────────────────

def _dl_tau2(effects: list[EffectSize]) -> float:
    """DerSimonian-Laird estimator of tau-squared."""
    if len(effects) < 2:
        return 0.0

    k = len(effects)
    weights_fe = np.array([1.0 / max(e.se ** 2, 1e-12) for e in effects])
    theta_fe = np.average([e.estimate for e in effects], weights=weights_fe)
    q = sum(weights_fe[i] * (effects[i].estimate - theta_fe) ** 2 for i in range(k))
    c = weights_fe.sum() - sum(w ** 2 for w in weights_fe) / weights_fe.sum()

    if c <= 0 or q <= (k - 1):
        return 0.0

    return (q - (k - 1)) / max(c, 1e-12)


def _reml_tau2(effects: list[EffectSize]) -> float:
    """Restricted maximum likelihood estimator of tau-squared.

    Minimizes the negative restricted log-likelihood using Brent's method.
    """
    if len(effects) < 2:
        return 0.0

    k = len(effects)
    yi = np.array([e.estimate for e in effects])
    vi = np.array([max(e.se ** 2, 1e-12) for e in effects])

    def neg_reml(tau2: float) -> float:
        if tau2 < 0:
            tau2 = 0.0
        wi = 1.0 / (vi + tau2)
        mu_hat = np.sum(wi * yi) / np.sum(wi)
        res = yi - mu_hat
        ll = 0.5 * (
            np.sum(np.log(wi))
            - np.log(np.sum(wi))
            - np.sum(wi * res ** 2)
        )
        return -ll

    result = minimize_scalar(
        neg_reml,
        bounds=(0, 10),
        method="bounded",
        options={"xatol": 1e-8},
    )
    return max(0.0, result.x)


def _pm_tau2(effects: list[EffectSize]) -> float:
    """Paule-Mandel estimator of tau-squared (iterative).

    Finds tau² such that the Q statistic equals k-1.
    """
    if len(effects) < 2:
        return 0.0

    k = len(effects)
    yi = np.array([e.estimate for e in effects])
    vi = np.array([max(e.se ** 2, 1e-12) for e in effects])

    tau2 = _dl_tau2(effects)  # Start with DL
    for _ in range(50):
        wi = 1.0 / (vi + tau2)
        theta = np.average(yi, weights=wi)
        q = np.sum(wi * (yi - theta) ** 2)

        if abs(q - (k - 1)) < 1e-6:
            break

        tau2_new = tau2 * q / (k - 1) if q > 0 else 0.0
        if abs(tau2_new - tau2) < 1e-8:
            tau2 = max(0.0, tau2_new)
            break
        tau2 = max(0.0, tau2_new)

    return tau2


TAU2_METHODS: dict[REMethod, Callable] = {
    REMethod.DL: _dl_tau2,
    REMethod.REML: _reml_tau2,
    REMethod.PM: _pm_tau2,
    REMethod.EB: _reml_tau2,  # EB approximated by REML
}


def random_effects(
    effects: list[EffectSize],
    method: REMethod = REMethod.DL,
) -> tuple[float, float, float, float, float, float, float]:
    """Random-effects meta-analysis.

    Returns: (pooled_estimate, SE, z, p_value, CI_lower, CI_upper, tau_squared)
    """
    if not effects:
        raise ValueError("No effect sizes to pool")

    # Estimate tau²
    tau2_func = TAU2_METHODS.get(method, _dl_tau2)
    tau2 = tau2_func(effects)

    # Random-effects weights
    weights = np.array([1.0 / (max(e.se ** 2, 1e-12) + tau2) for e in effects])
    w_sum = weights.sum()
    pooled = np.average([e.estimate for e in effects], weights=weights)
    se_pooled = math.sqrt(1.0 / w_sum)
    z = pooled / se_pooled if se_pooled > 0 else 0.0
    p_value = 2 * (1 - stats.norm.cdf(abs(z)))

    ci_lower = pooled - 1.96 * se_pooled
    ci_upper = pooled + 1.96 * se_pooled

    # Store weights
    for i, e in enumerate(effects):
        e.weight_random = weights[i] / w_sum * 100

    return pooled, se_pooled, z, p_value, ci_lower, ci_upper, tau2


# ── Prediction Interval ────────────────────────────────────────────

def prediction_interval(
    pooled_estimate: float,
    tau_squared: float,
    se_pooled: float,
    k: int,
    alpha: float = 0.05,
) -> tuple[float, float]:
    """Higgins-Thompson-Spiegelhalter prediction interval.

    PI = pooled ± t_{k-2, alpha/2} * sqrt(tau² + SE_pooled²)
    """
    if k <= 2:
        return (float("-inf"), float("inf"))

    df = k - 2
    t_crit = stats.t.ppf(1 - alpha / 2, df)
    se_pred = math.sqrt(tau_squared + se_pooled ** 2)
    lower = pooled_estimate - t_crit * se_pred
    upper = pooled_estimate + t_crit * se_pred

    return lower, upper


# ── Main Analysis Runner ───────────────────────────────────────────

def run_meta_analysis(
    extraction: ExtractionResult,
    analysis_config: AnalysisConfig,
    plot_config: PlotConfig,
    output_dir: str = "output",
) -> MetaResult:
    """Run complete meta-analysis on extracted data.

    Pipeline:
    1. Compute effect sizes for all studies
    2. Pool using fixed-effects or random-effects model
    3. Compute heterogeneity statistics (I², Q, tau²)
    4. Run publication bias tests (Egger, Begg, trim-and-fill)
    5. Run sensitivity analyses (leave-one-out, cumulative)
    """
    metric = analysis_config.metric
    model = analysis_config.model
    method = analysis_config.method
    alpha = analysis_config.alpha

    # Step 1: Compute effect sizes
    effects = batch_compute_effects(extraction.studies, metric)
    k = len(effects)

    if k == 0:
        log.error("No valid effect sizes computed. Cannot run meta-analysis.")
        raise ValueError("Zero valid effect sizes found.")

    if k == 1:
        log.warning("Only 1 study — pooling skipped. Reporting single-study result.")
        e = effects[0]
        return MetaResult(
            metric=metric,
            model=model,
            method=method,
            k=1,
            pooled_estimate=e.estimate,
            pooled_se=e.se,
            pooled_ci_lower=e.ci_lower,
            pooled_ci_upper=e.ci_upper,
            z_value=e.estimate / e.se if e.se else 0.0,
            p_value=2 * (1 - stats.norm.cdf(abs(e.estimate / e.se) if e.se else 0)),
            effect_sizes=effects,
        )

    # Step 2: Pooling
    if model == MetaModel.FIXED:
        pooled, se_pooled, z, p_val, ci_low, ci_up = fixed_effects(effects)
        tau2 = 0.0
    else:
        pooled, se_pooled, z, p_val, ci_low, ci_up, tau2 = random_effects(effects, method)

    # Step 3: Heterogeneity
    q_stat, q_df, q_pval = calc_q_statistic(effects)
    i2 = calc_i_squared(effects)
    i2_ci = calc_i_squared_ci(effects, alpha=alpha)
    tau = math.sqrt(max(0, tau2))
    h2 = q_stat / q_df if q_df > 0 else 1.0

    # Prediction interval
    pi_low, pi_up = (0.0, 0.0)
    if analysis_config.prediction_interval and model == MetaModel.RANDOM:
        pi_low, pi_up = prediction_interval(pooled, tau2, se_pooled, k, alpha)

    # Step 4: Publication bias
    egger_int, egger_p = egger_test(effects) if analysis_config.run_egger else (0.0, 1.0)
    begg_p = begg_test(effects) if analysis_config.run_begg else 1.0
    k0, tf_adj = (0, None)
    if analysis_config.run_trim_fill:
        k0, tf_adj = trim_and_fill(effects)

    # Step 5: Sensitivity
    loo = leave_one_out(effects, model, method) if analysis_config.run_leave_one_out else []
    cum = cumulative_meta(effects, model, method) if analysis_config.run_cumulative else []

    # Step 6: Generate plots
    _generate_plots(effects, pooled, se_pooled, ci_low, ci_up, i2, tau2, k,
                    analysis_config, plot_config, output_dir)

    return MetaResult(
        metric=metric,
        model=model,
        method=method,
        k=k,
        pooled_estimate=pooled,
        pooled_se=se_pooled,
        pooled_ci_lower=ci_low,
        pooled_ci_upper=ci_up,
        z_value=z,
        p_value=p_val,
        q_statistic=q_stat,
        q_df=q_df,
        q_pvalue=q_pval,
        i_squared=i2,
        i_squared_ci=i2_ci,
        tau_squared=tau2,
        tau=tau,
        h_squared=h2,
        prediction_interval=(pi_low, pi_up),
        effect_sizes=effects,
        egger_intercept=egger_int,
        egger_pvalue=egger_p,
        begg_pvalue=begg_p,
        trim_fill_k0=k0,
        trim_fill_adjusted=tf_adj,
        leave_one_out=loo,
        cumulative_estimates=cum,
    )


def _generate_plots(
    effects: list[EffectSize],
    pooled: float,
    se_pooled: float,
    ci_low: float,
    ci_up: float,
    i2: float,
    tau2: float,
    k: int,
    analysis_config: AnalysisConfig,
    plot_config: PlotConfig,
    output_dir: str,
) -> None:
    """Generate all requested plots."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    try:
        from meta_agent.visualization.forest import plot_forest
        plot_forest(
            effects, pooled, se_pooled, ci_low, ci_up, i2, tau2, k,
            analysis_config, plot_config, str(out_path / f"forest.{plot_config.format}"),
        )
    except Exception as exc:
        log.warning("Forest plot generation failed: %s", exc)

    try:
        from meta_agent.visualization.funnel import plot_funnel
        plot_funnel(
            effects, analysis_config, plot_config,
            str(out_path / f"funnel.{plot_config.format}"),
        )
    except Exception as exc:
        log.warning("Funnel plot generation failed: %s", exc)

    try:
        from meta_agent.visualization.baujat import plot_baujat
        plot_baujat(
            effects, analysis_config, plot_config,
            str(out_path / f"baujat.{plot_config.format}"),
        )
    except Exception as exc:
        log.warning("Baujat plot generation failed: %s", exc)


# ── Subgroup Analysis ──────────────────────────────────────────────

def run_subgroup_analysis(
    extraction: ExtractionResult,
    analysis_config: AnalysisConfig,
) -> SubgroupResult:
    """Run subgroup meta-analysis."""
    variable = analysis_config.subgroup_variable
    if not variable:
        raise ValueError("subgroup_variable not set in config")

    # Group studies by covariate
    groups: dict[str, list] = {}
    for study in extraction.studies:
        val = study.covariates.get(variable, "unknown")
        groups.setdefault(str(val), []).append(study)

    levels = sorted(groups.keys())
    per_level: list[MetaResult] = []

    for level in levels:
        study_subset = groups[level]
        # Compute effects for this subgroup
        effects = batch_compute_effects(study_subset, analysis_config.metric)
        if len(effects) >= 2:
            pooled, se_p, z, p, ci_l, ci_u, t2 = random_effects(effects, analysis_config.method)
            i2 = calc_i_squared(effects)
            mr = MetaResult(
                metric=analysis_config.metric,
                model=MetaModel.RANDOM,
                method=analysis_config.method,
                k=len(effects),
                pooled_estimate=pooled,
                pooled_se=se_p,
                pooled_ci_lower=ci_l,
                pooled_ci_upper=ci_u,
                z_value=z,
                p_value=p,
                i_squared=i2,
                tau_squared=t2,
                tau=math.sqrt(max(0, t2)),
                effect_sizes=effects,
            )
            per_level.append(mr)

    # Between-subgroup Q-test
    q_between = 0.0
    q_between_df = len(levels) - 1
    if len(per_level) >= 2:
        all_effects = batch_compute_effects(extraction.studies, analysis_config.metric)
        overall_pooled, *_ = random_effects(all_effects, analysis_config.method)
        for mr in per_level:
            if mr.pooled_se > 0:
                q_between += (
                    ((mr.pooled_estimate - overall_pooled) ** 2) / (mr.pooled_se ** 2)
                )

    q_between_p = 1 - stats.chi2.cdf(q_between, q_between_df) if q_between_df > 0 else 1.0

    return SubgroupResult(
        subgroup_name=variable,
        levels=levels,
        per_level=per_level,
        q_between=q_between,
        q_between_df=q_between_df,
        q_between_pvalue=q_between_p,
    )
