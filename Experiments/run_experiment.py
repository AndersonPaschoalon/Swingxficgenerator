#!/usr/bin/env python3
"""
run_experiment.py -- entry point of the Swing validation pipeline
(adapted from OpenLiTGen's Analysis/run_experiment.py).

Each stage reads only the previous stage's files under
results/<experiment_name>/, so any stage can be re-run on its own, and
running a stage twice gives the same files.

Usage:
    python run_experiment.py --config experiments/<name>.yaml --stage extract
    python run_experiment.py --config experiments/<name>.yaml --stage lde
    python run_experiment.py --config experiments/<name>.yaml --stage plot
    python run_experiment.py --config experiments/<name>.yaml --stage tables
    python run_experiment.py --config experiments/<name>.yaml --stage all
"""

import argparse
import sys

from swing_plots.config import load_experiment_config
from swing_plots.extract import run_extract_stage
from swing_plots.lde import run_lde_stage
from swing_plots.plot_stage import run_plot_stage
from swing_plots.tables import run_tables_stage

STAGES = {
    "extract": run_extract_stage,
    "lde": run_lde_stage,
    "plot": run_plot_stage,
    "tables": run_tables_stage,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True, help="the experiment's YAML file")
    parser.add_argument("--stage", choices=[*STAGES, "all"], default="all", help="stage to run (default: all, in order)")
    args = parser.parse_args()

    try:
        experiment = load_experiment_config(args.config)
    except (FileNotFoundError, ValueError) as e:
        print(f"Error loading experiment config: {e}", file=sys.stderr)
        return 1

    print(f"Experiment: {experiment.experiment_name}")
    if experiment.description:
        print(f"  {experiment.description}")
    print(f"  Results directory: {experiment.experiment_dir()}")

    for stage in (list(STAGES) if args.stage == "all" else [args.stage]):
        print(f"--- Stage: {stage} ---")
        try:
            STAGES[stage](experiment)
        except (FileNotFoundError, ValueError) as e:
            print(f"Error: {e}", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
