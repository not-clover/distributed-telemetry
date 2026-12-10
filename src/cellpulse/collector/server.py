"""gRPC collector: receives KPI streams, scores every cell live, exposes it all to Prometheus."""

from __future__ import annotations

import logging
import time
from collections import deque
from collections.abc import Iterator
from concurrent import futures

import grpc
import pandas as pd
from prometheus_client import CollectorRegistry, Counter, Gauge

from cellpulse import __version__
from cellpulse.detector.zscore import RollingZScore
from cellpulse.kpi_names import KPI_NAMES
from cellpulse.v1 import telemetry_pb2, telemetry_pb2_grpc

log = logging.getLogger("cellpulse.collector")

WINDOW = 60  # minutes of history per cell, same as the offline evaluation
DEFAULT_THRESHOLD = 6.5  # from `python -m cellpulse.collector.calibrate` (highest normal score)


def live_detector() -> RollingZScore:
    """The detector the collector uses: scores only once a full window of history exists."""
    detector = RollingZScore(window=WINDOW, min_periods=WINDOW)
    detector.fit(pd.DataFrame(columns=list(KPI_NAMES)))
    return detector


class CellScorer:
    """Keeps the last WINDOW minutes of one cell and scores each new minute against them."""

    def __init__(self) -> None:
        self.history: deque[dict[str, float]] = deque(maxlen=WINDOW + 1)
        self.detector = live_detector()

    def add(self, values: dict[str, float]) -> float:
        """Add the newest minute and return its rolling z-score."""
        self.history.append(values)
        table = pd.DataFrame(list(self.history), columns=list(KPI_NAMES))
        return float(self.detector.score(table).iloc[-1])


class Metrics:
    """What Prometheus can read: latest KPIs, anomaly score and alarm per cell, batch count."""

    def __init__(self, registry: CollectorRegistry) -> None:
        self.kpis = {
            name: Gauge(f"cellpulse_{name}", f"Latest {name}", ["cell"], registry=registry)
            for name in KPI_NAMES
        }
        self.score = Gauge(
            "cellpulse_anomaly_score",
            "Rolling z-score of the latest minute",
            ["cell"],
            registry=registry,
        )
        self.alarm = Gauge(
            "cellpulse_anomaly",
            "1 if the score is above the threshold",
            ["cell"],
            registry=registry,
        )
        self.batches = Counter(
            "cellpulse_batches_received",
            "KpiBatch messages received",
            ["site"],
            registry=registry,
        )


class TelemetryServicer(telemetry_pb2_grpc.TelemetryServiceServicer):
    """Implements the two RPCs of telemetry.proto."""

    def __init__(self, metrics: Metrics, threshold: float) -> None:
        self.metrics = metrics
        self.threshold = threshold
        self.scorers: dict[str, CellScorer] = {}
        self.started = time.monotonic()

    def StreamKpis(  # noqa: N802 (name is fixed by the proto)
        self, request_iterator: Iterator[telemetry_pb2.KpiBatch], context: grpc.ServicerContext
    ) -> telemetry_pb2.StreamSummary:
        n_batches = n_samples = 0
        for batch in request_iterator:
            for sample in batch.samples:
                self.record(sample)
            self.metrics.batches.labels(site=batch.site_id).inc()
            n_batches += 1
            n_samples += len(batch.samples)
        return telemetry_pb2.StreamSummary(batches_received=n_batches, samples_received=n_samples)

    def record(self, sample: telemetry_pb2.CellKpi) -> None:
        """Publish one cell's KPIs and its anomaly score."""
        cell = sample.cell_id
        values = {name: float(getattr(sample, name)) for name in KPI_NAMES}
        for name, value in values.items():
            self.metrics.kpis[name].labels(cell=cell).set(value)
        score = self.scorers.setdefault(cell, CellScorer()).add(values)
        self.metrics.score.labels(cell=cell).set(score)
        self.metrics.alarm.labels(cell=cell).set(int(score > self.threshold))
        if score > self.threshold:
            log.warning("ANOMALY %s (score %.1f)", cell, score)

    def Health(  # noqa: N802
        self, request: telemetry_pb2.HealthRequest, context: grpc.ServicerContext
    ) -> telemetry_pb2.HealthResponse:
        uptime = int(time.monotonic() - self.started)
        return telemetry_pb2.HealthResponse(version=__version__, uptime_seconds=uptime)


def make_server(servicer: TelemetryServicer, port: int) -> tuple[grpc.Server, int]:
    """Create a gRPC server (not started yet). Port 0 picks a free port; returns (server, port)."""
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=8))
    telemetry_pb2_grpc.add_TelemetryServiceServicer_to_server(servicer, server)
    port = server.add_insecure_port(f"[::]:{port}")
    return server, port
