"""Tests for the SMD loader, using a tiny fake dataset with the same file layout."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest

from cellpulse.detector.evaluate import main as evaluate
from cellpulse.detector.smd import load_machine, load_smd, machines

TRAIN_ROWS, TEST_ROWS, METRICS = 400, 200, 3


def write_machine(root: Path, name: str, seed: int, n_labels: int = TEST_ROWS) -> None:
    """Write train/test/test_label files like the real SMD (comma-separated, 0/1 labels)."""
    rng = np.random.default_rng(seed)
    for folder in ("train", "test", "test_label"):
        (root / folder).mkdir(parents=True, exist_ok=True)
    np.savetxt(root / "train" / f"{name}.txt", rng.random((TRAIN_ROWS, METRICS)), delimiter=",")
    test = rng.random((TEST_ROWS, METRICS))
    labels = np.zeros(n_labels, dtype=int)
    labels[50:60] = 1
    labels[150:170] = 1
    test[150:170, 0] += 5
    np.savetxt(root / "test" / f"{name}.txt", test, delimiter=",")
    np.savetxt(root / "test_label" / f"{name}.txt", labels, fmt="%d")


@pytest.fixture
def smd_root(tmp_path: Path) -> Path:
    write_machine(tmp_path, "machine-1-1", seed=1)
    write_machine(tmp_path, "machine-1-2", seed=2)
    return tmp_path


def test_finds_all_machines(smd_root: Path) -> None:
    assert machines(smd_root) == ["machine-1-1", "machine-1-2"]
    assert len(load_smd(smd_root)) == 2


def test_train_file_is_train_and_test_file_is_split_in_half(smd_root: Path) -> None:
    split = load_machine(smd_root, "machine-1-1")
    assert len(split.train.values) == TRAIN_ROWS
    assert len(split.tune.values) == TEST_ROWS // 2
    assert len(split.test.values) == TEST_ROWS // 2
    assert split.train.values.shape[1] == METRICS
    assert not split.train.labels.any()
    assert int(split.tune.labels.sum()) == 10
    assert int(split.test.labels.sum()) == 20


def test_scaled_with_training_numbers(smd_root: Path) -> None:
    split = load_machine(smd_root, "machine-1-1")
    assert np.allclose(split.train.values.mean(), 0, atol=1e-9)
    assert np.allclose(split.train.values.std(), 1)


def test_label_count_must_match_test_rows(tmp_path: Path) -> None:
    write_machine(tmp_path, "machine-9-9", seed=3, n_labels=TEST_ROWS - 1)
    with pytest.raises(ValueError, match="labels"):
        load_machine(tmp_path, "machine-9-9")


def test_missing_dataset_gives_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="no SMD files"):
        load_smd(tmp_path)


def test_evaluate_on_smd_skips_clock_detectors(smd_root: Path, tmp_path: Path) -> None:
    out = tmp_path / "smd.md"
    assert evaluate(["--dataset", "smd", "--smd-root", str(smd_root), "--out", str(out)]) == 0
    table = out.read_text()
    assert "| rolling_zscore |" in table
    assert "| isolation_forest |" in table
    assert "isolation_forest_time" not in table
    assert "| - | - |" in table
