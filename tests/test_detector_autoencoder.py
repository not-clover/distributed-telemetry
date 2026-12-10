"""Tests for the autoencoder detector."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from cellpulse.detector.autoencoder import AutoencoderDetector, windows
from cellpulse.detector.base import Detector

STEPS = 600


def wave(seed: int = 0) -> pd.DataFrame:
    """Two smooth repeating metrics with a little noise, one row per minute."""
    rng = np.random.default_rng(seed)
    t = np.arange(STEPS)
    a = np.sin(2 * np.pi * t / 60) + rng.normal(0, 0.05, STEPS)
    b = np.cos(2 * np.pi * t / 60) + rng.normal(0, 0.05, STEPS)
    times = pd.date_range("2026-01-05", periods=STEPS, freq="min", tz="UTC")
    return pd.DataFrame({"a": a, "b": b}, index=times)


def fitted(seed: int = 0) -> AutoencoderDetector:
    detector = AutoencoderDetector(window=10, epochs=30, seed=seed)
    detector.fit(wave())
    return detector


def test_follows_the_detector_protocol() -> None:
    detector: Detector = AutoencoderDetector()
    assert detector.name == "autoencoder"


def test_windows_end_at_each_row_and_never_look_ahead() -> None:
    values = np.arange(10.0).reshape(5, 2)  # rows: [0,1], [2,3], [4,5], [6,7], [8,9]
    result = windows(values, window=3)
    assert result.shape == (5, 6)
    assert result[4].tolist() == [4, 5, 6, 7, 8, 9]  # rows 2, 3, 4
    assert result[0].tolist() == [0, 1, 0, 1, 0, 1]  # first row repeated as history


def test_one_score_per_step() -> None:
    values = wave(seed=1)
    scores = fitted().score(values)
    assert scores.index.equals(values.index)
    assert scores.notna().all()
    assert (scores >= 0).all()


def test_unusual_values_score_higher_than_normal_ones() -> None:
    values = wave(seed=2)
    values.iloc[300:310, 0] += 3
    scores = fitted().score(values)
    assert scores.iloc[300:310].mean() > 5 * scores.iloc[100:290].mean()


def test_same_seed_gives_same_scores() -> None:
    values = wave(seed=3)
    pd.testing.assert_series_equal(fitted(seed=4).score(values), fitted(seed=4).score(values))


def test_score_before_fit_is_an_error() -> None:
    with pytest.raises(RuntimeError, match="fit"):
        AutoencoderDetector().score(wave())


def test_rejects_different_metrics() -> None:
    with pytest.raises(ValueError, match="different metrics"):
        fitted().score(wave()[["b", "a"]])
