"""The eight KPI names, in the same order as the fields of CellKpi in telemetry.proto.

Agent, collector and detector all use this list, so a KPI is named the same everywhere:
dataset column = proto field = Prometheus metric "cellpulse_<name>".
"""

from __future__ import annotations

KPI_NAMES = (
    "dl_throughput_mbps",
    "ul_throughput_mbps",
    "prb_utilisation_pct",
    "latency_ms",
    "active_ues",
    "call_drop_rate_pct",
    "rrc_success_rate_pct",
    "sinr_db",
)
