"""Test riêng cho PSI drift (B2)."""

import math

import pytest

from lab.drift import drift_level, psi


def test_psi_identical_is_zero():
    e = {"a": 0.5, "b": 0.5}
    assert psi(e, e) == pytest.approx(0.0, abs=1e-12)


def test_psi_missing_key_uses_epsilon():
    e = {"a": 0.9, "b": 0.1}
    a = {"a": 1.0}
    expected = (1.0 - 0.9) * math.log(1.0 / 0.9) + (1e-4 - 0.1) * math.log(1e-4 / 0.1)
    assert psi(e, a) == pytest.approx(expected, abs=1e-12)


def test_psi_symmetric_in_value_for_swapped_distributions():
    e = {"a": 0.8, "b": 0.2}
    a = {"a": 0.3, "b": 0.7}
    assert psi(e, a) == pytest.approx(psi(a, e), abs=1e-12)


def test_psi_detects_big_shift():
    e = {"a": 0.9, "b": 0.1}
    a = {"a": 0.2, "b": 0.8}
    assert psi(e, a) > 0.2


def test_drift_level_boundaries():
    assert drift_level(0.099) == "stable"
    assert drift_level(0.1) == "watch"
    assert drift_level(0.2) == "watch"
    assert drift_level(0.2001) == "drift"
