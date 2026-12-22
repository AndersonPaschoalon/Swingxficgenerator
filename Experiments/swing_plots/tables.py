"""
swing_plots.tables
------------------
Stage 4 (new; not in OpenLiTGen's pipeline): the two kinds of tables of
the Swing paper (SIGCOMM'06, Tables 2 and 3), written as Markdown.

traffic.md     aggregate traffic per source and direction: packets,
               bytes (IP), Mbit/s and packets/s over the capture duration.
               For a source with several runs: mean ± standard deviation.
parameters.md  median and interquartile range (IQR) of the Swing model
               parameters, for every source that lists `specs` (Swing
               parameter files extracted from its captures). The samples
               of all runs of a source are pooled.
"""

import statistics
from pathlib import Path
from typing import List

from .config import DIRECTIONS, ExperimentConfig
from .extract import read_raw_csv

PARAMETERS = [
    ("REQ", "bytes"),
    ("RSP", "bytes"),
    ("numconn", "count"),
    ("interconn", "ms"),
    ("numpairs", "count"),
    ("numrre", "count"),
    ("interRRE", "ms"),
    ("reqthink", "ms"),
]


def _fmt(values: List[float], digits: int) -> str:
    mean = statistics.fmean(values)
    if len(values) == 1:
        return f"{mean:.{digits}f}"
    return f"{mean:.{digits}f} ± {statistics.stdev(values):.{digits}f}"


def traffic_table(experiment: ExperimentConfig) -> str:
    lines = [
        "| Source | Runs | Duration (s) | Dir | Packets | Bytes (IP) | Mbit/s | Packets/s |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for source in experiment.all_sources():
        stats = {d: {"pkts": [], "bytes": [], "mbps": [], "pps": []} for d in DIRECTIONS}
        durations = []
        for run in range(len(source.pcaps)):
            rows = read_raw_csv(experiment.raw_csv_path(source, run))
            duration = max(t for t, _, _ in rows)
            durations.append(duration)
            for d in DIRECTIONS:
                sizes = [s for _, s, dd in rows if dd == d]
                stats[d]["pkts"].append(len(sizes))
                stats[d]["bytes"].append(sum(sizes))
                stats[d]["mbps"].append(sum(sizes) * 8 / duration / 1e6)
                stats[d]["pps"].append(len(sizes) / duration)
        for d in DIRECTIONS:
            s = stats[d]
            lines.append(
                f"| {source.name} | {len(source.pcaps)} | {_fmt(durations, 2)} | {d} | {_fmt(s['pkts'], 0)} | "
                f"{_fmt(s['bytes'], 0)} | {_fmt(s['mbps'], 3)} | {_fmt(s['pps'], 1)} |"
            )
    return "\n".join(lines) + "\n"


def _samples(experiment: ExperimentConfig, source, parameter: str) -> List[float]:
    values = []
    for specs_dir in source.specs:
        path = experiment.resolve_path(specs_dir) / f"specs_param_{parameter}_{source.specs_suffix}"
        if not path.is_file():
            raise FileNotFoundError(f"[{experiment.experiment_name}] parameter file not found: {path}")
        values += [float(line.split()[0]) for line in path.read_text().splitlines() if line.strip()]
    return values


def parameters_table(experiment: ExperimentConfig) -> str:
    sources = [s for s in experiment.all_sources() if s.specs]
    if not sources:
        return ""
    header = "| Parameter | Unit | " + " | ".join(f"{s.name}: median (IQR) [n]" for s in sources) + " |"
    lines = [header, "|---|---|" + "---|" * len(sources)]
    for parameter, unit in PARAMETERS:
        cells = []
        for source in sources:
            values = _samples(experiment, source, parameter)
            if len(values) < 2:
                cells.append(f"– [{len(values)}]")
                continue
            q1, median, q3 = statistics.quantiles(values, n=4, method="inclusive")
            cells.append(f"{median:g} ({q3 - q1:g}) [{len(values)}]")
        lines.append(f"| {parameter} | {unit} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def run_tables_stage(experiment: ExperimentConfig) -> None:
    out_dir = experiment.tables_dir()
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "traffic.md").write_text(traffic_table(experiment))
    print(f"[tables] traffic -> {out_dir / 'traffic.md'}")
    parameters = parameters_table(experiment)
    if parameters:
        (out_dir / "parameters.md").write_text(parameters)
        print(f"[tables] parameters -> {out_dir / 'parameters.md'}")
