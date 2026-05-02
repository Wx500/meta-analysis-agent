"""Pydantic data models for the meta-analysis pipeline."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field, field_validator


# ── Enums ──────────────────────────────────────────────────────────

class StudyDesign(str, Enum):
    RCT = "RCT"
    COHORT = "cohort"
    CASE_CONTROL = "case_control"
    CROSS_SECTIONAL = "cross_sectional"
    UNKNOWN = "unknown"


class EffectMetric(str, Enum):
    OR = "OR"        # Odds ratio
    RR = "RR"        # Risk ratio / relative risk
    RD = "RD"        # Risk difference
    HR = "HR"        # Hazard ratio
    MD = "MD"        # Mean difference
    SMD = "SMD"      # Standardized mean difference
    CORR = "CORR"    # Correlation coefficient
    PROP = "PROP"    # Proportion


class MetaModel(str, Enum):
    FIXED = "fixed"
    RANDOM = "random"


class REMethod(str, Enum):
    DL = "DL"        # DerSimonian-Laird
    REML = "REML"    # Restricted maximum likelihood
    PM = "PM"        # Paule-Mandel
    EB = "EB"        # Empirical Bayes


class SourceDB(str, Enum):
    PUBMED = "pubmed"
    CLINICALTRIALS = "clinicaltrials"
    CNKI = "cnki"
    EMBASE = "embase"
    COCHRANE = "cochrane"


class ScreeningDecision(str, Enum):
    INCLUDE = "include"
    EXCLUDE = "exclude"
    UNCLEAR = "unclear"


class ROBLevel(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    UNCLEAR = "unclear"


# ── Literature Models ──────────────────────────────────────────────

class Author(BaseModel):
    last_name: str
    first_name: str = ""
    affiliation: str = ""


class Citation(BaseModel):
    """Standardized citation record from any database."""
    source_db: SourceDB
    source_id: str = ""                    # PMID, NCT, DOI, etc.
    title: str
    abstract: str = ""
    authors: list[Author] = []
    journal: str = ""
    year: Optional[int] = None
    month: Optional[int] = None
    doi: str = ""
    url: str = ""
    keywords: list[str] = []
    study_design: StudyDesign = StudyDesign.UNKNOWN
    is_pdf_available: bool = False
    pdf_path: str = ""
    raw_record: dict[str, Any] = Field(default_factory=dict, exclude=True)


class SearchResult(BaseModel):
    """Aggregated search results with metadata."""
    query: str
    databases: list[SourceDB]
    date_searched: date
    total_hits: int = 0
    records: list[Citation] = []
    per_db_counts: dict[str, int] = Field(default_factory=dict)


# ── Screening Models ───────────────────────────────────────────────

class ScreeningEntry(BaseModel):
    """A single citation after abstract screening."""
    citation: Citation
    decision: ScreeningDecision
    reason: str = ""


class ScreeningResult(BaseModel):
    """Aggregate screening output."""
    n_prescreen: int = 0
    n_after_dedup: int = 0
    n_screened: int = 0
    n_included: int = 0
    n_excluded: int = 0
    entries: list[ScreeningEntry] = []
    reasons_excluded: dict[str, int] = Field(default_factory=dict)


# ── Extraction Models ──────────────────────────────────────────────

class OutcomeData(BaseModel):
    """Extracted outcome data from a single study arm/group."""
    group_label: str                          # e.g. "Treatment", "Control"
    n: int                                    # sample size
    events: Optional[int] = None              # for dichotomous outcomes
    mean: Optional[float] = None              # for continuous outcomes
    sd: Optional[float] = None
    se: Optional[float] = None
    ci_lower: Optional[float] = None
    ci_upper: Optional[float] = None


class StudyData(BaseModel):
    """Extracted data for a single study."""
    study_id: str
    citation: Citation
    outcome_name: str
    metric: EffectMetric
    groups: list[OutcomeData] = []
    covariates: dict[str, Any] = Field(default_factory=dict)
    rob: ROBLevel = ROBLevel.UNCLEAR
    notes: str = ""


class ExtractionResult(BaseModel):
    """Aggregated extraction output."""
    studies: list[StudyData] = []
    n_extracted: int = 0
    n_failed: int = 0
    failure_reasons: list[str] = []


# ── Analysis Models ────────────────────────────────────────────────

class EffectSize(BaseModel):
    """Computed effect size for a single study."""
    study_id: str
    metric: EffectMetric
    estimate: float                          # log-scale for OR/RR/HR
    se: float
    ci_lower: float
    ci_upper: float
    weight_fixed: float = 0.0
    weight_random: float = 0.0
    covariate: dict[str, Any] = Field(default_factory=dict)


class MetaResult(BaseModel):
    """Complete meta-analysis result."""
    metric: EffectMetric
    model: MetaModel
    method: REMethod
    k: int                                   # number of studies
    pooled_estimate: float
    pooled_se: float
    pooled_ci_lower: float
    pooled_ci_upper: float
    z_value: float
    p_value: float
    # Heterogeneity
    q_statistic: float = 0.0
    q_df: int = 0
    q_pvalue: float = 1.0
    i_squared: float = 0.0
    i_squared_ci: tuple[float, float] = (0.0, 0.0)
    tau_squared: float = 0.0
    tau: float = 0.0
    h_squared: float = 1.0
    prediction_interval: tuple[float, float] = (0.0, 0.0)
    # Individual studies
    effect_sizes: list[EffectSize] = []
    # Bias
    egger_intercept: float = 0.0
    egger_pvalue: float = 1.0
    begg_pvalue: float = 1.0
    trim_fill_k0: int = 0
    trim_fill_adjusted: Optional[float] = None
    # Sensitivity
    leave_one_out: list[dict[str, Any]] = []
    cumulative_estimates: list[dict[str, Any]] = []


class SubgroupResult(BaseModel):
    """Subgroup meta-analysis result."""
    subgroup_name: str
    levels: list[str]
    per_level: list[MetaResult] = []
    q_between: float = 0.0
    q_between_df: int = 0
    q_between_pvalue: float = 1.0
    tau_squared_within: float = 0.0


# ── PRISMA Models ──────────────────────────────────────────────────

class PRISMARecord(BaseModel):
    """PRISMA 2020 flow diagram record."""
    n_identified: int = 0
    n_after_dedup: int = 0
    n_screened: int = 0
    n_excluded_title_abstract: int = 0
    n_sought_fulltext: int = 0
    n_not_retrieved: int = 0
    n_assessed_fulltext: int = 0
    n_excluded_fulltext: int = 0
    n_included: int = 0
    reasons_fulltext_exclusion: dict[str, int] = Field(default_factory=dict)


class PipelineResult(BaseModel):
    """Complete pipeline output."""
    config_path: str = ""
    search: Optional[SearchResult] = None
    screening: Optional[ScreeningResult] = None
    extraction: Optional[ExtractionResult] = None
    meta: Optional[MetaResult] = None
    subgroup: Optional[SubgroupResult] = None
    prisma: PRISMARecord = Field(default_factory=PRISMARecord)
    output_dir: str = "output"

    @field_validator("meta", mode="before")
    @classmethod
    def noop(cls, v: Any) -> Any:
        return v
