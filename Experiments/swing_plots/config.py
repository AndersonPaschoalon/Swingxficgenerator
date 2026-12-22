"""
swing_plots.config
------------------
Describes one experiment: a ground-truth capture compared against the
captures of one or more traffic generators, loaded from a YAML file.

This package started as a copy of OpenLiTGen's `Analysis/litgen_plots`
(commit b6e2693). We kept its design: one stage per step, no
experiment-specific value in the code, and every output written under
results/<experiment_name>/. We adapted it to the validation method of the
Swing paper (SIGCOMM'06, Section 5.2): energy plots of byte and packet
arrivals, split by traffic direction, with a fixed finest time scale of
1 ms; and we added a fourth stage, `tables`. The differences are listed
in Experiments/README.md.
"""

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml

METRICS = ("bytes", "packets")
DIRECTIONS = (0, 1)


def slugify(name: str) -> str:
    """Turns a display name into a file-system-safe token, e.g.
    "Swing (seed 3335)" -> "swing_seed_3335"."""
    slug = re.sub(r"[^a-z0-9]+", "_", name.strip().lower())
    return slug.strip("_") or "unnamed"


@dataclass
class PcapSource:
    """One named source of traffic: the ground truth or a generator.

    `pcaps` holds one capture, or one capture per run of the generator
    (for example, one per random seed); the plot then shows the mean and
    the standard deviation across runs. `server_port` defines the two
    directions: packets sent to it are direction 0 (client to server),
    packets sent from it are direction 1 (server to client); every other
    packet is dropped. `specs` optionally lists, aligned with `pcaps`,
    the Swing parameter directories extracted from each capture (files
    `specs_param_<P>_<suffix>`), for the `tables` stage."""

    name: str
    pcaps: List[str]
    server_port: int
    color: Optional[str] = None
    specs: List[str] = field(default_factory=list)
    specs_suffix: str = ""

    @property
    def slug(self) -> str:
        return slugify(self.name)


@dataclass
class PlotConfig:
    title: str
    xlabel: str = "Time scale j"
    ylabel: str = "log2(Energy(j))"
    output_prefix: str = "energy"


@dataclass
class LdeConfig:
    """`finest_bin` is the width, in seconds, of the bins of the finest
    time series. The Swing paper uses 1 ms ("Smallest time scale = 1
    msec"). `min_coefficients` drops the coarse scales that have fewer
    detail coefficients than this, since their energy is an average of
    too few values."""

    finest_bin: float = 0.001
    metrics: List[str] = field(default_factory=lambda: list(METRICS))
    min_coefficients: int = 2


@dataclass
class ExperimentConfig:
    experiment_name: str
    ground_truth: PcapSource
    series: List[PcapSource]
    plot: PlotConfig
    lde: LdeConfig = field(default_factory=LdeConfig)
    description: str = ""
    results_dir: str = "results"
    _config_dir: Path = field(default=None, repr=False, compare=False)

    def all_sources(self) -> List[PcapSource]:
        return [self.ground_truth] + list(self.series)

    def resolve_path(self, path_text: str) -> Path:
        """Expands environment variables (so that a YAML file never holds
        an absolute path of one machine) and resolves relative paths
        against the YAML file's own directory."""
        expanded = os.path.expandvars(path_text)
        if "$" in expanded:
            raise ValueError(f"[{self.experiment_name}] unset environment variable in path: {path_text}")
        path = Path(expanded)
        return path if path.is_absolute() else (self._config_dir / path).resolve()

    def experiment_dir(self) -> Path:
        return Path(self.results_dir).resolve() / self.experiment_name

    def raw_csv_path(self, source: PcapSource, run: int) -> Path:
        return self.experiment_dir() / "raw" / f"{source.slug}_run{run}.csv"

    def lde_csv_path(self, source: PcapSource, run: int, metric: str, direction: int) -> Path:
        return self.experiment_dir() / "data" / f"{source.slug}_run{run}_{metric}_dir{direction}.csv"

    def plot_output_path(self, metric: str) -> Path:
        return self.experiment_dir() / "plots" / f"{self.plot.output_prefix}_{metric}.png"

    def tables_dir(self) -> Path:
        return self.experiment_dir() / "tables"


def _as_list(value) -> List[str]:
    if value is None:
        return []
    return [value] if isinstance(value, str) else list(value)


def _source_from_dict(d: dict, path: Path) -> PcapSource:
    for key in ("name", "pcaps", "server_port"):
        if key not in d:
            raise ValueError(f"{path}: every source needs '{key}' (source: {d})")
    source = PcapSource(
        name=d["name"],
        pcaps=_as_list(d["pcaps"]),
        server_port=int(d["server_port"]),
        color=d.get("color"),
        specs=_as_list(d.get("specs")),
        specs_suffix=d.get("specs_suffix", ""),
    )
    if not source.pcaps:
        raise ValueError(f"{path}: source '{source.name}' lists no pcap")
    if source.specs and (len(source.specs) != len(source.pcaps) or not source.specs_suffix):
        raise ValueError(f"{path}: source '{source.name}': 'specs' must align with 'pcaps' and needs 'specs_suffix'")
    return source


def load_experiment_config(config_path: str) -> ExperimentConfig:
    path = Path(config_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Experiment config file not found: {path}")
    with open(path, "r") as f:
        raw = yaml.safe_load(f)

    missing = [k for k in ("experiment_name", "ground_truth", "series", "plot") if k not in raw]
    if missing:
        raise ValueError(f"{path}: missing required field(s): {', '.join(missing)}")
    if not raw["series"]:
        raise ValueError(f"{path}: 'series' must list at least one generator")
    if "title" not in raw["plot"]:
        raise ValueError(f"{path}: 'plot.title' is required")

    plot = PlotConfig(**{k: raw["plot"][k] for k in ("title", "xlabel", "ylabel", "output_prefix") if k in raw["plot"]})
    lde_raw = raw.get("lde") or {}
    lde = LdeConfig(**{k: lde_raw[k] for k in ("finest_bin", "metrics", "min_coefficients") if k in lde_raw})
    unknown = [m for m in lde.metrics if m not in METRICS]
    if unknown:
        raise ValueError(f"{path}: unknown metric(s) {unknown}; use {list(METRICS)}")

    config = ExperimentConfig(
        experiment_name=raw["experiment_name"],
        ground_truth=_source_from_dict(raw["ground_truth"], path),
        series=[_source_from_dict(s, path) for s in raw["series"]],
        plot=plot,
        lde=lde,
        description=raw.get("description", ""),
        results_dir=raw.get("results_dir", "results"),
    )
    config._config_dir = path.parent
    return config
