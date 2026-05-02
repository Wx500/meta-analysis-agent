# Meta-Analysis Agent

[![CI](https://github.com/anthropics/meta-analysis-agent/actions/workflows/ci.yaml/badge.svg)](https://github.com/anthropics/meta-analysis-agent/actions/workflows/ci.yaml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

**Clinical research meta-analysis automation CLI agent** — a PRISMA 2020-compliant pipeline for systematic review and meta-analysis.

Automates the entire workflow: literature search → deduplication → screening → data extraction → statistical meta-analysis → publication-quality figures → automated report.

---

## Features

- **Multi-database search** — PubMed (NCBI E-utilities), ClinicalTrials.gov, with extensible adapters for CNKI, Embase, Cochrane
- **PRISMA 2020 compliance** — automatic flow tracking at each stage
- **Fuzzy deduplication** — rapidfuzz-based title/author/year matching
- **PICO keyword screening** — rule-based abstract screening with configurable inclusion/exclusion keywords
- **Automated data extraction** — PDF full-text parsing + structured outcome extraction
- **Comprehensive meta-analysis** — fixed-effects (inverse variance) + random-effects (DL, REML, Paule-Mandel)
- **Heterogeneity** — I² (with CI), Cochran's Q, τ², H², prediction interval
- **Publication bias** — Egger regression, Begg rank correlation, trim-and-fill
- **Sensitivity analysis** — leave-one-out, cumulative meta-analysis
- **Subgroup analysis** — Q-between test + per-level forest plots
- **Publication-quality figures** — forest, funnel, Baujat, Galbraith plots (300 DPI PDF/SVG)
- **Automated report** — Markdown report with methods, results, PRISMA diagram, figure references

## Installation

```bash
pip install meta-analysis-agent
```

Or from source:

```bash
git clone https://github.com/anthropics/meta-analysis-agent.git
cd meta-analysis-agent
pip install -e ".[dev]"
```

## Quick Start

### 1. Generate a config file

```bash
meta-agent init
```

### 2. Edit `config.yaml` with your search terms

```yaml
search:
  databases: [pubmed, clinicaltrials]
  queries:
    - "your intervention AND your condition"
  email: "your.email@institution.edu"  # Required for PubMed
```

### 3. Run the full pipeline

```bash
meta-agent run --config config.yaml --output-dir output/
```

### 4. Or run step-by-step

```bash
# Search only
meta-agent search "aspirin AND colorectal cancer prevention" --db pubmed -o search_results.json

# Screen results
meta-agent screen --config config.yaml --search-file search_results.json -o screening_results.json

# Extract data (requires PDFs in ./pdfs/)
meta-agent extract --config config.yaml --screen-file screening_results.json --pdf-dir ./pdfs/

# Run meta-analysis
meta-agent analyze --config config.yaml --extract-file extraction_results.json --model random

# Generate PRISMA diagram
meta-agent prisma --data pipeline_result.json --output prisma.svg
```

## CLI Reference

| Command | Description |
|---------|-------------|
| `meta-agent init` | Generate default `config.yaml` |
| `meta-agent search <query>` | Search literature databases |
| `meta-agent screen` | Screen search results (dedup + PICO) |
| `meta-agent extract` | Extract data from included studies |
| `meta-agent analyze` | Run meta-analysis + generate figures |
| `meta-agent run` | Run the complete pipeline |
| `meta-agent prisma` | Generate PRISMA 2020 flow diagram |

## Supported Effect Metrics

| Metric | Description | Transformation |
|--------|-------------|---------------|
| `OR` | Odds ratio | Log-transformed |
| `RR` | Risk ratio / relative risk | Log-transformed |
| `RD` | Risk difference | None (raw scale) |
| `HR` | Hazard ratio | Log-transformed |
| `MD` | Mean difference | None (raw scale) |
| `SMD` | Standardized mean difference (Hedges' g) | None |
| `CORR` | Correlation coefficient | Fisher's z |
| `PROP` | Single proportion | Logit |

## Statistical Methods

### Heterogeneity Estimation
- **DL** — DerSimonian-Laird (method of moments, default, most widely used)
- **REML** — Restricted maximum likelihood (recommended for small k)
- **PM** — Paule-Mandel (iterative, robust to outliers)
- **EB** — Empirical Bayes (approximated via REML)

### Publication Bias
- **Egger test** — weighted linear regression of SND vs. precision
- **Begg test** — Kendall's tau rank correlation
- **Trim-and-fill** — Duval & Tweedie non-parametric adjustment

## Configuration

See [examples/config_example.yaml](examples/config_example.yaml) for a complete annotated example.

Key sections:
- `search` — databases, queries, date range, API keys
- `screening` — dedup threshold, study designs, PICO keywords, exclusions
- `extraction` — primary outcome, effect metric
- `analysis` — model (fixed/random), method (DL/REML/PM), bias tests, sensitivity
- `plot` — DPI, format, dimensions, annotations
- `report` — output directory, title, sections to include

## Output Structure

```
output/
├── 01_search_results.json      # Raw search output
├── 02_screening_results.json   # Dedup + screening decisions
├── 03_extraction_results.json  # Extracted study data
├── 04_meta_results.json        # Pooled estimates + heterogeneity + bias
├── 05_subgroup_results.json    # Subgroup analysis (if enabled)
├── forest.pdf                  # Forest plot
├── funnel.pdf                  # Funnel plot
├── baujat.pdf                  # Baujat influence plot
├── meta_analysis_report.md     # Automated report
├── prisma.svg                  # PRISMA 2020 flow diagram
└── pipeline_result.json        # Complete pipeline output
```

## Extending the Agent

### Adding a new database

Subclass `BaseSearcher` and implement `search()` and `fetch_details()`:

```python
from meta_agent.search.base import BaseSearcher
from meta_agent.utils.models import Citation, SourceDB

class MyDatabaseSearcher(BaseSearcher):
    source_db = SourceDB.CNKI  # or add to enum

    def search(self, query: str, max_results: int = 100) -> list[Citation]:
        # Implement search logic
        ...

    def fetch_details(self, source_ids: list[str]) -> list[Citation]:
        # Implement detail fetch
        ...
```

Then register in `SearchOrchestrator._get_searcher()`.

### Adding a new effect metric

Add the metric to `EffectMetric` enum in `models.py`, then add the calculator function in `effects.py` and dispatch in `compute_effect()`.

## Requirements

- Python 3.11+
- matplotlib 3.8+
- scipy 1.12+
- statsmodels 0.14+

## Development

```bash
pip install -e ".[dev]"
ruff check src/ tests/        # Lint
mypy src/meta_agent/           # Type check
pytest tests/ -v               # Run tests
```

## License

MIT — see [LICENSE](LICENSE).

## Disclaimer

This tool automates computation and visualization. All study inclusion/exclusion decisions, data extraction, and clinical interpretations require domain expert review. Automated meta-analysis results should be verified against original literature before use in clinical decision-making or publication.

---

*Meta-Analysis Agent v0.1.0 — PRISMA-compliant clinical research meta-analysis automation.*
