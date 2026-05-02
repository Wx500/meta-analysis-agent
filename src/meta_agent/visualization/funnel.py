"""Publication-quality funnel plot with Egger regression overlay."""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

from meta_agent.config import AnalysisConfig, PlotConfig
from meta_agent.utils.models import EffectMetric, EffectSize


def plot_funnel(
    effects: list[EffectSize],
    analysis_config: AnalysisConfig,
    plot_config: PlotConfig,
    output_path: str,
) -> None:
    """Generate a contour-enhanced funnel plot.

    - X-axis: effect size (log-scale for OR/RR/HR)
    - Y-axis: standard error or precision (inverted)
    - Pseudo 95% confidence region (triangular)
    - Egger regression line overlay
    """
    metric = analysis_config.metric
    is_log = metric in (EffectMetric.OR, EffectMetric.RR, EffectMetric.HR)

    k = len(effects)
    if k < 2:
        return

    yi = np.array([e.estimate for e in effects])
    sei = np.array([max(e.se, 1e-10) for e in effects])

    fig, ax = plt.subplots(
        figsize=(plot_config.width_inches, plot_config.width_inches * 0.8),
        dpi=plot_config.dpi,
    )

    # Funnel region: y = 1/SE, bounds pooled ± 1.96*SE
    # In funnel: SE on y-axis (larger SE = more noise, at bottom)
    se_range = np.linspace(0, max(sei) * 1.2, 100)
    pooled = np.average(yi, weights=1.0 / sei ** 2)

    # Pseudo-95% CI funnel
    funnel_left = pooled - 1.96 * se_range
    funnel_right = pooled + 1.96 * se_range
    ax.fill_betweenx(
        se_range, funnel_left, funnel_right,
        alpha=0.08, color="gray", label="95% pseudo-CI",
    )

    # Contour levels: p = 0.01, 0.05, 0.10 regions
    for p_level, shade in [(0.01, 0.18), (0.05, 0.12), (0.10, 0.06)]:
        z_crit = stats.norm.ppf(1 - p_level / 2)
        ax.fill_betweenx(
            se_range,
            pooled - z_crit * se_range,
            pooled + z_crit * se_range,
            alpha=shade, color="steelblue", linewidth=0,
        )

    # Individual studies
    ax.scatter(yi, sei, s=40, c="navy", edgecolors="white",
               linewidths=0.8, zorder=5, alpha=0.85)

    # Study labels
    for e in effects:
        ax.annotate(
            e.study_id[:15],
            (e.estimate, e.se),
            textcoords="offset points",
            xytext=(5, 5),
            fontsize=plot_config.annotation_fontsize - 1,
            alpha=0.6,
        )

    # Egger regression line
    if analysis_config.run_egger and k >= 3:
        from meta_agent.analysis.bias import egger_test
        precision = 1.0 / sei
        es_norm = yi * precision
        # Weighted regression
        w = precision
        x_mean = np.average(precision, weights=w)
        y_mean = np.average(es_norm, weights=w)
        slope = np.sum(w * (precision - x_mean) * (es_norm - y_mean)) / max(
            np.sum(w * (precision - x_mean) ** 2), 1e-12
        )
        intercept = y_mean - slope * x_mean

        pred_range = np.linspace(min(yi) - 0.5, max(yi) + 0.5, 50)
        prec_at_pred = (pred_range * slope + intercept) / pred_range
        valid = (prec_at_pred > 0) & (prec_at_pred < max(sei) * 2)
        ax.plot(
            pred_range[valid],
            1.0 / np.maximum(prec_at_pred[valid], 1e-10),
            "r--", linewidth=1.0, alpha=0.6, label="Egger regression",
        )

    # Axes
    ax.invert_yaxis()  # Large SE (small studies) at bottom
    ax.set_xlabel(_funnel_xlabel(metric), fontsize=10)
    ax.set_ylabel("Standard Error", fontsize=10)
    ax.axvline(x=0.0 if is_log else 0.0, color="black",
               linestyle=":", linewidth=0.7, alpha=0.4)
    ax.legend(fontsize=8, loc="upper right", framealpha=0.8)

    ax.set_title(
        f"Funnel Plot — {metric.value} (k = {k})",
        fontsize=11, fontweight="bold", loc="left",
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    fig.savefig(output_path, dpi=plot_config.dpi, bbox_inches="tight")
    plt.close(fig)


def _funnel_xlabel(metric: EffectMetric) -> str:
    labels = {
        EffectMetric.OR: "Log Odds Ratio",
        EffectMetric.RR: "Log Risk Ratio",
        EffectMetric.RD: "Risk Difference",
        EffectMetric.HR: "Log Hazard Ratio",
        EffectMetric.MD: "Mean Difference",
        EffectMetric.SMD: "Standardized Mean Difference",
    }
    return labels.get(metric, "Effect Size")
