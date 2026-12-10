"""Compare detectors fairly: same data, same tuning rule, event-level metrics.

For every detector and every series (cell or machine):
1. fit on the training part (normal data only),
2. choose the detector's setting and the alarm threshold (a quantile of its own training
   scores) on the tune part, by best event-level F1 - the same rule for every detector,
3. report on the test part, which is never used for any choice.

Simulated data is evaluated over several seeds (a new world and new faults each time);
the table shows the mean and spread over seeds.
"""

from __future__ import annotations

import argparse
import statistics
import sys
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd

from cellpulse.detector.autoencoder import AutoencoderDetector
from cellpulse.detector.base import Detector
from cellpulse.detector.data import Split, prepare, series_from_frames
from cellpulse.detector.iforest import IsolationForestDetector
from cellpulse.detector.smd import DEFAULT_ROOT, load_smd
from cellpulse.detector.zscore import RollingZScore
from cellpulse.simulator.dataset import cell_ids, simulate, time_axis
from cellpulse.simulator.faults import ground_truth_table, random_faults

BoolArray = npt.NDArray[np.bool_]
FloatArray = npt.NDArray[np.floating[Any]]

STEPS_PER_DAY = 24 * 60  # both datasets have one reading per minute
QUANTILES = (0.99, 0.995, 0.999, 0.9995, 0.9999)
NIGHT_START, NIGHT_END = 23, 7  # faults starting 23:00-06:59 count as night faults
FIRST_SEED = 42

# For each detector: the settings to try. The best one is chosen on the tune part.
Settings = dict[str, Callable[[], Detector]]
DETECTORS: dict[str, Settings] = {
    "rolling_zscore": {f"window={w}": partial(RollingZScore, window=w) for w in (15, 30, 60, 120)},
    "isolation_forest": {"default": partial(IsolationForestDetector, time_features=False)},
    "isolation_forest_time": {"default": partial(IsolationForestDetector, time_features=True)},
    "autoencoder": {"default": AutoencoderDetector},
}
NEEDS_CLOCK = {"isolation_forest_time"}  # SMD has no timestamps, so these are skipped there


def events(flags: BoolArray) -> list[tuple[int, int]]:
    """Group consecutive True steps into events: (first position, position after the last)."""
    edges = np.diff(np.concatenate([[0], flags.astype(np.int8), [0]]))
    starts = np.flatnonzero(edges == 1).tolist()
    ends = np.flatnonzero(edges == -1).tolist()
    return list(zip(starts, ends, strict=True))


@dataclass
class Counts:
    """Event-level tallies, added up over all series."""

    faults: int = 0
    detected: int = 0
    night_faults: int = 0
    night_detected: int = 0
    alarms: int = 0
    true_alarms: int = 0
    days: float = 0.0
    delays: list[int] = field(default_factory=list)
    has_clock: bool = True

    def add(
        self, alarms: BoolArray, labels: BoolArray, times: pd.DatetimeIndex | None = None
    ) -> None:
        """Compare one series' alarms with its true labels. times=None: no day/night split."""
        if times is None:
            self.has_clock = False
        for start, end in events(labels):
            hits = np.flatnonzero(alarms[start:end])
            hour = times[start].hour if times is not None else 12
            is_night = hour >= NIGHT_START or hour < NIGHT_END
            self.faults += 1
            self.night_faults += is_night
            if len(hits) > 0:
                self.detected += 1
                self.night_detected += is_night
                self.delays.append(int(hits[0]))
        for start, end in events(alarms):
            self.alarms += 1
            self.true_alarms += bool(labels[start:end].any())
        self.days += len(labels) / STEPS_PER_DAY

    @property
    def recall(self) -> float:
        return self.detected / self.faults if self.faults else 0.0

    @property
    def precision(self) -> float:
        return self.true_alarms / self.alarms if self.alarms else 0.0

    @property
    def f1(self) -> float:
        total = self.precision + self.recall
        return 2 * self.precision * self.recall / total if total else 0.0

    @property
    def false_alarms_per_day(self) -> float:
        return (self.alarms - self.true_alarms) / self.days if self.days else 0.0


@dataclass(frozen=True)
class Scored:
    """One series after scoring: scores for each part, plus what the test needs."""

    train: FloatArray
    tune: FloatArray
    test: FloatArray
    split: Split


def score_series(make: Callable[[], Detector], split: Split) -> Scored:
    """Fit a fresh detector on the training part and score all three parts."""
    detector = make()
    detector.fit(split.train.values)
    return Scored(
        train=detector.score(split.train.values).to_numpy(),
        tune=detector.score(split.tune.values).to_numpy(),
        test=detector.score(split.test.values).to_numpy(),
        split=split,
    )


def count(scored: Sequence[Scored], quantile: float, part: str) -> Counts:
    """Turn scores into alarms with each series' own threshold and tally the events."""
    counts = Counts()
    for s in scored:
        threshold = np.quantile(s.train, quantile)
        scores = s.tune if part == "tune" else s.test
        labels = s.split.tune.labels if part == "tune" else s.split.test.labels
        index = labels.index
        times = index if isinstance(index, pd.DatetimeIndex) else None
        counts.add(scores > threshold, labels.to_numpy(), times)
    return counts


@dataclass(frozen=True)
class Result:
    """One evaluation run: what was chosen on the tune part, and the test-part tallies."""

    detector: str
    setting: str
    quantile: float
    test: Counts


def evaluate(
    name: str,
    settings: Settings,
    splits: Sequence[Split],
    quantiles: Sequence[float] = QUANTILES,
) -> Result:
    """Choose setting and threshold quantile on the tune part, then report on the test part."""
    best: tuple[float, str, float, list[Scored]] | None = None
    for setting, make in settings.items():
        scored = [score_series(make, split) for split in splits]
        for quantile in quantiles:
            f1 = count(scored, quantile, "tune").f1
            if best is None or f1 > best[0]:
                best = (f1, setting, quantile, scored)
    if best is None:
        raise ValueError("no settings or quantiles to try")
    _, setting, quantile, scored = best
    return Result(name, setting, quantile, count(scored, quantile, "test"))


def _mean_sd(values: list[float]) -> str:
    """'0.48' for one run, '0.48 ± 0.05' (mean ± standard deviation) for several."""
    if len(values) == 1:
        return f"{values[0]:.2f}"
    return f"{statistics.mean(values):.2f} ± {statistics.stdev(values):.2f}"


def _most_common(values: list[str]) -> str:
    """'window=60' if every run chose it, else 'window=60 (3/5)'."""
    value, n = Counter(values).most_common(1)[0]
    return value if n == len(values) else f"{value} ({n}/{len(values)})"


def summary_row(runs: Sequence[Result]) -> dict[str, str]:
    """One table row for one detector, summarising one or more runs (seeds)."""
    total = Counts(has_clock=all(r.test.has_clock for r in runs))
    for r in runs:
        total.faults += r.test.faults
        total.detected += r.test.detected
        total.night_faults += r.test.night_faults
        total.night_detected += r.test.night_detected
        total.delays += r.test.delays
    day = f"{total.detected - total.night_detected}/{total.faults - total.night_faults}"
    return {
        "Detector": runs[0].detector,
        "Setting": _most_common([r.setting for r in runs]),
        "Threshold (train quantile)": _most_common([f"{r.quantile:g}" for r in runs]),
        "Faults caught": f"{total.detected}/{total.faults}",
        "Day": day if total.has_clock else "-",
        "Night": f"{total.night_detected}/{total.night_faults}" if total.has_clock else "-",
        "Precision": _mean_sd([r.test.precision for r in runs]),
        "Recall": _mean_sd([r.test.recall for r in runs]),
        "F1": _mean_sd([r.test.f1 for r in runs]),
        "False alarms / series / day": _mean_sd([r.test.false_alarms_per_day for r in runs]),
        "Median delay (min)": f"{np.median(total.delays):.0f}" if total.delays else "-",
    }


def markdown_table(rows: Sequence[dict[str, str]]) -> str:
    header = list(rows[0])
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(row[h] for h in header) + " |" for row in rows]
    return "\n".join(lines) + "\n"


def simulated_splits(seed: int, days: int, n_faults: int) -> list[Split]:
    """Simulate a fresh dataset with random faults for one seed; one prepared split per cell."""
    faults = random_faults(n_faults, cell_ids(), time_axis(days, 60), seed)
    df = simulate(n_days=days, interval_s=60, seed=seed, faults=faults)
    return [prepare(series) for series in series_from_frames(df, ground_truth_table(faults))]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cellpulse-evaluate", description=__doc__)
    parser.add_argument("--dataset", choices=["simulated", "smd"], default="simulated")
    parser.add_argument("--seeds", type=int, default=5, help="simulated: datasets to average")
    parser.add_argument("--days", type=int, default=28, help="simulated: days per dataset")
    parser.add_argument("--faults", type=int, default=30, help="simulated: faults per dataset")
    parser.add_argument("--smd-root", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--out", type=Path, help="default: results/<dataset>.md")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.dataset == "smd":
        runs = [load_smd(args.smd_root)]
        names = [name for name in DETECTORS if name not in NEEDS_CLOCK]
    else:
        seeds = range(FIRST_SEED, FIRST_SEED + args.seeds)
        runs = [simulated_splits(seed, args.days, args.faults) for seed in seeds]
        names = list(DETECTORS)
    rows = [summary_row([evaluate(n, DETECTORS[n], splits) for splits in runs]) for n in names]
    table = markdown_table(rows)
    out = args.out or Path(f"results/{args.dataset}.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(table)
    print(table)
    return 0


if __name__ == "__main__":
    sys.exit(main())
