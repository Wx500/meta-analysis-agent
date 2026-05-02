"""Baujat plot — influence diagnostics for meta-analysis.

The Baujat plot shows each study's contribution to heterogeneity (Q)
against its influence on the pooled estimate.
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


def plot_baujat(
    effects: list[EffectSize],
    analysis_config: AnalysisConfig,
    plot_config: PlotConfig,
    output_path: str,
) -> None:
    """Generate a Baujat influence plot.

    X-axis: squared studentized residual (influence on pooled estimate).
    Y-axis: contribution to Q heterogeneity statistic.
    """
    k = len(effects)
    if k < 3:
        return

    yi = np.array([e.estimate for e in effects])
    sei = np.array([max(e.se, 1e-10) for e in effects])
    wi = 1.0 / sei ** 2

    # Overall pooled estimate (fixed-effects)
    theta_fe = np.average(yi, weights=wi)

    # Individual influence: (θ - θ_{-i})²
    influence = []
    for i in range(k):
        mask = np.ones(k, dtype=bool)
        mask[i] = False
        wi_sub = wi[mask]
        theta_sub = np.average(yi[mask], weights=wi_sub)
        influence.append((theta_sub - theta_fe) ** 2)

    # Heterogeneity contribution per study
    q_contrib = wi * (yi - theta_fe) ** 2

    fig, ax = plt.subplots(
        figsize=(plot_config.width_inches, plot_config.width_inches * 0.75),
        dpi=plot_config.dpi,
    )

    ax.scatter(influence, q_contrib, s=50, c="steelblue",
               edgecolors="white", linewidths=0.5, zorder=5)

    # Annotate studies with high influence or Q contribution
    i_arr = np.array(influence)
    q_arr = np.array(q_contrib)
    for i in range(k):
        if i_arr[i] > np.percentile(i_arr, 80) or q_arr[i] > np.percentile(q_arr, 80):
            ax.annotate(
                effects[i].study_id[:20],
                (influence[i], q_contrib[i]),
                textcoords="offset points",
                xytext=(6, 6),
                fontsize=plot_config.annotation_fontsize - 1,
                alpha=0.8,
            )

    ax.set_xlabel("Influence on pooled estimate\n(squared change in θ when study omitted)",
                  fontsize=9)
    ax.set_ylabel("Contribution to Q heterogeneity", fontsize=9)
    ax.set_title(
        f"Baujat Plot — k = {k}",
        fontsize=11, fontweight="bold", loc="left",
    )
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    plt.tight_layout()
    fig.savefig(output_path, dpi=plot_config.dpi, bbox_inches="tight")
    plt.close(fig)
