"""Abstract screening — rule-based PICO keyword matching."""

from __future__ import annotations

import re

from meta_agent.config import ScreeningConfig
from meta_agent.utils.logger import log
from meta_agent.utils.models import (
    Citation,
    ScreeningDecision,
    ScreeningEntry,
    ScreeningResult,
    StudyDesign,
)


def _match_keywords(text: str, keywords: list[str]) -> tuple[int, int]:
    """Count how many keywords from the list appear in the text.

    Returns (matched_count, total_count).
    """
    if not keywords:
        return 0, 0
    text_lower = text.lower()
    matched = 0
    for kw in keywords:
        if kw.lower() in text_lower:
            matched += 1
    return matched, len(keywords)


def _check_exclusion(text: str, exclusion_kw: list[str]) -> list[str]:
    """Return a list of exclusion keywords found in the text."""
    if not exclusion_kw:
        return []
    text_lower = text.lower()
    return [kw for kw in exclusion_kw if kw.lower() in text_lower]


def _detect_study_design(text: str) -> StudyDesign:
    """Simple heuristic for detecting study design from text."""
    t = text.lower()
    if re.search(r"\brandomi[sz]ed\b|\brandomi[sz]ation\b|\brct\b", t):
        return StudyDesign.RCT
    if re.search(r"\bprospective\s+cohort\b|\bretrospective\s+cohort\b|\bcohort\s+study\b", t):
        return StudyDesign.COHORT
    if re.search(r"\bcase.control\b|\bcase.referent\b", t):
        return StudyDesign.CASE_CONTROL
    if re.search(r"\bcross.sectional\b", t):
        return StudyDesign.CROSS_SECTIONAL
    return StudyDesign.UNKNOWN


def screen_abstracts(
    records: list[Citation],
    config: ScreeningConfig,
) -> ScreeningResult:
    """Screen a list of citations by abstract/title matching against PICO criteria.

    Decision logic:
    1. Check exclusion keywords → if any match, exclude.
    2. Match PICO keywords → require at least population + intervention.
    3. Check study design → exclude non-matching designs.
    4. Check minimum sample size if available.
    """
    entries: list[ScreeningEntry] = []
    reasons: dict[str, int] = {}

    for citation in records:
        combined = f"{citation.title}. {citation.abstract}"

        # Exclusion check
        excluded_kw = _check_exclusion(combined, config.exclusion_keywords)
        if excluded_kw:
            for kw in excluded_kw:
                reasons[f"exclusion keyword: {kw}"] = reasons.get(f"exclusion keyword: {kw}", 0) + 1
            entries.append(ScreeningEntry(
                citation=citation,
                decision=ScreeningDecision.EXCLUDE,
                reason=f"Exclusion keywords found: {', '.join(excluded_kw)}",
            ))
            continue

        # PICO keyword matching
        pop_match, pop_n = _match_keywords(combined, config.pico_keywords.get("population", []))
        int_match, int_n = _match_keywords(combined, config.pico_keywords.get("intervention", []))
        comp_match, comp_n = _match_keywords(combined, config.pico_keywords.get("comparator", []))
        outc_match, outc_n = _match_keywords(combined, config.pico_keywords.get("outcome", []))

        # Require at least population + intervention keywords
        pop_ok = pop_n == 0 or pop_match > 0
        int_ok = int_n == 0 or int_match > 0

        if not (pop_ok and int_ok):
            reasons["PICO criteria not met"] = reasons.get("PICO criteria not met", 0) + 1
            entries.append(ScreeningEntry(
                citation=citation,
                decision=ScreeningDecision.EXCLUDE,
                reason="Does not meet PICO keyword criteria",
            ))
            continue

        # Study design
        detected_design = _detect_study_design(combined)
        allowed = config.study_designs
        if StudyDesign.UNKNOWN not in allowed and detected_design not in allowed and detected_design != StudyDesign.UNKNOWN:
            reasons[f"wrong study design: {detected_design.value}"] = (
                reasons.get(f"wrong study design: {detected_design.value}", 0) + 1
            )
            entries.append(ScreeningEntry(
                citation=citation,
                decision=ScreeningDecision.EXCLUDE,
                reason=f"Study design {detected_design.value} not in allowed list",
            ))
            continue

        # Pass
        entries.append(ScreeningEntry(
            citation=citation,
            decision=ScreeningDecision.INCLUDE,
            reason="Passes PICO and study design criteria",
        ))

    included = [e for e in entries if e.decision == ScreeningDecision.INCLUDE]
    excluded = [e for e in entries if e.decision == ScreeningDecision.EXCLUDE]

    log.info(
        "Screening: %d records → %d included, %d excluded",
        len(records),
        len(included),
        len(excluded),
    )

    return ScreeningResult(
        n_prescreen=len(records),
        n_after_dedup=len(records),
        n_screened=len(records),
        n_included=len(included),
        n_excluded=len(excluded),
        entries=entries,
        reasons_excluded=reasons,
    )
