#!/bin/bash
# Runs Swing's own extraction (stages 0 and 1) on a capture of the traffic Swing
# generated, as the paper does to build its Table 3. The capture comes from the
# private loopback of swing_local_basic.sh (SWING_CAPTURE=1), so we first give
# every IP address its own MAC address (stage 0 splits directions by MAC).
#
# Usage: reextract.sh <swing.pcap> <outdir> [server_port=20080] [class=HTTP] [fh=Swing]
# Output: <outdir>/<server_port>/specs_param_<P>_<server_port>_<fh>
set -u
die() { echo "ERROR: $*" >&2; exit 1; }
[ $# -ge 2 ] || die "usage: $0 <swing.pcap> <outdir> [server_port=20080] [class=HTTP] [fh=Swing]"
here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
pcap=$(readlink -f "$1"); out=$2; port=${3:-20080}; class=${4:-HTTP}; fh=${5:-Swing}
export LC_ALL=C
SWINGHOME=${SWINGHOME:-$(cd "$here/.." && pwd)/_install}
export SWINGHOME PATH="$SWINGHOME/bin:$PATH"
[ -x "$SWINGHOME/bin/swing_extractuserappnwparams.sh" ] || die "Swing not built (run scripts/build_local.sh)"
[ -x "$here/.venv/bin/python" ] || die "no $here/.venv (see Experiments/README.md)"

mkdir -p "$out" && out=$(cd "$out" && pwd) || die "outdir"
(cd "$here" && .venv/bin/python -m swing_plots.relabel "$pcap" "$out/fileboth.dump") || die relabel
cd "$out" || die "outdir"
printf 'numports 1\n%s tcp %s\n' "$port" "$class" > ports
swing_trace_convert_2way_2_1way.sh fileboth.dump > stage0.log 2>&1 || die "stage 0"
swing_extractuserappnwparams.sh "$fh" Swing > stage1.log 2>&1 || die "stage 1"
[ -s "$port/specs_param_REQ_${port}_${fh}" ] || die "no params extracted for port $port"
echo "[reextract] $pcap -> $out/$port/specs_param_*_${port}_${fh}"
