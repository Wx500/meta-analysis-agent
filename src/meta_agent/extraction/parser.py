"""PDF and HTML full-text parser for data extraction."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Optional


def extract_text_from_pdf(pdf_path: str | Path) -> str:
    """Extract text from a PDF file using pdfplumber.

    Tries pdfplumber first for accurate table/text separation,
    falls back to pymupdf for speed on large files.
    """
    path = Path(pdf_path)
    if not path.exists():
        raise FileNotFoundError(f"PDF not found: {path}")

    text_parts: list[str] = []

    try:
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
    except Exception:
        # Fallback to pymupdf
        import fitz
        doc = fitz.open(str(path))
        for page in doc:
            text = page.get_text()
            if text:
                text_parts.append(text)
        doc.close()

    return "\n\n".join(text_parts)


def extract_tables_from_pdf(pdf_path: str | Path) -> list[list[list[str]]]:
    """Extract tables from a PDF using pdfplumber."""
    path = Path(pdf_path)
    if not path.exists():
        return []

    all_tables: list[list[list[str]]] = []

    try:
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            for page in pdf.pages:
                tables = page.extract_tables()
                for table in tables:
                    if table:
                        cleaned = [[str(cell or "") for cell in row] for row in table]
                        all_tables.append(cleaned)
    except Exception:
        pass

    return all_tables


def extract_pico_entities(text: str) -> dict[str, list[str]]:
    """Extract PICO entities from text using regex heuristics.

    This is a lightweight rule-based extractor. For production use,
    consider integrating a biomedical NER model (e.g., PubMedBERT).
    """
    pico: dict[str, list[str]] = {
        "population": [],
        "intervention": [],
        "comparator": [],
        "outcome": [],
    }

    # Population patterns
    pop_patterns = [
        r"(?:patients|subjects|participants|adults|children)\s+with\s+([\w\s\-/]+?)(?:\.|,|\s+were|\s+was|\s+who)",
        r"(?:We|we)\s+(?:enrolled|recruited|included|studied)\s+(\d+)\s+(?:patients|subjects)",
        r"(?:a\s+)?cohort\s+of\s+(\d+)\s+([\w\s\-/]+?\s+patients)",
    ]
    for pattern in pop_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            pico["population"].append(match.group(0).strip())

    # Intervention patterns
    int_patterns = [
        r"(?:treated\s+with|received|administered|given)\s+([\w\s\-/()]+?)(?:\.|,|\s+at|\s+for|\s+daily)",
        r"(?:intervention|treatment)\s+(?:group|arm)\s+(?:received|was\s+given)\s+([\w\s\-/()]+?)(?:\.|,)",
    ]
    for pattern in int_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            pico["intervention"].append(match.group(0).strip())

    # Comparator patterns
    comp_patterns = [
        r"(?:compared|versus|vs\.?)\s+(?:to|with)?\s*([\w\s\-/()]+?)(?:\.|,|\s+in|\s+among)",
        r"(?:control|placebo|standard\s+care|usual\s+care)\s+(?:group|arm)",
    ]
    for pattern in comp_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            pico["comparator"].append(match.group(0).strip())

    # Outcome patterns
    outc_patterns = [
        r"(?:primary|secondary|main)\s+(?:endpoint|outcome)\s+(?:was|is|included)\s+([\w\s\-/()]+?)(?:\.|,|\s+and)",
        r"(?:outcomes?\s+(?:included|assessed|measured|evaluated)\s+)([\w\s\-/,()]+?)(?:\.(?:\s|$))",
        r"(?:overall|median|mean)\s+(?:survival|response|duration|rate)\s+(?:of|was)\s+([\d.]+[%]?)",
    ]
    for pattern in outc_patterns:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            pico["outcome"].append(match.group(0).strip())

    return pico


def extract_sample_size(text: str) -> Optional[int]:
    """Extract total sample size from text."""
    patterns = [
        r"(?:n\s*=\s*|N\s*=\s*)(\d[\d,]*)",
        r"(?:enrolled|recruited|included|randomi[sz]ed|analysed|analyzed)\s+(\d[\d,]*)\s+(?:patients|subjects|participants|individuals)",
        r"(?:total\s+(?:of\s+)?|a\s+total\s+of\s+)(\d[\d,]*)\s+(?:patients|subjects|participants)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            n_str = match.group(1).replace(",", "")
            try:
                return int(n_str)
            except ValueError:
                continue
    return None


def extract_outcome_data(text: str, outcome_name: str = "") -> list[dict[str, Any]]:
    """Extract numerical outcome data from text using regex."""
    results: list[dict[str, Any]] = []

    # Look for pattern: group X had N events out of total (OR/RR/HR)
    # e.g., "23 out of 150 (15.3%) in the treatment group vs 45 out of 148 (30.4%) in placebo"
    rr_pattern = re.compile(
        r"(\d[\d,]*)\s*(?:out\s+of|/)\s*(\d[\d,]*)"
        r"\s*(?:\(([\d.]+)%\))?"
        r"\s*(?:in\s+(?:the\s+)?)?([\w\s]+?)(?:group|arm)?"
        r"(?:\s+(?:vs|versus|compared\s+to|and)\s+)"
        r"(\d[\d,]*)\s*(?:out\s+of|/)\s*(\d[\d,]*)"
        r"\s*(?:\(([\d.]+)%\))?"
        r"\s*(?:in\s+(?:the\s+)?)?([\w\s]+?)(?:group|arm)?",
        re.IGNORECASE,
    )

    for match in rr_pattern.finditer(text):
        results.append({
            "group1_events": int(match.group(1).replace(",", "")),
            "group1_n": int(match.group(2).replace(",", "")),
            "group1_label": match.group(4).strip(),
            "group2_events": int(match.group(5).replace(",", "")),
            "group2_n": int(match.group(6).replace(",", "")),
            "group2_label": match.group(8).strip(),
        })

    return results


def extract_section(text: str, section_name: str) -> str:
    """Extract a named section from full text (e.g., 'Methods', 'Results')."""
    patterns = [
        rf"(?:^|\n)(?:[\d.]+\s*)?{section_name}\s*\n(.*?)(?:\n(?:[\d.]+\s*)?[A-Z][A-Za-z\s]+\n|\Z)",
        rf"(?:^|\n){section_name.upper()}\s*\n(.*?)(?:\n[A-Z][A-Z\s]+\n|\Z)",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1).strip()
    return ""
