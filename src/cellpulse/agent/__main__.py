"""Entry point for cellpulse-agent.

Replays one site of the simulator and streams it to the collector over gRPC:
one KpiBatch per simulated minute, sent once per real second.
"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from collections.abc import Iterator

import grpc
import pandas as pd

from cellpulse import __version__
from cellpulse.kpi_names import KPI_NAMES
from cellpulse.simulator.dataset import simulate
from cellpulse.simulator.faults import SLEEPING_CELL, Fault
from cellpulse.v1 import telemetry_pb2, telemetry_pb2_grpc

log = logging.getLogger("cellpulse.agent")

REPLAY_START = pd.Timestamp("2026-01-19 10:00", tz="UTC")  # day 15, 10:00: daytime traffic
FAULT_AFTER = pd.Timedelta(minutes=150)  # demo fault starts 2.5 minutes into the replay
FAULT_LENGTH = pd.Timedelta(minutes=60)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cellpulse-agent", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--site", default="site-a", help="which site's cells to send")
    parser.add_argument("--target", default="localhost:50051", help="collector address")
    parser.add_argument("--speed", type=float, default=1.0, help="simulated minutes per second")
    parser.add_argument("--fault-cell", help="inject a sleeping cell, e.g. site-b/cell-002")
    return parser


def make_batch(minute: pd.DataFrame, site: str, sequence: int) -> telemetry_pb2.KpiBatch:
    """Turn the rows of one minute (one row per cell) into a KpiBatch message."""
    batch = telemetry_pb2.KpiBatch(site_id=site, sequence=sequence)
    batch.sent_at.GetCurrentTime()
    for row in minute.to_dict("records"):
        sample = batch.samples.add(cell_id=row["cell_id"])
        sample.observed_at.FromDatetime(row["observed_at"].to_pydatetime())
        for name in KPI_NAMES:
            setattr(sample, name, row[name])
    return batch


def batches(df: pd.DataFrame, site: str, speed: float) -> Iterator[telemetry_pb2.KpiBatch]:
    """Yield one batch per minute for one site, starting at REPLAY_START, paced by speed."""
    mine = df[df["cell_id"].str.startswith(f"{site}/") & (df["observed_at"] >= REPLAY_START)]
    for sequence, (_, minute) in enumerate(mine.groupby("observed_at"), start=1):
        yield make_batch(minute, site, sequence)
        time.sleep(1 / speed)


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    faults = []
    if args.fault_cell:
        start = REPLAY_START + FAULT_AFTER
        faults = [Fault(SLEEPING_CELL, args.fault_cell, start, start + FAULT_LENGTH, 0.9)]
    df = simulate(n_days=16, interval_s=60, seed=42, faults=faults)
    with grpc.insecure_channel(args.target) as channel:
        grpc.channel_ready_future(channel).result(timeout=60)  # wait for the collector
        log.info("streaming %s to %s (faults: %s)", args.site, args.target, faults)
        stub = telemetry_pb2_grpc.TelemetryServiceStub(channel)
        summary = stub.StreamKpis(batches(df, args.site, args.speed))
        log.info("done: collector received %d batches", summary.batches_received)
    return 0


if __name__ == "__main__":
    sys.exit(main())
