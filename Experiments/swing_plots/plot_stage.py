"""
swing_plots.plot_stage
----------------------
Stage 3: one figure per metric (bytes, packets), styled after the energy
plots of the Swing paper (Figures 8 to 16): log2(Energy(j)) against the
time scale j, one pair of curves per source, direction 0 solid and
direction 1 dashed. A source with several runs is drawn as the mean
across runs, with the standard deviation as error bars (as in the
paper's Figure 16, cross-run variation).
"""

import math
import statistics

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .config import DIRECTIONS, ExperimentConfig
from .lde import read_lde_csv

LINESTYLES = {0: "-", 1: "--"}
MARKERS = {0: "o", 1: "s"}


def mean_curve(curves):
    """Per scale j present in every run: mean and standard deviation."""
    common = set.intersection(*(set(j for j, _ in c) for c in curves))
    scales, means, stdevs = [], [], []
    for j in sorted(common):
        values = [e for c in curves for jj, e in c if jj == j and not math.isnan(e)]
        if not values:
            continue
        scales.append(j)
        means.append(statistics.fmean(values))
        stdevs.append(statistics.stdev(values) if len(values) > 1 else 0.0)
    return scales, means, stdevs


def run_plot_stage(experiment: ExperimentConfig) -> None:
    finest_ms = experiment.lde.finest_bin * 1000
    for metric in experiment.lde.metrics:
        fig, ax = plt.subplots(figsize=(8, 5))
        for i, source in enumerate(experiment.all_sources()):
            color = source.color or f"C{i}"
            for direction in DIRECTIONS:
                curves = [read_lde_csv(experiment.lde_csv_path(source, run, metric, direction))
                          for run in range(len(source.pcaps))]
                scales, means, stdevs = mean_curve(curves)
                label = f"{source.name} Dir{direction}"
                if len(curves) > 1:
                    ax.errorbar(scales, means, yerr=stdevs, color=color, linestyle=LINESTYLES[direction],
                                marker=MARKERS[direction], markersize=3, capsize=2,
                                label=f"{label} (mean ± sd, {len(curves)} runs)")
                else:
                    ax.plot(scales, means, color=color, linestyle=LINESTYLES[direction],
                            marker=MARKERS[direction], markersize=3, label=label)
        ax.set_title(f"{experiment.plot.title}: {metric}\nSmallest time scale = {finest_ms:g} ms")
        ax.set_xlabel(experiment.plot.xlabel)
        ax.set_ylabel(experiment.plot.ylabel)
        ax.legend(fontsize=8)
        ax.grid(True, linestyle=":", linewidth=0.5)
        out = experiment.plot_output_path(metric)
        out.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out, dpi=150, bbox_inches="tight")
        plt.close(fig)
        print(f"[plot] {metric} -> {out}")
