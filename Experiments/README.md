# Experiments: validating Swing with energy plots

This folder reproduces the validation method of the Swing paper (SIGCOMM'06,
Section 5): wavelet-based energy plots of byte and packet arrivals, per traffic
direction, and tables of aggregate traffic and model parameters, comparing a
source trace with the traffic that Swing generates from it. The experiment and
its results are described in the technical report,
[Docs/technical-report/TechnicalReport.md](../Docs/technical-report/TechnicalReport.md),
Section 4.

## Running the experiment of the report

```bash
Experiments/run_lgw_http.sh <pcaps>
```

`<pcaps>` is the directory of our `Pcaps` data repository, which holds
`lan-gateway-10s.pcap`. The script needs no root privilege. It:

1. builds Swing (`scripts/build_local.sh`) and the Python environment
   (`Experiments/.venv`, with `uv` if available, otherwise `python3 -m venv`), if
   they do not exist;
2. runs Swing five times (seeds 3335 to 3339) on the HTTP traffic of the trace,
   capturing the generated traffic (`SWING_CAPTURE=1`), into
   `Experiments/runs/lgw_http/seed<s>/`;
3. re-extracts the Swing parameters from every capture (`reextract.sh`);
4. runs the pipeline below for one run (`experiments/lgw_http_seed3335.yaml`)
   and for the five runs (`experiments/lgw_http.yaml`).

The outputs go to `Experiments/results/<experiment>/`. `runs/`, `results/` and
`.venv/` are gitignored; the figures of the report are copies of
`results/*/plots/*.png` in `Docs/technical-report/figures/`.

## The pipeline

```bash
cd Experiments
export SWING_PCAPS=<pcaps>     # used by the YAML files
.venv/bin/python run_experiment.py --config experiments/<name>.yaml --stage all
```

| Stage | Module | Input | Output |
|---|---|---|---|
| `extract` | `swing_plots/extract.py` | each pcap or pcapng | `raw/<source>_run<i>.csv`: arrival time, IP length and direction of each TCP packet of the server port |
| `lde` | `swing_plots/lde.py` | `raw/` | `data/<source>_run<i>_<metric>_dir<d>.csv`: $j$, time scale, $\log_2$ energy, number of coefficients |
| `plot` | `swing_plots/plot_stage.py` | `data/` | `plots/<prefix>_<metric>.png`, one figure per metric |
| `tables` | `swing_plots/tables.py` | `raw/` and Swing parameter files | `tables/traffic.md`, `tables/parameters.md` |

Each stage reads only the files of the previous one, so it can be re-run alone,
and running it twice gives the same files.

Two helper scripts:

- `reextract.sh <swing.pcap> <outdir>` runs Swing's stages 0 and 1 on a capture
  of generated traffic. It first gives each IP address its own MAC address
  (`python -m swing_plots.relabel`), because stage 0 splits the directions by MAC
  address and a loopback capture has the same address on both sides.
- `run_lgw_http.sh`, above.

## Experiment files

```yaml
experiment_name: lgw_http            # results/<experiment_name>/
description: "..."
results_dir: results                 # relative to the current directory
ground_truth:
  name: Trace
  pcaps: ${SWING_PCAPS}/lan-gateway-10s.pcap   # environment variables are expanded
  server_port: 80                    # direction 0: to this port; 1: from it
  color: black
  specs: ../runs/lgw_http/seed3335/80          # optional: Swing parameter files
  specs_suffix: 80_Lgw                         #   specs_param_<P>_<suffix>
series:                              # one entry per generator
  - name: Swing
    pcaps: [run1.pcap, run2.pcap]    # several runs: mean ± sd in the plots
    server_port: 20080
    specs: [run1/20080, run2/20080]  # aligned with pcaps
    specs_suffix: 20080_Swing
lde:
  finest_bin: 0.001                  # seconds (the paper's 1 ms)
  metrics: [bytes, packets]
  min_coefficients: 2                # coarsest scale kept
plot:
  title: "..."
  output_prefix: lgw_http_energy
```

Relative paths are relative to the YAML file. No path in these files may be
absolute: the source trace is reached through `SWING_PCAPS`.

## Origin and differences from OpenLiTGen

`swing_plots` started as a copy of OpenLiTGen's `Analysis/litgen_plots` (commit
`b6e2693`). We kept its design (one stage per step, everything configured in
YAML, no experiment-specific value in the code) and adapted it to the method of
the Swing paper:

- only the TCP packets of the server port of each source are kept, and the two
  directions are analyzed separately;
- bytes as well as packets, with the IP total length as the size of a packet;
- a fixed finest bin of 1 ms, and the scale axis $j$ of the paper (scale $j$
  compares intervals of $2^{j-1}$ ms; scale 9 is 256 ms);
- several runs per source, drawn as mean and standard deviation;
- a fourth stage, `tables`, for the paper's Tables 2 and 3;
- pcapng input, and environment variables in paths.

Table 3.2 of the technical report lists these differences with their reasons.
