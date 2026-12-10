"""Tests for the collector: a real gRPC server inside the test, fed by a real client stream."""

from __future__ import annotations

from collections.abc import Iterator

import grpc
import numpy as np
import pytest
from prometheus_client import CollectorRegistry

from cellpulse.collector.server import CellScorer, Metrics, TelemetryServicer, make_server
from cellpulse.kpi_names import KPI_NAMES
from cellpulse.v1 import telemetry_pb2, telemetry_pb2_grpc

CELL = "site-a/cell-001"


def batch(sequence: int, users: float) -> telemetry_pb2.KpiBatch:
    message = telemetry_pb2.KpiBatch(site_id="site-a", sequence=sequence)
    rng = np.random.default_rng(sequence)
    sample = message.samples.add(cell_id=CELL, active_ues=int(users))
    for name in KPI_NAMES:
        if name != "active_ues":
            setattr(sample, name, 50 + rng.normal(0, 1))
    return message


@pytest.fixture
def collector() -> Iterator[tuple[telemetry_pb2_grpc.TelemetryServiceStub, CollectorRegistry]]:
    registry = CollectorRegistry()
    server, port = make_server(TelemetryServicer(Metrics(registry), threshold=8), port=0)
    server.start()
    with grpc.insecure_channel(f"localhost:{port}") as channel:
        yield telemetry_pb2_grpc.TelemetryServiceStub(channel), registry
    server.stop(grace=None)


def test_scorer_flags_a_sudden_drop() -> None:
    scorer = CellScorer()
    rng = np.random.default_rng(0)
    scores = [scorer.add({n: 50 + rng.normal(0, 1) for n in KPI_NAMES}) for _ in range(70)]
    assert max(scores) < 8
    assert scorer.add({n: 5.0 for n in KPI_NAMES}) > 8


def test_stream_publishes_kpis_and_counts_batches(
    collector: tuple[telemetry_pb2_grpc.TelemetryServiceStub, CollectorRegistry],
) -> None:
    stub, registry = collector
    summary = stub.StreamKpis(iter([batch(1, users=50), batch(2, users=48)]))
    assert (summary.batches_received, summary.samples_received) == (2, 2)
    assert registry.get_sample_value("cellpulse_active_ues", {"cell": CELL}) == 48
    assert registry.get_sample_value("cellpulse_batches_received_total", {"site": "site-a"}) == 2


def test_sleeping_cell_raises_the_alarm(
    collector: tuple[telemetry_pb2_grpc.TelemetryServiceStub, CollectorRegistry],
) -> None:
    stub, registry = collector
    normal = [batch(i, users=50) for i in range(1, 71)]
    stub.StreamKpis(iter(normal))
    assert registry.get_sample_value("cellpulse_anomaly", {"cell": CELL}) == 0
    stub.StreamKpis(iter([batch(71, users=2)]))
    assert registry.get_sample_value("cellpulse_anomaly", {"cell": CELL}) == 1
    assert registry.get_sample_value("cellpulse_anomaly_score", {"cell": CELL}) > 8
