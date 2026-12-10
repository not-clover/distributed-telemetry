"""Deep-learning detector: an autoencoder that learns to rebuild normal windows of time.

Idea: train a small neural network to compress the last `window` minutes of all metrics into
a few numbers and rebuild them. It only ever sees normal data, so it gets good at rebuilding
normal patterns. When something unusual happens, it rebuilds it badly: the reconstruction
error of the newest minute is the anomaly score.
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt
import pandas as pd
import torch
from torch import nn

FloatArray = npt.NDArray[np.float32]


def windows(values: npt.NDArray[np.floating], window: int) -> FloatArray:
    """One flattened window per row, ending at that row: rows t-window+1 .. t.

    The first rows don't have enough history, so the first row is repeated in front.
    Only past and current rows are used, never future ones.
    """
    padded = np.concatenate([np.repeat(values[:1], window - 1, axis=0), values])
    stacked = np.lib.stride_tricks.sliding_window_view(padded, window, axis=0)
    # stacked has shape (rows, metrics, window); make it (rows, window * metrics)
    flat = stacked.transpose(0, 2, 1).reshape(len(values), -1)
    return flat.astype(np.float32)


class Autoencoder(nn.Module):
    """Dense autoencoder: input -> 64 -> bottleneck -> 64 -> input."""

    def __init__(self, n_inputs: int, bottleneck: int) -> None:
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(n_inputs, 64), nn.ReLU(), nn.Linear(64, bottleneck), nn.ReLU()
        )
        self.decoder = nn.Sequential(nn.Linear(bottleneck, 64), nn.ReLU(), nn.Linear(64, n_inputs))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        result: torch.Tensor = self.decoder(self.encoder(x))
        return result


class AutoencoderDetector:
    """Scores each time step by how badly the autoencoder rebuilds its newest minute."""

    name = "autoencoder"

    def __init__(
        self,
        window: int = 30,
        bottleneck: int = 16,
        epochs: int = 10,
        batch_size: int = 256,
        learning_rate: float = 1e-3,
        seed: int = 0,
    ) -> None:
        self.window = window
        self.bottleneck = bottleneck
        self.epochs = epochs
        self.batch_size = batch_size
        self.learning_rate = learning_rate
        self.seed = seed
        self.columns: list[str] = []
        self.model: Autoencoder | None = None

    def fit(self, train: pd.DataFrame) -> None:
        """Train the network to rebuild windows of normal training data."""
        torch.set_num_threads(1)  # several threads add up numbers in a different order each run
        torch.manual_seed(self.seed)
        generator = torch.Generator().manual_seed(self.seed)
        self.columns = list(train.columns)
        x = torch.from_numpy(windows(train.to_numpy(), self.window))
        self.model = Autoencoder(x.shape[1], self.bottleneck)
        optimiser = torch.optim.Adam(self.model.parameters(), lr=self.learning_rate)
        loss_fn = nn.MSELoss()
        self.model.train()
        for _ in range(self.epochs):
            order = torch.randperm(len(x), generator=generator)
            for start in range(0, len(x), self.batch_size):
                batch = x[order[start : start + self.batch_size]]
                optimiser.zero_grad()
                loss = loss_fn(self.model(batch), batch)
                loss.backward()
                optimiser.step()

    def score(self, values: pd.DataFrame) -> pd.Series[float]:
        if self.model is None:
            raise RuntimeError("call fit() before score()")
        if list(values.columns) != self.columns:
            raise ValueError("score() got different metrics than fit()")
        torch.set_num_threads(1)
        x = torch.from_numpy(windows(values.to_numpy(), self.window))
        self.model.eval()
        with torch.no_grad():
            rebuilt = self.model(x)
        n_metrics = len(self.columns)
        newest_error = (rebuilt[:, -n_metrics:] - x[:, -n_metrics:]) ** 2
        return pd.Series(newest_error.mean(dim=1).numpy(), index=values.index, dtype="float64")
