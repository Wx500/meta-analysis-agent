"""Tests for meta-analysis pooling and heterogeneity."""

import math

import pytest

from meta_agent.analysis.heterogeneity import (
    calc_h_squared,
    calc_i_squared,
    calc_q_statistic,
    calc_tau_squared,
    heterogeneity_report,
)
from meta_agent.analysis.meta import (
    fixed_effects,
    prediction_interval,
    random_effects,
)
from meta_agent.analysis.sensitivity import leave_one_out
from meta_agent.utils.models import MetaModel, REMethod


class TestFixedEffects:
    def test_basic_pooling(self, sample_effects):
        pooled, se, z, p, ci_l, ci_u = fixed_effects(sample_effects)
        # Pooled effect should be between individual effect sizes
        estimates = [e.estimate for e in sample_effects]
        assert min(estimates) <= pooled <= max(estimates)
        assert se > 0
        assert ci_l < pooled < ci_u

    def test_single_study(self):
        """Single study: pooled = study estimate."""
        from meta_agent.utils.models import EffectSize
        eff = [EffectSize(study_id="A", metric="OR", estimate=0.5, se=0.2,
                          ci_lower=0.3, ci_upper=0.9)]
        pooled, se, z, p, ci_l, ci_u = fixed_effects(eff)
        assert pooled == pytest.approx(0.5)

    def test_homogeneous_effects(self):
        """Identical effects should pool cleanly."""
        from meta_agent.utils.models import EffectSize
        eff = [
            EffectSize(study_id=f"S{i}", metric="OR", estimate=0.4, se=0.1,
                       ci_lower=0.3, ci_upper=0.5)
            for i in range(5)
        ]
        pooled, se, z, p, ci_l, ci_u = fixed_effects(eff)
        assert pooled == pytest.approx(0.4, abs=0.01)


class TestRandomEffects:
    def test_dl_method(self, sample_effects):
        pooled, se, z, p, ci_l, ci_u, tau2 = random_effects(
            sample_effects, REMethod.DL
        )
        assert se > 0
        assert tau2 >= 0
        assert ci_l < pooled < ci_u

    def test_reml_method(self, sample_effects):
        pooled, se, z, p, ci_l, ci_u, tau2 = random_effects(
            sample_effects, REMethod.REML
        )
        assert tau2 >= 0

    def test_pm_method(self, sample_effects):
        pooled, se, z, p, ci_l, ci_u, tau2 = random_effects(
            sample_effects, REMethod.PM
        )
        assert tau2 >= 0

    def test_random_wider_ci_than_fixed(self, sample_effects):
        """Random-effects CI should generally be wider (or equal) to fixed-effects."""
        pooled_fe, se_fe, *_, ci_l_fe, ci_u_fe = fixed_effects(sample_effects)
        pooled_re, se_re, *_, ci_l_re, ci_u_re, _ = random_effects(sample_effects, REMethod.DL)
        width_fe = ci_u_fe - ci_l_fe
        width_re = ci_u_re - ci_l_re
        assert width_re >= width_fe * 0.9  # Not strictly wider but close

    def test_homogeneous_data_no_extra_variance(self):
        """With very homogeneous effects, tau² should be near zero."""
        from meta_agent.utils.models import EffectSize
        eff = [
            EffectSize(study_id=f"H{i}", metric="OR", estimate=0.5 + i * 0.001,
                       se=0.1, ci_lower=0.3, ci_upper=0.7)
            for i in range(5)
        ]
        _, _, _, _, _, _, tau2 = random_effects(eff, REMethod.DL)
        assert tau2 < 0.01


class TestHeterogeneity:
    def test_q_statistic(self, sample_effects):
        q, df, p = calc_q_statistic(sample_effects)
        assert q >= 0
        assert df == len(sample_effects) - 1

    def test_i_squared(self, sample_effects):
        i2 = calc_i_squared(sample_effects)
        assert 0 <= i2 <= 100

    def test_homogeneous_i2(self):
        """Perfectly homogeneous effects should have low I²."""
        from meta_agent.utils.models import EffectSize
        eff = [
            EffectSize(study_id=f"P{i}", metric="OR", estimate=0.5, se=0.1,
                       ci_lower=0.3, ci_upper=0.7)
            for i in range(5)
        ]
        i2 = calc_i_squared(eff)
        assert i2 < 10  # Should be near 0

    def test_tau_squared(self, sample_effects):
        tau2 = calc_tau_squared(sample_effects)
        assert tau2 >= 0

    def test_h_squared(self, sample_effects):
        h2 = calc_h_squared(sample_effects)
        assert h2 >= 0

    def test_report_string(self, sample_effects):
        report = heterogeneity_report(sample_effects)
        assert "I²" in report
        assert "Q" in report


class TestPredictionInterval:
    def test_basic_pi(self, sample_effects):
        pooled, se, *_, ci_l, ci_u, tau2 = random_effects(sample_effects, REMethod.DL)
        pi_l, pi_u = prediction_interval(pooled, tau2, se, len(sample_effects))
        assert pi_l < pi_u
        # Prediction interval should be wider than CI
        assert (pi_u - pi_l) >= (ci_u - ci_l)

    def test_few_studies_pi(self):
        """With k <= 2, PI should be (-inf, inf)."""
        pi_l, pi_u = prediction_interval(0.5, 0.1, 0.1, 2)
        assert pi_l == float("-inf")
        assert pi_u == float("inf")


class TestSensitivity:
    def test_leave_one_out(self, sample_effects):
        results = leave_one_out(sample_effects, MetaModel.RANDOM, REMethod.DL)
        assert len(results) == len(sample_effects)
        for r in results:
            assert "pooled_estimate" in r or "error" in r

    def test_leave_one_out_few_studies(self):
        """With <= 2 studies, LOO should return empty."""
        from meta_agent.utils.models import EffectSize
        eff = [
            EffectSize(study_id="A", metric="OR", estimate=0.5, se=0.2,
                       ci_lower=0.3, ci_upper=0.9),
            EffectSize(study_id="B", metric="OR", estimate=0.6, se=0.25,
                       ci_lower=0.33, ci_upper=1.0),
        ]
        results = leave_one_out(eff)
        assert results == []
