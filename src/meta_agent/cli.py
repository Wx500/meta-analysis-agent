"""CLI entry point — typer commands for the meta-analysis pipeline."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer
from rich import print as rprint
from rich.panel import Panel
from rich.table import Table

from meta_agent.config import PipelineConfig, load_config
from meta_agent.utils.logger import console, log, set_verbosity
from meta_agent.utils.models import MetaModel, REMethod, SourceDB

app = typer.Typer(
    name="meta-agent",
    help="Clinical research meta-analysis automation CLI",
    add_completion=True,
    no_args_is_help=True,
)

__all__ = ["app"]


def _banner() -> None:
    rprint(Panel.fit(
        "[bold cyan]Meta-Analysis Agent[/bold cyan] [dim]v0.1.0[/dim]\n"
        "[dim]Clinical research meta-analysis automation pipeline[/dim]",
        border_style="cyan",
    ))


@app.callback()
def main(
    ctx: typer.Context,
    verbose: bool = typer.Option(False, "--verbose", "-v", help="Verbose output"),
    config: Optional[Path] = typer.Option(
        None, "--config", "-c", exists=True, help="Path to YAML config file"
    ),
) -> None:
    set_verbosity(verbose)
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["config_path"] = config
    if verbose:
        _banner()


# ── Search ─────────────────────────────────────────────────────────

@app.command()
def search(
    ctx: typer.Context,
    query: str = typer.Argument(..., help="Search query string"),
    db: str = typer.Option("pubmed", "--db", "-d", help="Comma-separated databases"),
    max_results: int = typer.Option(100, "--max", "-m", help="Max results per DB"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output JSON path"),
) -> None:
    """Search literature databases."""
    databases = [SourceDB(s.strip()) for s in db.split(",")]
    from meta_agent.search.base import SearchOrchestrator
    orch = SearchOrchestrator()
    result = orch.search(query, databases, max_results)
    _show_search_summary(result)
    if output:
        import json
        output.write_text(
            result.model_dump_json(indent=2, exclude={"raw_record"}),
            encoding="utf-8",
        )
        log.info(f"Results written to [data]{output}[/data]")


def _show_search_summary(result) -> None:
    table = Table(title="Search Results")
    table.add_column("Database", style="cyan")
    table.add_column("Hits", style="green", justify="right")
    for db_name, count in result.per_db_counts.items():
        table.add_row(db_name, str(count))
    table.add_row("Total", str(result.total_hits), style="bold")
    console().print(table)


# ── Screen ─────────────────────────────────────────────────────────

@app.command()
def screen(
    ctx: typer.Context,
    config: Path = typer.Option(..., "--config", "-c", help="Path to YAML config"),
    search_file: Path = typer.Option(..., "--search-file", "-s", help="Search results JSON"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output JSON path"),
) -> None:
    """Screen search results (dedup + abstract screening)."""
    cfg = load_config(config)
    from meta_agent.screening.dedup import deduplicate
    from meta_agent.screening.screen import screen_abstracts
    import json

    records_raw = json.loads(search_file.read_text(encoding="utf-8"))
    from meta_agent.utils.models import SearchResult
    search_result = SearchResult.model_validate(records_raw)

    deduped = deduplicate(search_result.records, threshold=cfg.screening.dedup_threshold)
    screening_result = screen_abstracts(deduped, cfg.screening)
    _show_screening_summary(screening_result)
    if output:
        output.write_text(screening_result.model_dump_json(indent=2), encoding="utf-8")


def _show_screening_summary(result) -> None:
    table = Table(title="Screening Summary")
    table.add_column("Stage", style="cyan")
    table.add_column("Count", style="green", justify="right")
    table.add_row("After deduplication", str(result.n_after_dedup))
    table.add_row("Screened", str(result.n_screened))
    table.add_row("Included", f"[green]{result.n_included}[/green]")
    table.add_row("Excluded", f"[red]{result.n_excluded}[/red]")
    if result.reasons_excluded:
        table.add_section()
        for reason, count in result.reasons_excluded.items():
            table.add_row(f"  └ {reason}", str(count), style="dim")
    console().print(table)


# ── Extract ────────────────────────────────────────────────────────

@app.command()
def extract(
    ctx: typer.Context,
    config: Path = typer.Option(..., "--config", "-c", help="Path to YAML config"),
    screen_file: Path = typer.Option(..., "--screen-file", "-s", help="Screening results JSON"),
    pdf_dir: Optional[Path] = typer.Option(None, "--pdf-dir", "-p", help="Directory with PDF full texts"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output JSON path"),
) -> None:
    """Extract data from included studies."""
    cfg = load_config(config)
    from meta_agent.extraction.extractor import extract_data
    import json

    screening_raw = json.loads(screen_file.read_text(encoding="utf-8"))
    from meta_agent.utils.models import ScreeningResult
    screening_result = ScreeningResult.model_validate(screening_raw)

    result = extract_data(screening_result, cfg.extraction, pdf_dir=str(pdf_dir) if pdf_dir else None)
    _show_extraction_summary(result)
    if output:
        output.write_text(result.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")


def _show_extraction_summary(result) -> None:
    from rich.panel import Panel
    console().print(Panel.fit(
        f"Extracted: [green]{result.n_extracted}[/green] studies\n"
        f"Failed: [red]{result.n_failed}[/red] studies",
        title="Extraction Results",
    ))


# ── Analyze ────────────────────────────────────────────────────────

@app.command()
def analyze(
    ctx: typer.Context,
    config: Path = typer.Option(..., "--config", "-c", help="Path to YAML config"),
    extract_file: Path = typer.Option(..., "--extract-file", "-e", help="Extraction results JSON"),
    model: Optional[str] = typer.Option(None, "--model", "-m", help="fixed or random"),
    subgroup: Optional[str] = typer.Option(None, "--subgroup", help="Subgroup variable"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output JSON path"),
    output_dir: Optional[Path] = typer.Option(None, "--output-dir", "-d", help="Directory for plots"),
) -> None:
    """Run meta-analysis on extracted data."""
    cfg = load_config(config)
    if model:
        cfg.analysis.model = MetaModel(model)
    import json

    extraction_raw = json.loads(extract_file.read_text(encoding="utf-8"))
    from meta_agent.utils.models import ExtractionResult
    extraction_result = ExtractionResult.model_validate(extraction_raw)

    from meta_agent.analysis.meta import run_meta_analysis
    out_dir = str(output_dir) if output_dir else cfg.report.output_dir

    meta_result = run_meta_analysis(extraction_result, cfg.analysis, cfg.plot, out_dir)
    _show_meta_summary(meta_result)
    if output:
        output.write_text(meta_result.model_dump_json(indent=2, exclude_none=True), encoding="utf-8")


def _show_meta_summary(result) -> None:
    from rich.panel import Panel
    body = (
        f"Studies: {result.k} | Model: {result.model.value} | Method: {result.method.value}\n"
        f"Pooled estimate: [bold]{result.pooled_estimate:.4f}[/bold] "
        f"(95% CI: {result.pooled_ci_lower:.4f} – {result.pooled_ci_upper:.4f})\n"
        f"p = [bold]{result.p_value:.4f}[/bold] | "
        f"I² = [bold]{result.i_squared:.1f}%[/bold] | "
        f"τ² = {result.tau_squared:.4f}"
    )
    console().print(Panel.fit(body, title="Meta-Analysis Results", border_style="green"))


# ── Run (full pipeline) ────────────────────────────────────────────

@app.command()
def run(
    ctx: typer.Context,
    config: Path = typer.Option(..., "--config", "-c", help="Path to YAML config"),
    output_dir: Optional[Path] = typer.Option(None, "--output-dir", "-d", help="Output directory"),
) -> None:
    """Run the complete meta-analysis pipeline end-to-end."""
    from meta_agent.pipeline import run_pipeline
    cfg = load_config(config)
    out_dir = str(output_dir) if output_dir else cfg.report.output_dir
    result = run_pipeline(cfg, out_dir)
    log.info("Pipeline complete. Output directory: [data]%s[/data]", out_dir)


# ── Init Config ────────────────────────────────────────────────────

@app.command()
def init(
    output: Path = typer.Option(Path("config.yaml"), "--output", "-o", help="Output config path"),
    force: bool = typer.Option(False, "--force", "-f", help="Overwrite existing file"),
) -> None:
    """Generate a default configuration file."""
    if output.exists() and not force:
        log.error("Config file exists. Use --force to overwrite.")
        raise typer.Exit(1)
    from meta_agent.config import create_default_config
    create_default_config(output)
    log.info("Config written to [data]%s[/data]", output)


# ── PRISMA ─────────────────────────────────────────────────────────

@app.command()
def prisma(
    data: Path = typer.Option(..., "--data", "-d", help="Pipeline result JSON"),
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Output SVG path"),
) -> None:
    """Generate PRISMA 2020 flow diagram from pipeline data."""
    import json
    from meta_agent.report.prisma import render_prisma_text

    raw = json.loads(data.read_text(encoding="utf-8"))
    from meta_agent.utils.models import PRISMARecord
    record = PRISMARecord.model_validate(raw.get("prisma", raw))
    diagram = render_prisma_text(record)
    rprint(diagram)
    if output:
        from meta_agent.report.prisma import render_prisma_svg
        svg = render_prisma_svg(record)
        output.write_text(svg, encoding="utf-8")
        log.info("PRISMA SVG written to [data]%s[/data]", output)


if __name__ == "__main__":
    app()
