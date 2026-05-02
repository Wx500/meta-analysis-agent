"""Automated report generation — PRISMA methods + results in Markdown/HTML."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any, Optional

from meta_agent.config import PipelineConfig
from meta_agent.utils.logger import log
from meta_agent.utils.models import MetaResult, PipelineResult, PRISMARecord, SubgroupResult


def generate_report(
    result: PipelineResult,
    config: PipelineConfig,
    output_dir: str = "output",
) -> str:
    """Generate a complete meta-analysis report in Markdown format.

    Returns the path to the generated report.
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    sections: list[str] = [
        _header(config),
    ]

    if config.report.include_methods:
        sections.append(_methods_section(config, result))

    if result.search:
        sections.append(_search_results_section(result.search))

    if result.screening:
        sections.append(_screening_section(result.screening))

    if config.report.include_prisma and result.prisma:
        sections.append(_prisma_section(result.prisma))

    if result.extraction:
        sections.append(_extraction_section(result.extraction))

    if result.meta:
        sections.append(_meta_results_section(result.meta, config))

    if result.subgroup:
        sections.append(_subgroup_section(result.subgroup))

    sections.append(_footer())

    report_text = "\n\n".join(sections)

    # Write report
    report_path = out_path / "meta_analysis_report.md"
    report_path.write_text(report_text, encoding="utf-8")
    log.info("Report written to [data]%s[/data]", report_path)

    # Also save raw results as JSON
    json_path = out_path / "meta_analysis_results.json"
    json_path.write_text(
        result.model_dump_json(indent=2, exclude_none=True),
        encoding="utf-8",
    )

    return str(report_path)


def _header(config: PipelineConfig) -> str:
    return f"""# {config.report.title}

**Generated:** {date.today().isoformat()}
**Software:** Meta-Analysis Agent v0.1.0

---

## Abstract

This report presents the results of a systematic review and meta-analysis
conducted using the Meta-Analysis Agent pipeline. The analysis follows
PRISMA 2020 reporting guidelines.
"""


def _methods_section(config: PipelineConfig, result: PipelineResult) -> str:
    search = config.search
    analysis = config.analysis

    lines = [
        "## Methods",
        "",
        "### Search Strategy",
        f"- Databases searched: {', '.join(db.value for db in search.databases)}",
        f"- Search queries: `{'`; `'.join(search.queries)}`",
        f"- Date range: {search.date_from} to {search.date_to or 'present'}",
        f"- Language restriction: {', '.join(search.languages)}",
        f"- Maximum results per database: {search.max_results_per_db}",
        "",
        "### Selection Criteria",
        f"- Study designs included: {', '.join(d.value for d in config.screening.study_designs)}",
        f"- Minimum sample size: {config.screening.min_sample_size}",
        f"- Deduplication threshold: {config.screening.dedup_threshold}%",
        "",
        "### Statistical Analysis",
        f"- Effect metric: {analysis.metric.value}",
        f"- Meta-analysis model: {analysis.model.value}-effects",
        f"- Estimation method: {analysis.method.value}",
        f"- Significance level: α = {analysis.alpha}",
        f"- Heterogeneity: I², Cochran's Q, τ²",
    ]
    if analysis.run_egger:
        lines.append("- Publication bias: Egger test, Begg test, Trim-and-fill")
    if analysis.run_leave_one_out:
        lines.append("- Sensitivity: Leave-one-out analysis")
    if analysis.prediction_interval:
        lines.append("- Prediction interval: Higgins-Thompson-Spiegelhalter method")

    lines.append("")
    return "\n".join(lines)


def _search_results_section(search_result) -> str:
    lines = [
        "## Search Results",
        "",
        f"| Database | Records Retrieved |",
        f"|----------|-------------------|",
    ]
    for db, count in search_result.per_db_counts.items():
        lines.append(f"| {db} | {count} |")
    lines.append(f"| **Total** | **{search_result.total_hits}** |")
    lines.append("")
    return "\n".join(lines)


def _screening_section(screening_result) -> str:
    lines = [
        "## Screening",
        "",
        f"- Records after deduplication: {screening_result.n_after_dedup}",
        f"- Records screened (title/abstract): {screening_result.n_screened}",
        f"- Records included: **{screening_result.n_included}**",
        f"- Records excluded: {screening_result.n_excluded}",
    ]
    if screening_result.reasons_excluded:
        lines.append("")
        lines.append("### Reasons for Exclusion")
        lines.append("")
        for reason, count in screening_result.reasons_excluded.items():
            lines.append(f"- {reason}: n = {count}")
    lines.append("")
    return "\n".join(lines)


def _prisma_section(prisma: PRISMARecord) -> str:
    from meta_agent.report.prisma import render_prisma_text
    diagram = render_prisma_text(prisma)
    return f"## PRISMA 2020 Flow Diagram\n\n```\n{diagram}\n```\n"


def _extraction_section(extraction_result) -> str:
    lines = [
        "## Data Extraction",
        "",
        f"- Studies with extractable data: {extraction_result.n_extracted}",
        f"- Failed extractions: {extraction_result.n_failed}",
    ]
    if extraction_result.studies:
        lines.append("")
        lines.append("| Study | Outcome | Metric | Groups |")
        lines.append("|-------|---------|--------|--------|")
        for s in extraction_result.studies:
            lines.append(
                f"| {s.study_id[:40]} | {s.outcome_name[:30]} | "
                f"{s.metric.value} | {len(s.groups)} |"
            )
    lines.append("")
    return "\n".join(lines)


def _meta_results_section(meta: MetaResult, config: PipelineConfig) -> str:
    is_log = meta.metric.value in ("OR", "RR", "HR")

    if is_log:
        est_str = (
            f"{meta.pooled_estimate:.4f} "
            f"(natural: {2.71828 ** meta.pooled_estimate:.4f})"
            if False else f"log-scale: {meta.pooled_estimate:.4f}"
        )
    else:
        est_str = f"{meta.pooled_estimate:.4f}"

    lines = [
        "## Meta-Analysis Results",
        "",
        "### Primary Analysis",
        "",
        f"| Parameter | Value |",
        f"|-----------|-------|",
        f"| Number of studies (k) | {meta.k} |",
        f"| Model | {meta.model.value}-effects |",
        f"| Method | {meta.method.value} |",
        f"| Pooled estimate | {meta.pooled_estimate:.4f} |",
        f"| SE | {meta.pooled_se:.4f} |",
        f"| 95% CI | [{meta.pooled_ci_lower:.4f}, {meta.pooled_ci_upper:.4f}] |",
        f"| z-value | {meta.z_value:.4f} |",
        f"| p-value | {meta.p_value:.4f} |",
        f"| | |",
        f"### Heterogeneity",
        f"| | |",
        f"| I² | {meta.i_squared:.1f}% |",
        f"| I² 95% CI | [{meta.i_squared_ci[0]:.1f}%, {meta.i_squared_ci[1]:.1f}%] |",
        f"| Cochran's Q | Q({meta.q_df}) = {meta.q_statistic:.2f} |",
        f"| Q p-value | {meta.q_pvalue:.4f} |",
        f"| τ² | {meta.tau_squared:.4f} |",
        f"| τ | {meta.tau:.4f} |",
        f"| H² | {meta.h_squared:.2f} |",
    ]

    if meta.prediction_interval[0] != 0.0 or meta.prediction_interval[1] != 0.0:
        lines.append(
            f"| Prediction interval | [{meta.prediction_interval[0]:.4f}, "
            f"{meta.prediction_interval[1]:.4f}] |"
        )

    if config.analysis.run_egger:
        lines.extend([
            f"| | |",
            f"### Publication Bias",
            f"| | |",
            f"| Egger intercept | {meta.egger_intercept:.4f} |",
            f"| Egger p-value | {meta.egger_pvalue:.4f} |",
            f"| Begg p-value | {meta.begg_pvalue:.4f} |",
        ])

    if meta.trim_fill_k0 is not None:
        lines.append(f"| Trim-and-fill k0 | {meta.trim_fill_k0} |")
        if meta.trim_fill_adjusted is not None:
            lines.append(f"| Adjusted estimate | {meta.trim_fill_adjusted:.4f} |")

    lines.append("")

    # Figures
    lines.append("### Figures")
    lines.append(
        f"- ![Forest Plot](forest.{config.report.figure_format})"
    )
    lines.append(
        f"- ![Funnel Plot](funnel.{config.report.figure_format})"
    )
    lines.append(
        f"- ![Baujat Plot](baujat.{config.report.figure_format})"
    )
    lines.append("")

    return "\n".join(lines)


def _subgroup_section(subgroup: SubgroupResult) -> str:
    lines = [
        "### Subgroup Analysis",
        f"- Variable: {subgroup.subgroup_name}",
        f"- Levels: {', '.join(subgroup.levels)}",
        f"- Q-between: {subgroup.q_between:.2f} (df = {subgroup.q_between_df}), "
        f"p = {subgroup.q_between_pvalue:.4f}",
        "",
    ]
    for mr in subgroup.per_level:
        lines.append(
            f"  - k = {mr.k}, pooled = {mr.pooled_estimate:.4f} "
            f"[{mr.pooled_ci_lower:.4f}, {mr.pooled_ci_upper:.4f}], "
            f"I² = {mr.i_squared:.1f}%"
        )
    lines.append("")
    return "\n".join(lines)


def _footer() -> str:
    return (
        "---\n"
        "*Report generated by Meta-Analysis Agent v0.1.0 "
        f"on {date.today().isoformat()}.*\n"
        "*This is an automated report. Please review all results "
        "and verify against original literature before publication.*\n"
    )
