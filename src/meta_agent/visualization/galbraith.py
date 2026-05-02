"""Galbraith radial plot — heterogeneity diagnostic.

Plots standardized effect (z-score) against precision (1/SE).
Studies lying outside the ±2 band contribute most to heterogeneity.
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from meta_agent.config import AnalysisConfig, PlotConfig
from meta_agent.utils.models import EffectSize


def plot_galbraith(
    effects: list[EffectSize],
    analysis_config: AnalysisConfig,
    plot_config: PlotConfig,
    output_path: str,
) -> None:
    """Galbraith radial plot.

    Y = Z-score (estimate/SE) → standardized effect
    X = 1/SE → precision

    Regression through origin gives the pooled estimate (slope).
    The ±2 band corresponds to 95% expected range under homogeneity.
    """
    k = len(effects)
    if k < 2:
        return

    yi = np.array([e.estimate for e in effects])
    sei = np.array([max(e.se, 1e-10) for e in effects])

    precision = 1.0 / sei
    z_score = yi * precision   # Y / SE = Z

    # Fixed-effects pooled (slope through origin)
    pooled = np.average(yi, weights=precision ** 2)

    fig, ax = plt.subplots(
        figsize=(plot_config.width_inches, plot_config.width_inches * 0.8),
        dpi=plot_config.dpi,
    )

    # Reference regression line through origin
    x_range = np.linspace(0, max(precision) * 1.15, 100)
    ax.plot(x_range, pooled * x_range, "k-", linewidth=1.0, alpha=0.5,
            label=f"Pooled effect (slope = {pooled:.3f})")

    # ± 2 SD band
    ax.plot(x_range, pooled * x_range + 2, "gray", linestyle="--",
            linewidth=0.8, alpha=0.5)
    ax.plot(x_range, pooled * x_range - 2, "gray", linestyle="--",
            linewidth=0.8, alpha=0.5, label=r"$\pm$2 SD band")

    # Studies
    ax.scatter(precision, z_score, s=50, c="navy",
               edgecolors="white", linewidths=0.8, zorder=5, alpha=0.85)

    for i, e in enumerate(effects):
        ax.annotate(
            e.study_id[:15],
            (precision[i], z_score[i]),
            textcoords="offset points",
            xytext=(6, 6),
            fontsize=plot_config.annotation_fontsize - 1,
            alpha=0.65,
        )

    ax.set_xlabel("Precision (1 / SE)", fontsize=10)
    ax.set_ylabel("Standardized estimate (Z-score = θ / SE)", fontsize=10)
    ax.legend(fontsize=8, loc="upper left", framealpha=0.8)
    ax.axhline(y=0, color="black", linestyle=":", linewidth=0.6, alpha=0.3)

    ax.set_title(
        f"Galbraith Radial Plot — k = {k}",
        fontsize=11, fontweight="bold", loc="left",
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    fig.savefig(output_path, dpi=plot_config.dpi, bbox_inches="tight")
    plt.close(fig)
