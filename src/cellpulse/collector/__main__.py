"""Entry point for cellpulse-collector.

Receives KPI streams from agents over gRPC, scores every cell with the rolling z-score as
data arrives, and exposes KPIs, scores and alarms on /metrics for Prometheus.
"""

from __future__ import annotations

import argparse
import logging
import sys

from prometheus_client import REGISTRY, start_http_server

from cellpulse import __version__
from cellpulse.collector.server import (
    DEFAULT_THRESHOLD,
    Metrics,
    TelemetryServicer,
    make_server,
)

log = logging.getLogger("cellpulse.collector")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="cellpulse-collector", description=__doc__)
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("--port", type=int, default=50051, help="gRPC port")
    parser.add_argument("--metrics-port", type=int, default=9100, help="Prometheus /metrics port")
    parser.add_argument(
        "--threshold", type=float, default=DEFAULT_THRESHOLD, help="alarm above this score"
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
    start_http_server(args.metrics_port)
    server, port = make_server(TelemetryServicer(Metrics(REGISTRY), args.threshold), args.port)
    server.start()
    log.info("listening for agents on :%d, metrics on :%d", port, args.metrics_port)
    server.wait_for_termination()
    return 0


if __name__ == "__main__":
    sys.exit(main())
