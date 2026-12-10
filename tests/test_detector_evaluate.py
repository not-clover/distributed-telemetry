"""Tests for the evaluation: event grouping, metrics, threshold choice and the results file."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from cellpulse.detector.evaluate import QUANTILES, Counts, events, main
from cellpulse.simulator.__main__ import main as simulate

TIMES = pd.date_range("2026-01-05 12:00", periods=10, freq="min", tz="UTC")


def flags(text: str) -> np.ndarray:
    """'..##.' -> [False, False, True, True, False]"""
    return np.array([c == "#" for c in text])


def test_events_groups_consecutive_steps() -> None:
    assert events(flags("..##...#.#")) == [(2, 4), (7, 8), (9, 10)]
    assert events(flags("##........")) == [(0, 2)]
    assert events(flags("..........")) == []


def test_counts_detection_delay_and_false_alarms() -> None:
    labels = flags("..####....")
    alarms = flags("....#...#.")
    counts = Counts()
    counts.add(alarms, labels, TIMES)
    assert (counts.faults, counts.detected) == (1, 1)
    assert counts.delays == [2]
    assert (counts.alarms, counts.true_alarms) == (2, 1)
    assert counts.precision == 0.5
    assert counts.recall == 1.0
    assert counts.f1 == pytest.approx(2 / 3)
    assert counts.false_alarms_per_day == pytest.approx(1 / (10 / 1440))


def test_missed_fault_and_no_alarms() -> None:
    counts = Counts()
    counts.add(flags(".........."), flags("..##......"), TIMES)
    assert (counts.faults, counts.detected) == (1, 0)
    assert (counts.precision, counts.recall, counts.f1) == (0.0, 0.0, 0.0)


def test_night_faults_are_counted_separately() -> None:
    night = pd.date_range("2026-01-05 02:00", periods=10, freq="min", tz="UTC")
    counts = Counts()
    counts.add(flags("...#......"), flags("..##......"), night)
    assert (counts.night_faults, counts.night_detected) == (1, 1)


def test_main_writes_a_results_table(tmp_path: Path) -> None:
    data = tmp_path / "faulty.parquet"
    simulate(["--days", "4", "--seed", "3", "--faults", "6", "--out", str(data)])
    truth = tmp_path / "faulty_ground_truth.csv"
    out = tmp_path / "results.md"
    exit_code = main(["--data", str(data), "--truth", str(truth), "--out", str(out)])
    assert exit_code == 0
    table = out.read_text()
    for name in ("rolling_zscore", "isolation_forest", "isolation_forest_time"):
        assert f"| {name} |" in table
    chosen = [line.split("|")[2].strip() for line in table.splitlines()[2:]]
    assert all(float(q) in QUANTILES for q in chosen)
