"""Fuzzy deduplication of citation records using rapidfuzz."""

from __future__ import annotations

from rapidfuzz import fuzz

from meta_agent.utils.logger import log
from meta_agent.utils.models import Citation


def _normalize(s: str) -> str:
    """Lower-case, strip punctuation, collapse whitespace."""
    import re
    s = s.lower()
    s = re.sub(r"[^\w\s]", "", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def _make_key(citation: Citation) -> tuple[str, str, str]:
    """Build a dedup key: (normalized title, first author last name, year)."""
    title = _normalize(citation.title)
    first_author = ""
    if citation.authors:
        first_author = _normalize(citation.authors[0].last_name)
    year = str(citation.year or "")
    return title, first_author, year


def deduplicate(
    records: list[Citation],
    threshold: float = 85.0,
) -> list[Citation]:
    """Fuzzy deduplicate a list of citations.

    Strategy:
    1. Group by exact match on (first-author-lastname + year).
    2. Within each group, compare titles with token_set_ratio.
    3. Keep one representative (prefer PubMed → Cochrane → CT.gov → other).
    """
    if not records:
        return []

    db_preference = {
        "pubmed": 0,
        "cochrane": 1,
        "clinicaltrials": 2,
        "embase": 3,
        "cnki": 4,
    }

    # Sort by DB preference so the "best" record is kept first
    records_sorted = sorted(
        records,
        key=lambda r: (db_preference.get(r.source_db.value, 99), r.title),
    )

    kept: list[Citation] = []
    n_duplicates = 0

    for r in records_sorted:
        r_title = _normalize(r.title)
        r_author = ""
        if r.authors:
            r_author = _normalize(r.authors[0].last_name)
        r_year = str(r.year or "")

        is_dup = False
        for k in kept:
            k_title = _normalize(k.title)
            k_author = ""
            if k.authors:
                k_author = _normalize(k.authors[0].last_name)
            k_year = str(k.year or "")

            # Fast pre-filter: same first author + same year
            if r_author and k_author and r_year and k_year:
                if r_author != k_author or r_year != k_year:
                    continue

            # Compare titles
            if len(r_title) < 10 or len(k_title) < 10:
                ratio = fuzz.ratio(r_title, k_title)
            else:
                ratio = fuzz.token_set_ratio(r_title, k_title)

            if ratio >= threshold:
                is_dup = True
                break

        if is_dup:
            n_duplicates += 1
        else:
            kept.append(r)

    log.info(
        "Deduplication: %d records → %d unique (removed %d duplicates, threshold=%.0f%%)",
        len(records),
        len(kept),
        n_duplicates,
        threshold,
    )
    return kept
