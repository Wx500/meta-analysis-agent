"""Shared pytest fixtures for meta-analysis-agent."""

import pytest

from meta_agent.utils.models import (
    Author,
    Citation,
    EffectSize,
    OutcomeData,
    SourceDB,
    StudyData,
)


@pytest.fixture
def sample_citation() -> Citation:
    return Citation(
        source_db=SourceDB.PUBMED,
        source_id="12345678",
        title="Efficacy of Drug X in Advanced Cancer: A Randomized Trial",
        abstract=(
            "We enrolled 300 patients with advanced cancer. Patients were "
            "randomized to Drug X (n=150) or placebo (n=150). The overall "
            "response rate was 45/150 (30%) in the Drug X group vs 23/150 "
            "(15.3%) in the placebo group (OR=2.36, 95% CI 1.35-4.13)."
        ),
        authors=[Author(last_name="Smith", first_name="J")],
        journal="N Engl J Med",
        year=2024,
    )


@pytest.fixture
def sample_outcome_groups() -> list[OutcomeData]:
    return [
        OutcomeData(group_label="Treatment", n=150, events=45),
        OutcomeData(group_label="Control", n=150, events=23),
    ]


@pytest.fixture
def sample_effects() -> list[EffectSize]:
    """10 realistic study effect sizes for meta-analysis testing."""
    return [
        EffectSize(study_id="Alpha_2020", metric="OR", estimate=0.60, se=0.30,
                   ci_lower=0.33, ci_upper=0.98),
        EffectSize(study_id="Beta_2020", metric="OR", estimate=0.45, se=0.25,
                   ci_lower=0.27, ci_upper=0.73),
        EffectSize(study_id="Gamma_2021", metric="OR", estimate=0.85, se=0.35,
                   ci_lower=0.44, ci_upper=1.67),
        EffectSize(study_id="Delta_2021", metric="OR", estimate=0.30, se=0.20,
                   ci_lower=0.20, ci_upper=0.45),
        EffectSize(study_id="Epsilon_2022", metric="OR", estimate=0.70, se=0.40,
                   ci_lower=0.32, ci_upper=1.55),
        EffectSize(study_id="Zeta_2022", metric="OR", estimate=0.55, se=0.22,
                   ci_lower=0.36, ci_upper=0.85),
        EffectSize(study_id="Eta_2023", metric="OR", estimate=0.95, se=0.50,
                   ci_lower=0.36, ci_upper=2.54),
        EffectSize(study_id="Theta_2023", metric="OR", estimate=0.40, se=0.28,
                   ci_lower=0.23, ci_upper=0.69),
        EffectSize(study_id="Iota_2024", metric="OR", estimate=0.65, se=0.32,
                   ci_lower=0.35, ci_upper=1.22),
        EffectSize(study_id="Kappa_2024", metric="OR", estimate=0.50, se=0.18,
                   ci_lower=0.35, ci_upper=0.71),
    ]


@pytest.fixture
def sample_study_data(sample_citation) -> StudyData:
    return StudyData(
        study_id="Smith_2024_12345678",
        citation=sample_citation,
        outcome_name="overall response rate",
        metric="OR",
        groups=[
            OutcomeData(group_label="Drug X", n=150, events=45),
            OutcomeData(group_label="Placebo", n=150, events=23),
        ],
    )
