"""Load the Server Machine Dataset (SMD), a real benchmark, in the same shape as the simulator.

SMD (Su et al., KDD 2019) has 28 server machines with 38 metrics, one row per minute.
For each machine there is a train file (no labels) and a test file with a 0/1 label per row.
There are no timestamps, so rows are numbered instead.

Split used here, so it matches the simulated data:
train file = training part, first half of the test file = tune, second half = test.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from cellpulse.detector.data import Series, Split, scale, split_at

DEFAULT_ROOT = Path("data/omnianomaly/ServerMachineDataset")


def read_matrix(path: Path) -> pd.DataFrame:
    """Read one comma-separated SMD file into a table with columns metric_00 ... metric_37."""
    values = np.loadtxt(path, delimiter=",", ndmin=2)
    columns = [f"metric_{i:02d}" for i in range(values.shape[1])]
    return pd.DataFrame(values, columns=columns)


def load_machine(root: Path, machine: str) -> Split:
    """Read one machine and return its scaled train, tune and test parts."""
    train = read_matrix(root / "train" / f"{machine}.txt")
    test = read_matrix(root / "test" / f"{machine}.txt")
    test_labels = np.loadtxt(root / "test_label" / f"{machine}.txt", ndmin=1).astype(bool)
    if len(test_labels) != len(test):
        raise ValueError(f"{machine}: {len(test)} test rows but {len(test_labels)} labels")
    values = pd.concat([train, test], ignore_index=True)
    labels = pd.Series(np.concatenate([np.zeros(len(train), dtype=bool), test_labels]))
    series = Series(machine, values, labels)
    tune_end = len(train) + len(test) // 2
    return scale(split_at(series, len(train), tune_end))


def machines(root: Path) -> list[str]:
    """Names of all machines in the dataset, e.g. 'machine-1-1'."""
    return sorted(path.stem for path in (root / "train").glob("*.txt"))


def load_smd(root: Path = DEFAULT_ROOT) -> list[Split]:
    """Load every machine in the dataset."""
    names = machines(root)
    if not names:
        raise FileNotFoundError(f"no SMD files found in {root / 'train'}")
    return [load_machine(root, name) for name in names]
