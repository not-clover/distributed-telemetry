"""Tests for the agent: simulated rows become correct KpiBatch messages."""

from __future__ import annotations

import pandas as pd
import pytest

from cellpulse.agent.__main__ import REPLAY_START, batches, make_batch
from cellpulse.kpi_names import KPI_NAMES
from cellpulse.simulator.dataset import simulate


@pytest.fixture(scope="module")
def df() -> pd.DataFrame:
    return simulate(n_days=16, interval_s=60, seed=1)


def test_batch_holds_every_cell_and_value(df: pd.DataFrame) -> None:
    minute = df[(df["observed_at"] == REPLAY_START) & df["cell_id"].str.startswith("site-c/")]
    batch = make_batch(minute, "site-c", sequence=7)
    assert (batch.site_id, batch.sequence, len(batch.samples)) == ("site-c", 7, 4)
    sample = batch.samples[0]
    row = minute[minute["cell_id"] == sample.cell_id].iloc[0]
    assert sample.observed_at.ToDatetime(tzinfo=REPLAY_START.tzinfo) == REPLAY_START
    for name in KPI_NAMES:
        assert getattr(sample, name) == pytest.approx(row[name])


def test_batches_go_minute_by_minute_for_one_site(df: pd.DataFrame) -> None:
    stream = batches(df, "site-a", speed=1e9)
    first_three = [next(stream) for _ in range(3)]
    assert [b.sequence for b in first_three] == [1, 2, 3]
    assert all(b.site_id == "site-a" and len(b.samples) == 4 for b in first_three)
    times = [b.samples[0].observed_at.ToSeconds() for b in first_three]
    assert times[0] == REPLAY_START.timestamp()
    assert times[1] - times[0] == 60
