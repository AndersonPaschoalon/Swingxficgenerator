# Workflow: from a pcap to generated traffic

This document describes the pipeline stage by stage, first as the original
scripts run it, and then as our local driver runs it. Components and file formats
are described in [architecture.md](architecture.md).

## 1. Overview

```
pcap (fileboth.dump)
  │  stage 0  swing_trace_convert_2way_2_1way.sh
  ▼
text traces: fileboth, file0, file1
  │  stage 1  swing_extractuserappnwparams.sh
  ▼
params: specs.all.<fh>, <port>/specs_param_*  (+ RTT, capacity, loss per host)
  │  stage 2  makeclasses.cdf → genjobs → generic → repeattimecommonfile
  ▼
specs → sessions: classes.cdf → tmpoutfile → timecommonfile → timecommonfile.new
  │  split per client host (analysetimecommonfile)
  ▼
indifiles/indifile.vn<N>
  │  stage 3  listener (server side) + generator_daemon (client side)
  ▼
traffic on real sockets
```

The original scripts call stage 3 part of stage 2; we keep them separate because
the local driver replaces only the orchestration around stage 3.

## 2. The original pipeline

The original entry point is
`swing_masterscript.sh <origtracedir> <filehandle> <swinghome> <outputdir> <outputdirpath>`:

| Stage | Script | What it does |
|---|---|---|
| 0 | `swing_trace_convert_2way_2_1way.sh fileboth.dump` | converts the pcap to tcpdump text and splits it into the two directions, `file0` and `file1`, by source MAC address |
| 1 | `swing_extractuserappnwparams.sh <fh> Swing` | splits the trace per port, rebuilds connections and pairs, and writes the user/application parameters (`specs.all.<fh>`, `specs_param_*`) and the network parameters (`rtt_*`, `plr*`, `capaestimatefile`, ...) |
| 1 | `swing_create_paramsforscript_entry.sh` | writes the experiment settings of stage 2 (duration, topology size, bandwidth, ...); the master script then links `specs.all` into `$SWINGHOME` |
| 2 | `swing_exptpreprocess.sh` → `createswingexpt.sh` | builds the ModelNet topology, restarts gexec on the nodes, and calls `runswingexpt.sh` |
| 2 | `runswingexpt.sh` | `makeclasses.cdf` → `genjobs` → `generic` → `repeattimecommonfile` → `analysetimecommonfile`; starts tcpdump, `startlisteners`, `kickoff-clients`; stops and gathers the traces |

Stage 2 depends on ModelNet, gexec, NFS and on the authors' cluster
([architecture.md](architecture.md), Section 5). For this reason we do not run it.

## 3. The local pipeline (`swing_local_basic.sh`)

The driver runs **one client and one server on localhost**. It calls the original
scripts and binaries in the same order as `swing_masterscript.sh` and
`runswingexpt.sh`, and replaces only the parts that need ModelNet or gexec:

```bash
_install/bin/swing_local_basic.sh <pcap> <workdir> [port=80] [class=HTTP] [seed=3335] [fh=Trace]
```

`<class>` must be a class that `src/generic_class.cc` knows: HTTP, HTTPS, SMTP,
FTP, NNTP, P2P, KAZAA, NAPSTER, EDONKEY, BITTORRENT, NETBIOS, SQUID, RTSP, RSYNC,
IMAP, WMEDIA, MMSTREAM, and others. The driver writes the `ports` file with this
single port and class.

| Step | Command | Original equivalent |
|---|---|---|
| 0 | `swing_trace_convert_2way_2_1way.sh fileboth.dump` → `file0`, `file1`, `fileboth` | stage 0 |
| 1 | `swing_extractuserappnwparams.sh <fh> Swing` → `specs.all.<fh>`, `<port>/specs_param_*` | stage 1 |
| 2a | `makeclasses.cdf . <port> <fh> <CLASS>_like <totaltime> <starttime> > classes.cdf` | `runswingexpt.sh` |
| 2b | `genjobs classes.cdf <duration_ms> 1 1 <seed> 1 1.0 > tmpoutfile` | `runswingexpt.sh` |
| 2c | write `cdfdir/inputforgeneric_<CLASS>` (1 client vn0, 1 server vn1) | **stand-in** for `script3_startfromspecsgen.sh` (topology) |
| 2d | `generic tmpoutfile <seed> 1 -class <CLASS> cdfdir/inputforgeneric_<CLASS> \| grep -v UDP > timecommonfile` | `runswingexpt.sh` |
| 2e | write `$SWINGHOME/bin/latest/hosts` (vn0 = 127.0.0.1, vn1 = 127.0.0.2) and copy `specs.all` to `$SWINGHOME` | **stand-in** for the ModelNet `hosts.xml`/vn mapping |
| 2f | `repeattimecommonfile timecommonfile 1 <duration_ms> <seed>` → `timecommonfile.new`, `startlistenerfile` | `runswingexpt.sh` |
| 2g | `awk '/GENERATE/{print > "indifiles/indifile.vn"$6}' timecommonfile.new` | `analysetimecommonfile` |
| 3 | `listener -p <port> -c <CLASS>_like -t 1 -m 1448 &` for each line of `sort -u startlistenerfile`, then `generator_daemon indifiles/indifile.vn0 $(date +%s) 1448` under `strace` | `startlisteners`/`st-listen`/`listen_script` and `kickoff-clients`/`gexec_script`, without vnrun/gexec |

The duration is the duration of the source trace (first to last timestamp of
`fileboth`). The driver kills `generator_daemon` after five times that duration
plus 60 s, and stops the listeners it started. At the end, it prints three
summaries: the specification (`timecommonfile.new`), what the client actually
sent and received (from `strace`), and the source trace (from tcpdump), so that
the three can be compared. See [basic-run.md](basic-run.md) for the results.

### 3.1 Working directory layout

| Path in `<workdir>` | Content |
|---|---|
| `fileboth.dump`, `ports` | input copied/written by the driver |
| `fileboth`, `file0`, `file1`, `*.tcp.<port>`, ... | stage 0 and per-port split |
| `<port>/`, `othertcp/`, `otherudp/` | stage 1 outputs (`specs_param_*`, network parameters) |
| `specs.all.<fh>` | stage 1 specification |
| `stage0.log`, `stage1.log` | logs |
| `expt/` | stage 2 and 3: `classes.cdf`, `tmpoutfile`, `cdfdir/`, `timecommonfile*`, `startlistenerfile`, `indifiles/`, `listener.log`, `gen.log`, `gen.strace` |

### 3.2 What the local pipeline does not reproduce

- Network conditions (RTT, capacity, loss): the extracted values are not used,
  and loopback RTT is about 0.
- Multiple hosts: all sessions go from vn0 to vn1.
- More than one port/class per run, `othertcp` and UDP.

The full list of limitations is in [basic-run.md](basic-run.md), Section 6.
