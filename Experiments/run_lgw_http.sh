#!/bin/bash
# Runs the whole validation experiment of the technical report (Section 4):
#   1. builds Swing and the Python environment, if needed;
#   2. runs Swing five times (seeds 3335-3339) on lan-gateway-10s.pcap, port 80,
#      capturing the generated traffic (SWING_CAPTURE=1, no root needed);
#   3. re-extracts the Swing parameters from every capture (reextract.sh);
#   4. runs the plot pipeline for one run and for the five runs.
# Usage: run_lgw_http.sh <pcaps_dir>    (the directory of our Pcaps data repository)
set -eu
[ $# -eq 1 ] || { echo "usage: $0 <pcaps_dir>" >&2; exit 1; }
pcaps=$(readlink -f "$1")
[ -f "$pcaps/lan-gateway-10s.pcap" ] || { echo "ERROR: $pcaps/lan-gateway-10s.pcap not found" >&2; exit 1; }
here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
repo=$(cd "$here/.." && pwd)
cd "$here"

[ -x "$repo/_install/bin/genjobs" ] || "$repo/scripts/build_local.sh"
if [ ! -x .venv/bin/python ]; then
	if command -v uv >/dev/null; then uv venv -q .venv && VIRTUAL_ENV="$here/.venv" uv pip install -q -r requirements.txt
	else python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; fi
fi

for seed in 3335 3336 3337 3338 3339; do
	run=runs/lgw_http/seed$seed
	echo "=== Swing run, seed $seed -> Experiments/$run"
	rm -rf "$run"; mkdir -p "$run"
	SWING_CAPTURE=1 "$repo/_install/bin/swing_local_basic.sh" "$pcaps/lan-gateway-10s.pcap" "$run" 80 HTTP "$seed" Lgw | tee "$run.log"
	./reextract.sh "$run/expt/swing.pcap" "$run/reextract"
done

export SWING_PCAPS=$pcaps
for cfg in experiments/lgw_http_seed3335.yaml experiments/lgw_http.yaml; do
	.venv/bin/python run_experiment.py --config "$cfg" --stage all
done
