"""Tests for effect size calculations."""

import math

import pytest

from meta_agent.analysis.effects import (
    calc_md,
    calc_or,
    calc_proportion,
    calc_rd,
    calc_rr,
    calc_smd,
    compute_effect,
    se_from_ci,
)
from meta_agent.utils.models import EffectMetric, OutcomeData


class TestOddsRatio:
    def test_basic_or(self):
        """OR for 45/150 vs 23/150."""
        log_or, se, or_val, ci_l, ci_u = calc_or(45, 150, 23, 150)
        assert or_val > 1.0
        assert ci_l > 0
        assert ci_u > ci_l

    def test_zero_events_haldane(self):
        """Zero events in one arm: Haldane correction should work."""
        log_or, se, or_val, ci_l, ci_u = calc_or(0, 100, 10, 100)
        assert se > 0
        assert not math.isnan(log_or)
        assert ci_l > 0

    def test_null_effect(self):
        """Equal proportions → OR ≈ 1."""
        log_or, se, or_val, ci_l, ci_u = calc_or(50, 100, 50, 100)
        assert abs(or_val - 1.0) < 0.1


class TestRiskRatio:
    def test_basic_rr(self):
        log_rr, se, rr, ci_l, ci_u = calc_rr(45, 150, 23, 150)
        assert rr > 1.0
        assert ci_l > 0

    def test_zero_events(self):
        log_rr, se, rr, ci_l, ci_u = calc_rr(0, 100, 20, 100)
        assert rr < 1.0
        assert se > 0


class TestRiskDifference:
    def test_basic_rd(self):
        rd, se, _, ci_l, ci_u = calc_rd(45, 150, 23, 150)
        assert rd > 0
        assert -1.0 <= ci_l <= 1.0
        assert -1.0 <= ci_u <= 1.0


class TestSMD:
    def test_cohens_d(self):
        d, se, _, ci_l, ci_u = calc_smd(10, 3, 30, 8, 3, 30, method="cohens_d")
        assert d > 0
        assert se > 0

    def test_hedges_g(self):
        g, se, _, ci_l, ci_u = calc_smd(10, 3, 30, 8, 3, 30, method="hedges_g")
        assert g > 0
        # Hedges' g should be slightly smaller than Cohen's d for small samples
        d, _, _, _, _ = calc_smd(10, 3, 30, 8, 3, 30, method="cohens_d")
        assert abs(g) <= abs(d) + 0.01


class TestMeanDifference:
    def test_basic_md(self):
        md, se, _, ci_l, ci_u = calc_md(10, 3, 30, 8, 3, 30)
        assert md == pytest.approx(2.0)
        assert se > 0


class TestProportion:
    def test_logit_proportion(self):
        est, se, p, ci_l, ci_u = calc_proportion(30, 100)
        assert 0 < p < 1
        assert 0 < ci_l < ci_u < 1

    def test_edge_proportion(self):
        """O events should not crash."""
        est, se, p, ci_l, ci_u = calc_proportion(0, 50)
        assert 0 <= p <= 1


class TestComputeEffect:
    def test_or_from_groups(self, sample_outcome_groups):
        eff = compute_effect(EffectMetric.OR, sample_outcome_groups, "test1")
        assert eff is not None
        assert eff.estimate != 0
        assert eff.se > 0

    def test_rr_from_groups(self, sample_outcome_groups):
        eff = compute_effect(EffectMetric.RR, sample_outcome_groups, "test2")
        assert eff is not None

    def test_rd_from_groups(self, sample_outcome_groups):
        eff = compute_effect(EffectMetric.RD, sample_outcome_groups, "test3")
        assert eff is not None

    def test_insufficient_groups(self):
        eff = compute_effect(EffectMetric.OR, [], "empty")
        assert eff is None


class TestConversions:
    def test_se_from_ci(self):
        """SE calculated from CI should be reasonable."""
        se = se_from_ci(0.5, 2.0, is_log=True)
        assert se > 0

    def test_se_from_ci_symmetric(self):
        """Symmetric CI should produce SE consistent with direct calc."""
        se = se_from_ci(0.6, 1.5, is_log=True)
        assert 0.1 < se < 1.0
