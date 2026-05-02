"""Integration tests for the full pipeline."""

import tempfile
from pathlib import Path

import pytest

from meta_agent.config import PipelineConfig
from meta_agent.utils.models import (
    Author,
    Citation,
    EffectMetric,
    EffectSize,
    ExtractionResult,
    MetaModel,
    OutcomeData,
    PRISMARecord,
    REMethod,
    ScreeningEntry,
    ScreeningDecision,
    ScreeningResult,
    SourceDB,
    StudyData,
)


class TestPipelineConfig:
    def test_default_config(self):
        cfg = PipelineConfig()
        assert cfg.analysis.model == MetaModel.RANDOM
        assert cfg.analysis.method == REMethod.DL
        assert cfg.search.databases == [SourceDB.PUBMED]

    def test_roundtrip_yaml(self):
        cfg = PipelineConfig()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.yaml"
            cfg.to_yaml(path)
            loaded = PipelineConfig.from_yaml(path)
            assert loaded.analysis.model == cfg.analysis.model
            assert loaded.analysis.method == cfg.analysis.method

    def test_default_config_has_required_sections(self):
        cfg = PipelineConfig()
        assert cfg.search is not None
        assert cfg.screening is not None
        assert cfg.extraction is not None
        assert cfg.analysis is not None
        assert cfg.plot is not None
        assert cfg.report is not None


class TestPRISMAModel:
    def test_default_record(self):
        record = PRISMARecord()
        assert record.n_identified == 0
        assert record.n_included == 0

    def test_partial_record(self):
        record = PRISMARecord(
            n_identified=500,
            n_after_dedup=320,
            n_screened=320,
            n_excluded_title_abstract=280,
            n_sought_fulltext=40,
            n_included=15,
        )
        serialized = record.model_dump_json()
        assert "500" in serialized


class TestEndToEndMetaAnalysis:
    """Simulate a complete meta-analysis pipeline with synthetic data."""

    def test_synthetic_meta_analysis(self):
        """Run meta-analysis on synthetic trial data."""
        from meta_agent.analysis.effects import batch_compute_effects
        from meta_agent.analysis.meta import run_meta_analysis, random_effects
        from meta_agent.config import AnalysisConfig, PlotConfig

        # Build synthetic studies (OR meta-analysis)
        studies = [
            StudyData(
                study_id=f"Study_{i}",
                citation=Citation(
                    source_db=SourceDB.PUBMED,
                    source_id=str(i),
                    title=f"Trial {i}",
                    year=2020 + i // 3,
                ),
                outcome_name="response rate",
                metric=EffectMetric.OR,
                groups=[
                    OutcomeData(group_label="Treatment", n=100 + i * 10, events=40 + i),
                    OutcomeData(group_label="Control", n=100 + i * 10, events=25 - i // 2),
                ],
            )
            for i in range(8)
        ]

        extraction = ExtractionResult(studies=studies, n_extracted=len(studies))

        analysis_cfg = AnalysisConfig(
            model=MetaModel.RANDOM,
            method=REMethod.DL,
            metric=EffectMetric.OR,
            run_leave_one_out=True,
            run_egger=True,
            run_begg=True,
            run_trim_fill=True,
            prediction_interval=True,
        )

        plot_cfg = PlotConfig()

        with tempfile.TemporaryDirectory() as tmp:
            result = run_meta_analysis(extraction, analysis_cfg, plot_cfg, output_dir=tmp)

            assert result.k == 8
            assert result.i_squared >= 0
            assert result.pooled_se > 0
            assert len(result.leave_one_out) == 8


class TestConfigValidation:
    def test_invalid_config_path(self):
        with pytest.raises(FileNotFoundError):
            PipelineConfig.from_yaml("nonexistent.yaml")

    def test_default_create(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "default.yaml"
            from meta_agent.config import create_default_config
            cfg = create_default_config(path)
            assert path.exists()
            assert cfg.search.databases == [SourceDB.PUBMED]
