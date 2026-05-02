"""PRISMA 2020 flow diagram — text and SVG renderers."""

from __future__ import annotations

from meta_agent.utils.models import PRISMARecord


def render_prisma_text(record: PRISMARecord) -> str:
    """Render the PRISMA 2020 flow diagram as ASCII text."""

    def _or_zero(v: int) -> int:
        return v or 0

    n_id = _or_zero(record.n_identified)
    n_dd = _or_zero(record.n_after_dedup)
    n_scr = _or_zero(record.n_screened)
    n_ex_ta = _or_zero(record.n_excluded_title_abstract)
    n_sought = _or_zero(record.n_sought_fulltext)
    n_not_ret = _or_zero(record.n_not_retrieved)
    n_assessed = _or_zero(record.n_assessed_fulltext)
    n_ex_ft = _or_zero(record.n_excluded_fulltext)
    n_incl = _or_zero(record.n_included)

    lines = [
        "┌─────────────────────────────────────────────────────────────────────┐",
        "│                    PRISMA 2020 Flow Diagram                         │",
        "├─────────────────────────────────────────────────────────────────────┤",
        "│                                                                     │",
        f"│  Records identified from databases (n = {n_id})                     │",
        "│      │                                                              │",
        "│      ▼                                                              │",
        f"│  Records after duplicates removed (n = {n_dd})                      │",
        "│      │                                                              │",
        "│      ▼                                                              │",
        f"│  Records screened (n = {n_scr})                                     │",
        "│      │                                                              │",
        "│      ├── Excluded (title/abstract) ──────────────────────────────   │",
        f"│      │   n = {n_ex_ta}                                              │",
        "│      │                                                              │",
        "│      ▼                                                              │",
        f"│  Full-text articles sought (n = {n_sought})                         │",
        "│      │                                                              │",
        "│      ├── Not retrieved ──────────────────────────────────────────   │",
        f"│      │   n = {n_not_ret}                                            │",
        "│      │                                                              │",
        "│      ▼                                                              │",
        f"│  Full-text articles assessed (n = {n_assessed})                     │",
        "│      │                                                              │",
        "│      ├── Excluded (full-text) ───────────────────────────────────   │",
        f"│      │   n = {n_ex_ft}                                              │",
    ]

    if record.reasons_fulltext_exclusion:
        for reason, count in record.reasons_fulltext_exclusion.items():
            lines.append(f"│      │     · {reason}: n = {count}")

    lines.extend([
        "│      │                                                              │",
        f"│  Studies included in synthesis (n = {n_incl})                       │",
        "│                                                                     │",
        "└─────────────────────────────────────────────────────────────────────┘",
    ])

    return "\n".join(lines)


def render_prisma_svg(record: PRISMARecord) -> str:
    """Generate a minimal PRISMA flow diagram as SVG.

    For a production-grade diagram, consider using a dedicated SVG library
    or the PRISMA 2020 official template. This is a functional placeholder.
    """
    n_id = record.n_identified or 0
    n_dd = record.n_after_dedup or 0
    n_scr = record.n_screened or 0
    n_ex = record.n_excluded_title_abstract or 0
    n_sought = record.n_sought_fulltext or 0
    n_not_ret = record.n_not_retrieved or 0
    n_ass = record.n_assessed_fulltext or 0
    n_ex_ft = record.n_excluded_fulltext or 0
    n_incl = record.n_included or 0

    w, h = 500, 700

    svg = f"""<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">
  <style>
    text {{ font-family: Arial, sans-serif; font-size: 13px; }}
    .title {{ font-size: 16px; font-weight: bold; }}
    .box {{ fill: #e8f0fe; stroke: #1a237e; stroke-width: 1.5; rx: 4; }}
    .excl {{ fill: #fff3e0; stroke: #c62828; stroke-width: 1; rx: 3; stroke-dasharray: 4,2; }}
    .arrow {{ stroke: #333; stroke-width: 1.5; marker-end: url(#arrowhead); }}
  </style>
  <defs><marker id="arrowhead" markerWidth="10" markerHeight="7" refX="10" refY="3.5" orient="auto">
    <polygon points="0 0, 10 3.5, 0 7" fill="#333"/>
  </marker></defs>

  <text x="{w/2}" y="25" text-anchor="middle" class="title">PRISMA 2020 Flow Diagram</text>

  <!-- Identification -->
  <rect x="100" y="45" width="300" height="40" class="box"/>
  <text x="{w/2}" y="62" text-anchor="middle">Records identified: n = {n_id}</text>
  <text x="{w/2}" y="77" text-anchor="middle" font-size="10" fill="#666">Databases</text>

  <!-- Dedup -->
  <line x1="{w/2}" y1="85" x2="{w/2}" y2="110" class="arrow"/>
  <rect x="100" y="110" width="300" height="40" class="box"/>
  <text x="{w/2}" y="127" text-anchor="middle">After duplicates: n = {n_dd}</text>

  <!-- Screening -->
  <line x1="{w/2}" y1="150" x2="{w/2}" y2="175" class="arrow"/>
  <rect x="100" y="175" width="300" height="40" class="box"/>
  <text x="{w/2}" y="192" text-anchor="middle">Screened: n = {n_scr}</text>

  <!-- Excluded TA -->
  <line x1="400" y1="195" x2="430" y2="195" class="arrow"/>
  <rect x="430" y="175" width="160" height="40" class="excl"/>
  <text x="510" y="199" text-anchor="middle">Excluded: n = {n_ex}</text>

  <!-- Full-text sought -->
  <line x1="{w/2}" y1="215" x2="{w/2}" y2="240" class="arrow"/>
  <rect x="100" y="240" width="300" height="40" class="box"/>
  <text x="{w/2}" y="257" text-anchor="middle">Full-text sought: n = {n_sought}</text>

  <!-- Not retrieved -->
  <line x1="400" y1="260" x2="430" y2="260" class="arrow"/>
  <rect x="430" y="240" width="160" height="40" class="excl"/>
  <text x="510" y="264" text-anchor="middle">Not retrieved: n = {n_not_ret}</text>

  <!-- Assessed -->
  <line x1="{w/2}" y1="280" x2="{w/2}" y2="305" class="arrow"/>
  <rect x="100" y="305" width="300" height="40" class="box"/>
  <text x="{w/2}" y="322" text-anchor="middle">Assessed: n = {n_ass}</text>

  <!-- Excluded FT -->
  <line x1="400" y1="325" x2="430" y2="325" class="arrow"/>
  <rect x="430" y="305" width="160" height="40" class="excl"/>
  <text x="510" y="329" text-anchor="middle">Excluded: n = {n_ex_ft}</text>

  <!-- Included -->
  <line x1="{w/2}" y1="345" x2="{w/2}" y2="380" class="arrow"/>
  <rect x="120" y="380" width="260" height="45" style="fill:#c8e6c9; stroke:#2e7d32; stroke-width:2; rx:4;"/>
  <text x="{w/2}" y="400" text-anchor="middle" font-weight="bold">Included in meta-analysis</text>
  <text x="{w/2}" y="417" text-anchor="middle" font-weight="bold">n = {n_incl}</text>

</svg>"""
    return svg
