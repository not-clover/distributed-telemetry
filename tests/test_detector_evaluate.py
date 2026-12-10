"""Tests for the evaluation: event grouping, metrics, threshold choice and the results file."""

from __future__ import annotations

from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from cellpulse.detector.data import Series, prepare
from cellpulse.detector.evaluate import Counts, Result, evaluate, events, main, summary_row
from cellpulse.detector.zscore import RollingZScore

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


def run(name: str, setting: str, detected: int, alarms: int, true_alarms: int) -> Result:
    counts = Counts(faults=4, detected=detected, alarms=alarms, true_alarms=true_alarms, days=1)
    return Result(name, setting, 0.999, counts)


def test_summary_of_several_seeds_shows_mean_and_spread() -> None:
    runs = [run("z", "window=60", 4, 4, 4), run("z", "window=60", 2, 4, 2)]
    row = summary_row(runs)
    assert row["Faults caught"] == "6/8"
    assert row["Recall"] == "0.75 ± 0.35"
    assert row["Setting"] == "window=60"
    assert summary_row([*runs, run("z", "window=30", 4, 4, 4)])["Setting"] == "window=60 (2/3)"


class Blind:
    """A detector that never sees anything: every score is 0."""

    name = "blind"

    def fit(self, train: pd.DataFrame) -> None:
        pass

    def score(self, values: pd.DataFrame) -> pd.Series[float]:
        return pd.Series(0.0, index=values.index)


def test_setting_is_chosen_on_the_tune_part() -> None:
    """Of two settings, evaluate must pick the one that works on the tune part."""
    times = pd.date_range("2026-01-05", periods=400, freq="min", tz="UTC")
    values = pd.DataFrame({"x": np.sin(np.arange(400) / 5)}, index=times)
    labels = pd.Series(False, index=times)
    labels.iloc[250:260] = True
    labels.iloc[350:360] = True
    values.loc[labels, "x"] += 50
    split = prepare(Series("cell", values, labels), train=0.5, tune=0.25)
    settings = {"blind": Blind, "seeing": partial(RollingZScore, window=10)}
    result = evaluate("z", settings, [split])
    assert result.setting == "seeing"
    assert result.test.detected == 1


def test_main_writes_a_results_table(tmp_path: Path) -> None:
    out = tmp_path / "results.md"
    argv = ["--seeds", "2", "--days", "4", "--faults", "6", "--out", str(out)]
    assert main(argv) == 0
    table = out.read_text()
    for name in ("rolling_zscore", "isolation_forest", "isolation_forest_time", "autoencoder"):
        assert f"| {name} |" in table
    assert " ± " in table
