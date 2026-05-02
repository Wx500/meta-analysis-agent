"""Full-text availability check and retrieval."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from meta_agent.utils.logger import log
from meta_agent.utils.models import Citation


def check_fulltext_availability(citation: Citation, pdf_dir: str | None = None) -> bool:
    """Check if full-text PDF is available for a citation.

    Priority:
    1. Local PDF directory (if provided)
    2. DOI-based check (open access detection)
    3. PubMed Central availability check
    """
    # Check local PDF directory
    if pdf_dir:
        pdf_path = _find_local_pdf(citation, Path(pdf_dir))
        if pdf_path is not None:
            citation.pdf_path = str(pdf_path)
            citation.is_pdf_available = True
            return True

    # Check DOI for open access
    if citation.doi and _is_open_access_doi(citation.doi):
        citation.is_pdf_available = True
        return True

    # Check if PubMed Central ID available
    if citation.source_id and citation.source_db.value == "pubmed":
        # PMC records often have free full text
        citation.is_pdf_available = _check_pmc_availability(citation.source_id)

    return citation.is_pdf_available


def _find_local_pdf(citation: Citation, pdf_dir: Path) -> Optional[Path]:
    """Try to find a PDF file matching this citation in a local directory."""
    if not pdf_dir.exists():
        return None

    candidates = []

    # Try source_id match (PMID, NCT, etc.)
    if citation.source_id:
        for f in pdf_dir.glob(f"*{citation.source_id}*.pdf"):
            candidates.append(f)

    # Try title keyword match
    if not candidates and citation.title:
        import re
        prefix = re.sub(r"[^\w\s]", "", citation.title[:50].lower())
        prefix = "_".join(prefix.split()[:5])
        if prefix:
            for f in pdf_dir.glob(f"*{prefix}*.pdf"):
                candidates.append(f)

    return candidates[0] if candidates else None


def _is_open_access_doi(doi: str) -> bool:
    """Quick heuristic: try unpaywall-style check. Stub implementation."""
    # A real implementation would query the Unpaywall API:
    # https://api.unpaywall.org/v2/{doi}?email=...
    return False


def _check_pmc_availability(pmid: str) -> bool:
    """Check if PubMed Central has full text for a PMID. Stub implementation."""
    # Real implementation would query:
    # https://www.ncbi.nlm.nih.gov/pmc/utils/idconv/v1.0/?ids={pmid}&format=json
    return False


def filter_fulltext_available(
    citations: list[Citation],
    pdf_dir: str | None = None,
) -> tuple[list[Citation], list[Citation]]:
    """Split citations into available vs. not-available for full text."""
    available: list[Citation] = []
    unavailable: list[Citation] = []

    for c in citations:
        if check_fulltext_availability(c, pdf_dir):
            available.append(c)
        else:
            unavailable.append(c)

    log.info(
        "Full-text check: %d available, %d unavailable (of %d)",
        len(available),
        len(unavailable),
        len(citations),
    )
    return available, unavailable
