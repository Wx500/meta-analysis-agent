"""Sensitivity analysis: leave-one-out and cumulative meta-analysis."""

from __future__ import annotations

from typing import Any

import numpy as np

from meta_agent.analysis.meta import fixed_effects, random_effects
from meta_agent.analysis.heterogeneity import calc_i_squared
from meta_agent.utils.models import EffectSize, MetaModel, REMethod


def leave_one_out(
    effects: list[EffectSize],
    model: MetaModel = MetaModel.RANDOM,
    method: REMethod = REMethod.DL,
) -> list[dict[str, Any]]:
    """Leave-one-out meta-analysis.

    Removes one study at a time and re-estimates the pooled effect.
    Useful for identifying influential studies.
    """
    k = len(effects)
    if k <= 2:
        return []

    results: list[dict[str, Any]] = []

    for i in range(k):
        subset = [e for j, e in enumerate(effects) if j != i]

        try:
            if model == MetaModel.FIXED:
                pooled, se, z, p, ci_l, ci_u = fixed_effects(subset)
                tau2 = 0.0
            else:
                pooled, se, z, p, ci_l, ci_u, tau2 = random_effects(subset, method)

            i2 = calc_i_squared(subset)

            results.append({
                "omitted_study": effects[i].study_id,
                "pooled_estimate": pooled,
                "se": se,
                "ci_lower": ci_l,
                "ci_upper": ci_u,
                "p_value": p,
                "i_squared": i2,
                "tau_squared": tau2,
            })
        except Exception:
            results.append({
                "omitted_study": effects[i].study_id,
                "error": "Failed to compute",
            })

    return results


def cumulative_meta(
    effects: list[EffectSize],
    model: MetaModel = MetaModel.RANDOM,
    method: REMethod = REMethod.DL,
    sort_by: str = "year",  # 'year' or 'weight'
) -> list[dict[str, Any]]:
    """Cumulative meta-analysis — add studies one at a time.

    Typically sorted by publication year to show evidence accumulation.
    """
    k = len(effects)
    if k < 2:
        return []

    results: list[dict[str, Any]] = []

    for i in range(1, k + 1):
        subset = effects[:i]

        try:
            if model == MetaModel.FIXED:
                pooled, se, z, p, ci_l, ci_u = fixed_effects(subset)
            else:
                pooled, se, z, p, ci_l, ci_u, tau2 = random_effects(subset, method)

            i2 = calc_i_squared(subset)

            results.append({
                "n_studies": i,
                "pooled_estimate": pooled,
                "se": se,
                "ci_lower": ci_l,
                "ci_upper": ci_u,
                "p_value": p,
                "i_squared": i2,
            })
        except Exception:
            results.append({"n_studies": i, "error": "Failed to compute"})

    return results
