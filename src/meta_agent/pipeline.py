"""Full pipeline orchestrator — PRISMA-compliant meta-analysis workflow."""

from __future__ import annotations

import json
from pathlib import Path

from meta_agent.config import PipelineConfig
from meta_agent.utils.logger import log
from meta_agent.utils.models import (
    PipelineResult,
    PRISMARecord,
    SourceDB,
)
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn


def run_pipeline(config: PipelineConfig, output_dir: str = "output") -> PipelineResult:
    """Execute the complete meta-analysis pipeline.

    Steps:
    1. Search databases
    2. Deduplicate records
    3. Screen titles/abstracts
    4. Extract structured data
    5. Run meta-analysis (fixed/random effects)
    6. Generate publication-quality figures
    7. Generate automated report
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    result = PipelineResult(
        config_path=str(config),
        output_dir=str(out_path),
    )

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total} steps"),
    ) as progress:
        n_steps = 6
        task = progress.add_task("Running pipeline...", total=n_steps)

        # ── Step 1: Search ─────────────────────────────────────────
        progress.update(task, description="[bold cyan]Step 1/6: Searching databases...[/bold cyan]")
        search_cfg = config.search
        if search_cfg.queries:
            from meta_agent.search.base import SearchOrchestrator
            orch = SearchOrchestrator(
                email=search_cfg.email or config.search.email,
                api_keys={
                    "pubmed": search_cfg.pubmed_api_key,
                    "clinicaltrials": search_cfg.clinicaltrials_api_key,
                },
            )
            # Use first query as primary (or combined)
            query = " OR ".join(f"({q})" for q in search_cfg.queries)
            search_result = orch.search(
                query,
                search_cfg.databases,
                search_cfg.max_results_per_db,
            )
            result.search = search_result
            _save_json(search_result, out_path / "01_search_results.json")

            # PRISMA: records identified
            result.prisma.n_identified = search_result.total_hits
        else:
            log.warning("No search queries configured — skipping search step")
            result.prisma.n_identified = 0

        progress.advance(task)

        # ── Step 2: Dedup + Screen ─────────────────────────────────
        progress.update(task, description="[bold cyan]Step 2/6: Deduplicating records...[/bold cyan]")

        if result.search and result.search.records:
            from meta_agent.screening.dedup import deduplicate
            from meta_agent.screening.screen import screen_abstracts

            deduped = deduplicate(
                result.search.records,
                threshold=config.screening.dedup_threshold,
            )
            result.prisma.n_after_dedup = len(deduped)

            progress.update(task, description="[bold cyan]Step 3/6: Screening abstracts...[/bold cyan]")
            screening = screen_abstracts(deduped, config.screening)
            result.screening = screening
            _save_json(screening, out_path / "02_screening_results.json")

            # PRISMA updates
            result.prisma.n_screened = screening.n_screened
            result.prisma.n_excluded_title_abstract = screening.n_excluded
            result.prisma.n_sought_fulltext = screening.n_included

            progress.advance(task)
        else:
            log.warning("No records to screen — skipping")
            progress.advance(task, 2)

        # ── Step 3: Extract ────────────────────────────────────────
        progress.update(task, description="[bold cyan]Step 4/6: Extracting data...[/bold cyan]")

        if result.screening:
            from meta_agent.extraction.extractor import extract_data
            extraction = extract_data(
                result.screening,
                config.extraction,
            )
            result.extraction = extraction
            _save_json(extraction, out_path / "03_extraction_results.json")

            result.prisma.n_assessed_fulltext = extraction.n_extracted + extraction.n_failed
            result.prisma.n_excluded_fulltext = extraction.n_failed
            result.prisma.n_included = extraction.n_extracted
        else:
            log.warning("No screening results — skipping extraction")

        progress.advance(task)

        # ── Step 4: Meta-Analysis ──────────────────────────────────
        progress.update(task, description="[bold cyan]Step 5/6: Running meta-analysis...[/bold cyan]")

        if result.extraction and result.extraction.studies:
            from meta_agent.analysis.meta import run_meta_analysis
            meta_result = run_meta_analysis(
                result.extraction,
                config.analysis,
                config.plot,
                str(out_path),
            )
            result.meta = meta_result
            _save_json(meta_result, out_path / "04_meta_results.json")

            # Subgroup if requested
            if config.analysis.subgroup_variable:
                from meta_agent.analysis.meta import run_subgroup_analysis
                subgroup = run_subgroup_analysis(
                    result.extraction,
                    config.analysis,
                )
                result.subgroup = subgroup
                _save_json(subgroup, out_path / "05_subgroup_results.json")
        else:
            log.warning("No extraction results — skipping meta-analysis")

        progress.advance(task)

        # ── Step 5: Report ─────────────────────────────────────────
        progress.update(task, description="[bold cyan]Step 6/6: Generating report...[/bold cyan]")

        from meta_agent.report.generator import generate_report
        report_path = generate_report(result, config, str(out_path))

        _save_json(result, out_path / "pipeline_result.json")

        progress.advance(task)

    log.info("Pipeline complete! Report: [data]%s[/data]", report_path)
    return result


def _save_json(obj, path: Path) -> None:
    """Save a pydantic model or dict as JSON."""
    try:
        if hasattr(obj, "model_dump_json"):
            data_str = obj.model_dump_json(indent=2, exclude_none=True)
        else:
            data_str = json.dumps(obj, indent=2, ensure_ascii=False, default=str)
        path.write_text(data_str, encoding="utf-8")
    except Exception as exc:
        log.warning("Failed to save %s: %s", path.name, exc)
