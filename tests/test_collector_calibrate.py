"""Tests for the live threshold: the default stays above every score on normal data."""

from __future__ import annotations

import pytest

from cellpulse.collector.calibrate import highest_normal_score, main
from cellpulse.collector.server import DEFAULT_THRESHOLD


def test_default_threshold_is_above_every_normal_score() -> None:
    assert highest_normal_score(days=3) < DEFAULT_THRESHOLD


def test_calibrate_prints_the_highest_score(capsys: pytest.CaptureFixture[str]) -> None:
    assert main() == 0
    assert "highest score" in capsys.readouterr().out
