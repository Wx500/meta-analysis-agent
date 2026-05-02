"""Structured data extraction from included studies."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from meta_agent.config import ExtractionConfig
from meta_agent.extraction.parser import (
    extract_outcome_data,
    extract_sample_size,
    extract_text_from_pdf,
)
from meta_agent.utils.logger import log
from meta_agent.utils.models import (
    Citation,
    EffectMetric,
    ExtractionResult,
    OutcomeData,
    ROBLevel,
    ScreeningResult,
    StudyData,
)


def extract_data(
    screening_result: ScreeningResult,
    config: ExtractionConfig,
    pdf_dir: str | None = None,
) -> ExtractionResult:
    """Extract structured outcome data from included studies.

    For each included study:
    1. Parse full-text PDF if available.
    2. Extract PICO entities and numerical outcome data.
    3. Package into StudyData with associated OutcomeData groups.
    """
    included = [
        e for e in screening_result.entries if e.decision == "include"
    ]

    studies: list[StudyData] = []
    failures: list[str] = []

    for entry in included:
        citation = entry.citation
        study_id = _make_study_id(citation)

        try:
            # Get full text if available
            pdf_text = ""
            if pdf_dir and citation.pdf_path:
                try:
                    pdf_text = extract_text_from_pdf(citation.pdf_path)
                except Exception:
                    pass

            combined_text = f"{citation.title}. {citation.abstract} {pdf_text}"

            # Extract numerical outcome data
            raw_outcomes = extract_outcome_data(
                combined_text, config.outcome_primary
            )

            # Build groups
            groups = _build_outcome_groups(raw_outcomes, config.metric_primary, combined_text)

            study_data = StudyData(
                study_id=study_id,
                citation=citation,
                outcome_name=config.outcome_primary,
                metric=config.metric_primary,
                groups=groups,
                rob=_assess_rob(citation),
            )
            studies.append(study_data)

        except Exception as exc:
            failures.append(f"{study_id}: {exc}")
            log.warning("Failed to extract data from %s: %s", study_id, exc)

    log.info(
        "Extraction: %d studies extracted, %d failed",
        len(studies),
        len(failures),
    )

    return ExtractionResult(
        studies=studies,
        n_extracted=len(studies),
        n_failed=len(failures),
        failure_reasons=failures,
    )


def _make_study_id(citation: Citation) -> str:
    """Generate a standardized study identifier."""
    first_author = ""
    if citation.authors:
        first_author = citation.authors[0].last_name.lower()
    year = str(citation.year or "unknown")
    source = citation.source_id[:8] if citation.source_id else "noid"
    return f"{first_author}_{year}_{source}"


def _build_outcome_groups(
    raw_outcomes: list[dict],
    metric: EffectMetric,
    full_text: str,
) -> list[OutcomeData]:
    """Convert raw extracted outcome dicts into OutcomeData models."""
    groups: list[OutcomeData] = []

    for raw in raw_outcomes:
        # Two groups per comparison
        if "group1_events" in raw and "group1_n" in raw:
            groups.append(OutcomeData(
                group_label=raw.get("group1_label", "Intervention"),
                n=raw["group1_n"],
                events=raw["group1_events"],
            ))
        if "group2_events" in raw and "group2_n" in raw:
            groups.append(OutcomeData(
                group_label=raw.get("group2_label", "Control"),
                n=raw["group2_n"],
                events=raw["group2_events"],
            ))

    # If no structured outcomes found, try to infer from sample size
    if not groups:
        n = extract_sample_size(full_text)
        if n:
            groups.append(OutcomeData(group_label="Total", n=n))

    return groups


def _assess_rob(citation: Citation) -> ROBLevel:
    """Simplified risk-of-bias assessment based on study design."""
    design = citation.study_design.value
    if design == "RCT":
        return ROBLevel.MODERATE
    if design in ("cohort", "case_control"):
        return ROBLevel.HIGH
    return ROBLevel.UNCLEAR
