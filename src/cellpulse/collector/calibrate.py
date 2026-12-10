"""Derive the collector's alarm threshold from normal data.

Runs the collector's own detector (rolling z-score, 60-minute window, raw KPI values) over two
weeks of normal simulated data, with no faults, and prints the highest score of any cell.
A threshold just above it would have raised no false alarm during those two weeks.

Usage: python -m cellpulse.collector.calibrate
"""

from __future__ import annotations

import sys

from cellpulse.collector.server import live_detector
from cellpulse.kpi_names import KPI_NAMES
from cellpulse.simulator.dataset import simulate


def highest_normal_score(days: int = 14, seed: int = 42) -> float:
    """The highest live anomaly score on `days` of normal data (seed 42 = the demo's world)."""
    df = simulate(n_days=days, interval_s=60, seed=seed)
    highest = 0.0
    for _, cell in df.groupby("cell_id"):
        values = cell[list(KPI_NAMES)].astype("float64").reset_index(drop=True)
        highest = max(highest, float(live_detector().score(values).max()))
    return highest


def main() -> int:
    print(f"highest score on 14 days of normal data: {highest_normal_score():.2f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
