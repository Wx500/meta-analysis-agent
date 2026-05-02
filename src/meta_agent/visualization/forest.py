"""Publication-quality forest plot for meta-analysis."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

from meta_agent.config import AnalysisConfig, PlotConfig
from meta_agent.utils.models import EffectMetric, EffectSize


def _metric_is_log(metric: EffectMetric) -> bool:
    return metric in (EffectMetric.OR, EffectMetric.RR, EffectMetric.HR)


def plot_forest(
    effects: list[EffectSize],
    pooled_estimate: float,
    pooled_se: float,
    pooled_ci_lower: float,
    pooled_ci_upper: float,
    i_squared: float,
    tau_squared: float,
    k: int,
    analysis_config: AnalysisConfig,
    plot_config: PlotConfig,
    output_path: str,
) -> None:
    """Generate a publication-quality forest plot."""
    metric = analysis_config.metric
    is_log = _metric_is_log(metric)

    # Sort effects
    if plot_config.sort_by_weight:
        effects_sorted = sorted(
            effects, key=lambda e: e.weight_random, reverse=True
        )
    else:
        effects_sorted = list(effects)

    n = len(effects_sorted)
    ref_line = plot_config.reference_line if not is_log else math.log(1.0)  # log(OR/RR/HR) = 0

    # Natural-scale values for annotations
    if is_log:
        pooled_nat = math.exp(pooled_estimate)
        pooled_ci_l_nat = math.exp(pooled_ci_lower)
        pooled_ci_u_nat = math.exp(pooled_ci_upper)
    else:
        pooled_nat = pooled_estimate
        pooled_ci_l_nat = pooled_ci_lower
        pooled_ci_u_nat = pooled_ci_upper

    # Figure setup
    fig_width = plot_config.width_inches
    fig_height = max(4.0, 1.2 + n * 0.4)
    fig, ax = plt.subplots(figsize=(fig_width, fig_height), dpi=plot_config.dpi)

    y_positions = list(range(n, 0, -1))

    # Plot study-level effects
    for i, (eff, y) in enumerate(zip(effects_sorted, y_positions)):
        ci_l = eff.ci_lower if not is_log else math.log(eff.ci_lower)
        ci_u = eff.ci_upper if not is_log else math.log(eff.ci_upper)
        est = eff.estimate
        weight = eff.weight_random

        # CI line
        ax.plot([ci_l, ci_u], [y, y], color="gray", linewidth=1.2, zorder=2)

        # Point estimate — size proportional to weight
        marker_size = max(18, min(120, weight * 2.5))
        ax.scatter(
            est, y,
            s=marker_size,
            c="navy" if weight > 0 else "gray",
            edgecolors="white",
            linewidths=0.5,
            zorder=3,
        )

        # Annotations
        if is_log:
            label = (
                f"{eff.study_id[:30]}  [{math.exp(eff.estimate):.2f}]"
            )
        else:
            label = f"{eff.study_id[:30]}  [{eff.estimate:.2f}]"

        ax.text(
            -0.5, y, label, ha="right", va="center",
            fontsize=plot_config.annotation_fontsize,
            fontfamily="monospace",
        )

        if plot_config.show_weights:
            ax.text(
                ci_u + 0.3, y, f"{weight:.1f}%",
                ha="left", va="center",
                fontsize=plot_config.annotation_fontsize - 1,
                color="dimgray",
            )

    # Pooled estimate — diamond
    diamond_y = 0.0
    diamond_x = [pooled_ci_lower, pooled_estimate, pooled_ci_upper, pooled_estimate, pooled_ci_lower]
    diamond_dy = [diamond_y, diamond_y + 0.5, diamond_y, diamond_y - 0.5, diamond_y]
    ax.fill(diamond_x, diamond_dy, color="firebrick", alpha=0.9, zorder=5)

    # Reference line
    ax.axvline(x=ref_line, color="black", linestyle="--", linewidth=0.8, alpha=0.5)

    # Annotations
    ax.text(
        diamond_x[2] + 0.2, diamond_y,
        f"{pooled_nat:.3f} [{pooled_ci_l_nat:.3f}, {pooled_ci_u_nat:.3f}]" if is_log
        else f"{pooled_nat:.2f} [{pooled_ci_l_nat:.2f}, {pooled_ci_u_nat:.2f}]",
        fontsize=plot_config.annotation_fontsize + 1,
        fontweight="bold",
        color="firebrick",
        va="center",
    )

    # Axis labels
    metric_label = _metric_label(metric, is_log)
    ax.set_xlabel(metric_label, fontsize=10)
    ax.set_ylabel("")

    # Axes
    ax.set_yticks(y_positions + [diamond_y])
    ax.set_yticklabels(
        [] + ["Overall"],
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    # Title
    model_name = analysis_config.model.value.capitalize()
    method_name = analysis_config.method.value
    ax.set_title(
        f"Forest Plot — {metric.value} ({model_name}-effects, {method_name})\n"
        f"k = {k}, I² = {i_squared:.1f}%, τ² = {tau_squared:.4f}",
        fontsize=11,
        fontweight="bold",
        loc="left",
    )

    plt.tight_layout()
    fig.savefig(output_path, dpi=plot_config.dpi, bbox_inches="tight")
    plt.close(fig)


def _metric_label(metric: EffectMetric, is_log: bool) -> str:
    """Generate axis label for the metric."""
    labels = {
        EffectMetric.OR: "Log Odds Ratio" if is_log else "Odds Ratio",
        EffectMetric.RR: "Log Risk Ratio" if is_log else "Risk Ratio",
        EffectMetric.RD: "Risk Difference",
        EffectMetric.HR: "Log Hazard Ratio" if is_log else "Hazard Ratio",
        EffectMetric.MD: "Mean Difference",
        EffectMetric.SMD: "Standardized Mean Difference (Hedges' g)",
        EffectMetric.CORR: "Fisher's z (Correlation)",
        EffectMetric.PROP: "Logit Proportion",
    }
    return labels.get(metric, "Effect Size")
