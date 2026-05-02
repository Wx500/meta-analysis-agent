"""Configuration management — YAML config file with pydantic validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, Field

from meta_agent.utils.models import EffectMetric, MetaModel, REMethod, SourceDB, StudyDesign


class SearchConfig(BaseModel):
    databases: list[SourceDB] = [SourceDB.PUBMED]
    queries: list[str] = []
    max_results_per_db: int = Field(default=500, ge=1, le=5000)
    date_from: str = "2010-01-01"
    date_to: str = ""
    languages: list[str] = ["en", "zh"]
    email: str = ""                              # Required for NCBI E-utilities
    api_key: str = ""                            # NCBI API key (optional, increases rate limit)
    pubmed_api_key: str = ""
    clinicaltrials_api_key: str = ""


class ScreeningConfig(BaseModel):
    dedup_threshold: float = Field(default=85.0, ge=60.0, le=100.0)
    study_designs: list[StudyDesign] = [StudyDesign.RCT]
    min_sample_size: int = 10
    pico_keywords: dict[str, list[str]] = Field(default_factory=lambda: {
        "population": [],
        "intervention": [],
        "comparator": [],
        "outcome": [],
    })
    exclusion_keywords: list[str] = []


class ExtractionConfig(BaseModel):
    outcome_primary: str = ""
    outcome_secondary: list[str] = []
    metric_primary: EffectMetric = EffectMetric.OR
    metric_secondary: list[EffectMetric] = []
    auto_parse_pdf: bool = True


class AnalysisConfig(BaseModel):
    model: MetaModel = MetaModel.RANDOM
    method: REMethod = REMethod.DL
    alpha: float = Field(default=0.05, ge=0.001, le=0.5)
    metric: EffectMetric = EffectMetric.OR
    # Subgroup
    subgroup_variable: str = ""
    subgroup_levels: list[str] = []
    # Sensitivity
    run_leave_one_out: bool = True
    run_cumulative: bool = False
    # Bias
    run_egger: bool = True
    run_begg: bool = True
    run_trim_fill: bool = True
    # Prediction interval
    prediction_interval: bool = True


class PlotConfig(BaseModel):
    dpi: int = 300
    format: str = "pdf"
    width_inches: float = 8.0
    height_inches: float = 10.0
    show_weights: bool = True
    sort_by_weight: bool = False
    sort_by_year: bool = True
    reference_line: float = 0.0           # 0 for OR/RR/HR, 0 for MD/SMD
    colormap: str = "viridis"
    annotation_fontsize: float = 8.0


class ReportConfig(BaseModel):
    output_dir: str = "output"
    title: str = "Meta-Analysis Report"
    include_prisma: bool = True
    include_methods: bool = True
    include_tables: bool = True
    include_figures: bool = True
    figure_format: str = "pdf"
    template: str = "default"


class PipelineConfig(BaseModel):
    """Root configuration for the entire meta-analysis pipeline."""
    search: SearchConfig = Field(default_factory=SearchConfig)
    screening: ScreeningConfig = Field(default_factory=ScreeningConfig)
    extraction: ExtractionConfig = Field(default_factory=ExtractionConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    plot: PlotConfig = Field(default_factory=PlotConfig)
    report: ReportConfig = Field(default_factory=ReportConfig)
    verbose: bool = False

    @classmethod
    def from_yaml(cls, path: str | Path) -> "PipelineConfig":
        path = Path(path)
        if not path.exists():
            raise FileNotFoundError(f"Config file not found: {path}")
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        return cls.model_validate(raw or {})

    def to_yaml(self, path: str | Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        yaml_str = yaml.dump(
            self.model_dump(mode="json", exclude_none=True),
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False,
            indent=2,
        )
        path.write_text(yaml_str, encoding="utf-8")


def load_config(path: str | Path) -> PipelineConfig:
    return PipelineConfig.from_yaml(path)


def create_default_config(path: str | Path) -> PipelineConfig:
    cfg = PipelineConfig()
    cfg.to_yaml(path)
    return cfg
