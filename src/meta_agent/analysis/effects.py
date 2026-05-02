"""Effect size calculation and conversion utilities.

Supported metrics: OR, RR, RD, HR, MD, SMD, CORR, PROP
All ratio-based metrics (OR, RR, HR) are log-transformed.
"""

from __future__ import annotations

import math
from typing import Optional

import numpy as np
from scipy import stats

from meta_agent.utils.logger import log
from meta_agent.utils.models import EffectMetric, EffectSize, OutcomeData


# ── Core calculators ───────────────────────────────────────────────

def calc_or(
    events_t: int, n_t: int, events_c: int, n_c: int,
    correction: float = 0.5,
) -> tuple[float, float, float, float]:
    """Log odds ratio and SE.

    Returns: (log_OR, SE_log_OR, OR, CI_lower, CI_upper).
    Correction = 0.5 added to all cells for zero-event handling (Haldane).
    """
    a = events_t + correction
    b = n_t - events_t + correction
    c = events_c + correction
    d = n_c - events_c + correction

    log_or = math.log(a * d / (b * c))
    se = math.sqrt(1 / a + 1 / b + 1 / c + 1 / d)

    ci_lower = math.exp(log_or - 1.96 * se)
    ci_upper = math.exp(log_or + 1.96 * se)
    or_val = math.exp(log_or)

    return log_or, se, or_val, ci_lower, ci_upper


def calc_rr(
    events_t: int, n_t: int, events_c: int, n_c: int,
    correction: float = 0.5,
) -> tuple[float, float, float, float, float]:
    """Log risk ratio and SE."""
    p_t = (events_t + correction) / (n_t + 2 * correction)
    p_c = (events_c + correction) / (n_c + 2 * correction)

    log_rr = math.log(p_t / p_c)
    se = math.sqrt(
        (n_t - events_t) / (n_t * (events_t + correction))
        + (n_c - events_c) / (n_c * (events_c + correction))
    )

    ci_lower = math.exp(log_rr - 1.96 * se)
    ci_upper = math.exp(log_rr + 1.96 * se)
    rr_val = math.exp(log_rr)

    return log_rr, se, rr_val, ci_lower, ci_upper


def calc_rd(
    events_t: int, n_t: int, events_c: int, n_c: int,
) -> tuple[float, float, float, float, float]:
    """Risk difference (untransformed)."""
    p_t = events_t / n_t
    p_c = events_c / n_c
    rd = p_t - p_c

    se = math.sqrt(
        p_t * (1 - p_t) / n_t + p_c * (1 - p_c) / n_c
    )

    ci_lower = rd - 1.96 * se
    ci_upper = rd + 1.96 * se

    return rd, se, rd, ci_lower, ci_upper


def calc_hr(log_hr: float, se_log_hr: float) -> tuple[float, float, float, float, float]:
    """Hazard ratio from log-scale input."""
    hr = math.exp(log_hr)
    ci_lower = math.exp(log_hr - 1.96 * se_log_hr)
    ci_upper = math.exp(log_hr + 1.96 * se_log_hr)
    return log_hr, se_log_hr, hr, ci_lower, ci_upper


def calc_smd(
    mean_t: float, sd_t: float, n_t: int,
    mean_c: float, sd_c: float, n_c: int,
    method: str = "hedges_g",
) -> tuple[float, float, float, float, float]:
    """Standardized mean difference (Cohen's d or Hedges' g).

    method='cohens_d' — simple pooled SD
    method='hedges_g' — small-sample bias correction (default)
    """
    # Pooled standard deviation
    n_pooled = n_t + n_c - 2
    sp = math.sqrt(
        ((n_t - 1) * sd_t ** 2 + (n_c - 1) * sd_c ** 2) / n_pooled
    )

    d = (mean_t - mean_c) / sp
    se_d = math.sqrt(1 / n_t + 1 / n_c + d ** 2 / (2 * n_pooled))

    if method == "hedges_g":
        # Apply Hedges' correction
        j = 1 - 3 / (4 * n_pooled - 1)
        g = d * j
        se_g = se_d * j
        ci_lower = g - 1.96 * se_g
        ci_upper = g + 1.96 * se_g
        return g, se_g, g, ci_lower, ci_upper

    ci_lower = d - 1.96 * se_d
    ci_upper = d + 1.96 * se_d
    return d, se_d, d, ci_lower, ci_upper


def calc_md(
    mean_t: float, sd_t: float, n_t: int,
    mean_c: float, sd_c: float, n_c: int,
) -> tuple[float, float, float, float, float]:
    """Mean difference (unstandardized)."""
    md = mean_t - mean_c
    se = math.sqrt(sd_t ** 2 / n_t + sd_c ** 2 / n_c)
    ci_lower = md - 1.96 * se
    ci_upper = md + 1.96 * se
    return md, se, md, ci_lower, ci_upper


def calc_corr_z(r: float, n: int) -> tuple[float, float, float, float, float]:
    """Fisher's z-transformed correlation."""
    z = 0.5 * math.log((1 + r) / (1 - r))
    se = 1 / math.sqrt(n - 3)
    ci_lower_z = z - 1.96 * se
    ci_upper_z = z + 1.96 * se
    # Back-transform CIs
    ci_lower_r = math.tanh(ci_lower_z)
    ci_upper_r = math.tanh(ci_upper_z)
    return z, se, r, ci_lower_r, ci_upper_r


def calc_proportion(
    events: int, n: int, method: str = "logit",
) -> tuple[float, float, float, float, float]:
    """Single proportion with logit transformation."""
    p = events / n if n > 0 else 0.0

    if method == "logit":
        if p <= 0:
            p_adj = 0.5 / (n + 1)
        elif p >= 1:
            p_adj = (n + 0.5) / (n + 1)
        else:
            p_adj = p
        logit = math.log(p_adj / (1 - p_adj))
        se = math.sqrt(1 / (n * p_adj * (1 - p_adj)))
        ci_lower = 1 / (1 + math.exp(-(logit - 1.96 * se)))
        ci_upper = 1 / (1 + math.exp(-(logit + 1.96 * se)))
        return logit, se, p, ci_lower, ci_upper

    # Raw proportion
    se = math.sqrt(p * (1 - p) / n)
    ci_lower = max(0, p - 1.96 * se)
    ci_upper = min(1, p + 1.96 * se)
    return p, se, p, ci_lower, ci_upper


# ── Dispatch ───────────────────────────────────────────────────────

def compute_effect(
    metric: EffectMetric,
    groups: list[OutcomeData],
    study_id: str = "",
) -> Optional[EffectSize]:
    """Compute effect size from outcome data groups.

    Expects exactly 2 groups for comparative metrics (OR, RR, RD, HR, MD, SMD),
    or 1 group for single-arm metrics (PROP, CORR).
    """
    try:
        if metric in (EffectMetric.OR, EffectMetric.RR, EffectMetric.RD):
            if len(groups) < 2:
                log.warning("%s: need 2 groups for %s, got %d", study_id, metric.value, len(groups))
                return None
            g1, g2 = groups[0], groups[1]
            if g1.events is None or g2.events is None:
                return None

            if metric == EffectMetric.OR:
                est, se, val, cil, ciu = calc_or(g1.events, g1.n, g2.events, g2.n)
            elif metric == EffectMetric.RR:
                est, se, val, cil, ciu = calc_rr(g1.events, g1.n, g2.events, g2.n)
            else:
                est, se, val, cil, ciu = calc_rd(g1.events, g1.n, g2.events, g2.n)

        elif metric == EffectMetric.HR:
            if len(groups) < 2:
                return None
            # HR requires log-scale input via special fields; provide sensible default
            if groups[0].ci_lower is None or groups[0].ci_upper is None:
                return None
            log_hr = math.log(
                (groups[0].events or 1) / groups[0].n * groups[1].n / (groups[1].events or 1)
            )
            se_log_hr = 0.5  # placeholder
            est, se, val, cil, ciu = calc_hr(log_hr, se_log_hr)

        elif metric in (EffectMetric.MD, EffectMetric.SMD):
            if len(groups) < 2:
                return None
            g1, g2 = groups[0], groups[1]
            if g1.mean is None or g2.mean is None:
                return None
            sd1 = g1.sd or 1.0
            sd2 = g2.sd or 1.0

            if metric == EffectMetric.MD:
                est, se, val, cil, ciu = calc_md(g1.mean, sd1, g1.n, g2.mean, sd2, g2.n)
            else:
                est, se, val, cil, ciu = calc_smd(g1.mean, sd1, g1.n, g2.mean, sd2, g2.n)

        elif metric == EffectMetric.PROP:
            if not groups:
                return None
            g = groups[0]
            if g.events is not None:
                est, se, val, cil, ciu = calc_proportion(g.events, g.n)
            else:
                return None

        elif metric == EffectMetric.CORR:
            return None  # Requires explicit correlation input

        else:
            log.warning("Unknown metric: %s", metric)
            return None

        return EffectSize(
            study_id=study_id,
            metric=metric,
            estimate=est,
            se=se,
            ci_lower=cil,
            ci_upper=ciu,
        )

    except (ValueError, ZeroDivisionError) as exc:
        log.warning("Effect size computation failed for %s: %s", study_id, exc)
        return None


def batch_compute_effects(
    studies: list,
    metric: EffectMetric,
) -> list[EffectSize]:
    """Compute effect sizes for all extracted studies."""
    effects: list[EffectSize] = []
    for study in studies:
        eff = compute_effect(metric, study.groups, study.study_id)
        if eff is not None:
            effects.append(eff)
    log.info("Computed %d effect sizes (%s)", len(effects), metric.value)
    return effects


# ── Conversions ────────────────────────────────────────────────────

def log_to_natural(estimate: float, se: float) -> tuple[float, float, float, float]:
    """Convert log-scale estimate back to natural scale with CI."""
    val = math.exp(estimate)
    ci_lower = math.exp(estimate - 1.96 * se)
    ci_upper = math.exp(estimate + 1.96 * se)
    return val, ci_lower, ci_upper, se


def se_from_ci(ci_lower: float, ci_upper: float, is_log: bool = True) -> float:
    """Back-calculate SE from confidence interval.

    For log-scale estimates (OR, RR, HR), ci_lower/ci_upper should be natural scale.
    """
    if is_log:
        ci_lower = math.log(ci_lower)
        ci_upper = math.log(ci_upper)
    return (ci_upper - ci_lower) / (2 * 1.96)
