"""
swing_plots.lde
---------------
Stage 2: wavelet multiresolution energy analysis (energy plots), as in
the Swing paper (SIGCOMM'06, Section 5.2), which follows Abry and Veitch.

For one direction of one capture and one metric (bytes or packets):

    X_0[k]       bytes (or packets) that arrive in bin k, of width Delta
                 (Delta = finest_bin, 1 ms in the paper)
    X_j[k]       = (X_{j-1}[2k] + X_{j-1}[2k+1]) / sqrt(2)  approximation
    d_j[k]       = (X_{j-1}[2k] - X_{j-1}[2k+1]) / sqrt(2)  Haar detail
    Energy(j)    = mean over k of d_j[k]^2

The detail at scale j compares two adjacent intervals of 2^(j-1) * Delta
seconds. With Delta = 1 ms, scale 9 compares intervals of 256 ms, which is
the convention of the paper ("time scale of 9 (256ms)"). Both directions
of a capture share the same bins, which start at the first kept packet of
the capture and end at its last packet. An odd last element of a level
has no pair and is dropped.
"""

import csv
import math
from pathlib import Path
from typing import List, Tuple

from .config import DIRECTIONS, ExperimentConfig
from .extract import read_raw_csv

LDE_CSV_FIELDNAMES = ["scale_j", "time_scale_s", "log2_energy", "n_coefficients"]


def bin_series(rows, direction: int, metric: str, finest_bin: float, duration: float) -> List[float]:
    n_bins = int(duration / finest_bin) + 1
    series = [0.0] * n_bins
    for t, size, d in rows:
        if d == direction:
            series[min(int(t / finest_bin), n_bins - 1)] += size if metric == "bytes" else 1.0
    return series


def energy_spectrum(series: List[float], finest_bin: float, min_coefficients: int) -> List[Tuple[int, float, float, int]]:
    results = []
    current = series
    j = 1
    while len(current) // 2 >= min_coefficients:
        approx, detail = [], []
        for k in range(0, len(current) - 1, 2):
            a, b = current[k], current[k + 1]
            approx.append((a + b) / math.sqrt(2))
            detail.append((a - b) / math.sqrt(2))
        energy = sum(d * d for d in detail) / len(detail)
        log2_energy = math.log2(energy) if energy > 0 else float("nan")
        results.append((j, finest_bin * 2 ** (j - 1), log2_energy, len(detail)))
        current = approx
        j += 1
    return results


def run_lde_stage(experiment: ExperimentConfig) -> None:
    cfg = experiment.lde
    for source in experiment.all_sources():
        for run in range(len(source.pcaps)):
            rows = read_raw_csv(experiment.raw_csv_path(source, run))
            if not rows:
                raise ValueError(f"[{experiment.experiment_name}] '{source.name}' run {run}: no packet of port {source.server_port}")
            duration = max(t for t, _, _ in rows)
            for metric in cfg.metrics:
                for direction in DIRECTIONS:
                    series = bin_series(rows, direction, metric, cfg.finest_bin, duration)
                    points = energy_spectrum(series, cfg.finest_bin, cfg.min_coefficients)
                    out = experiment.lde_csv_path(source, run, metric, direction)
                    out.parent.mkdir(parents=True, exist_ok=True)
                    with open(out, "w", newline="") as f:
                        writer = csv.writer(f)
                        writer.writerow(LDE_CSV_FIELDNAMES)
                        writer.writerows(points)
            print(f"[lde] {source.name} run {run}: {len(series)} bins of {cfg.finest_bin * 1000:g} ms, {len(points)} scales")


def read_lde_csv(path: Path) -> List[Tuple[int, float]]:
    if not path.is_file():
        raise FileNotFoundError(f"LDE CSV not found: {path}. Run the 'lde' stage first.")
    with open(path, newline="") as f:
        return [(int(r["scale_j"]), float(r["log2_energy"])) for r in csv.DictReader(f)]
