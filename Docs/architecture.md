# Architecture

This document describes what Swing models, which programs implement it, and the
files they exchange. The order of execution is in [workflow.md](workflow.md).
Everything here was read from the code and, where stated, confirmed by the run
in [basic-run.md](basic-run.md). The papers are in [paper/](paper/).

## 1. What Swing is

Swing (Vishwanath and Vahdat, SIGCOMM 2006; IEEE/ACM ToN 2009) is a closed-loop,
model-based traffic generator. It extracts a model of users, applications and
network conditions from a packet trace, and then generates traffic with that
model over real sockets. Closed loop means that each response depends on a
request: the server answers only after it receives the request, so the generated
traffic reacts to the network conditions of the experiment. Swing is not a
simulator: the packets traverse the real network stack of the hosts.

## 2. The model

Swing describes each application class (for example `HTTP_like`) with a hierarchy
of four levels. The names below are the ones in `specs.all` and in the indifile.

| Level | Meaning | Parameters |
|---|---|---|
| Session | one user activity; sessions arrive over time | session arrival CDF (`sessstartcdf`), `numrre` |
| RRE (request-response exchange) | a group of connections inside a session, separated by a think time | `numconn`, `interRRE` |
| Connection | one TCP connection to a server | `numpairs`, `interconn`, `transport`, `port` |
| Pair | one request and its response | `REQ`, `RSP` (bytes), `userthink` (written as `reqthink`), `serverthink` |

Swing also extracts how sessions map to clients and servers (`clientdist`,
`serverdist`) and per-host network conditions (RTT, capacity, loss rate). The
original setup reproduces the network conditions with a ModelNet topology; our
local setup ignores them (see [basic-run.md](basic-run.md), Section 6).

`src/workgen_header.h` names the parameters in `enum parametersnames`: `REQ`,
`RSP`, `numpairs`, `serverthink`, `userthink`, `brate`, `protocol`, `pktsize`,
`numconn`, `interconn`, `numrre`, `interRRE`, `serverdist`, `clientdist`, `port`
and `transport` (16 names, although `numofparams` is defined as 17).

### 2.1 How a parameter value is drawn

Each parameter of a class has a kind (`enum kinds`), read from `specs.all` by
`repeattimecommonfile` and resolved in `getparamvalue()`:

| Kind | Syntax in `specs.all` | Behaviour |
|---|---|---|
| `file` | `param_X file <specs_param_file> SEED <s>` | **round-robin replay** of the values in the file, from a random start index. The `SEED` field is parsed but replaced by the global seed. |
| `randval` | `param_X randval min <a> max <b>` | uniform integer in `[a, b)` (`drand48`) |
| `fixed` | `param_X fixed <v>` | constant |
| `function` | — | not implemented (empty branch, returns 0) |

Stage 1 writes every user and application parameter as `file`, except
`transport`, `serverthink` and `port`, which are `fixed`. Therefore the
generation replays the empirical values of the trace, in their extracted order,
rather than sampling a fitted distribution. Two other places draw from empirical
CDFs: `generic` chooses clients and servers by CDF inversion (`getdeviate()` in
`generic_class.cc`), and `genjobs` draws session arrivals from
`sessstartcdf` (fixed in v0.4.0.0, see [basic-run.md](basic-run.md), Section 6).
We found no parametric fitting (Weibull, Pareto, lognormal, and so on) in the
code; a `resp zipf` syntax exists only in disabled code. We did not audit every
extraction script line by line.

## 3. Components

### 3.1 Binaries (`src/`)

| Binary | Stage | Role |
|---|---|---|
| `convert_date_precision` | 0, 1 | converts tcpdump timestamps to seconds |
| `separateintoport_files` | 1 | splits a text trace into one file per port in `ports`, plus `other` TCP and UDP |
| `prepareforgetconndata_partial`, `getconndata`, `getconninfo`, `filtermaxnumpairs` | 1 | rebuild connections and request/response pairs from the text trace |
| `estimatecapacity3`, `plrhelper1`, `vals_prctile` | 1 | per-host network characteristics: capacity, loss rate, percentiles |
| `getrttbwplr_nums`, `moving_app_bw` | 2 (original) | network parameters for the ModelNet topology (`script3_startfromspecsgen.sh`, `script4_makeparamsforstartfromspecs.sh`) |
| `getduration`, `0_1_separate` | — | helpers of `trace_get_analyse` (analysis of collected traces) |
| `allpairs_smarter`, `printedges`, `printvertices` | 2 (original) | topology helpers for ModelNet |
| `genjobs` | 2 | generates session start times per class from `classes.cdf` |
| `generic` | 2 | assigns a client and a server to each session (`timecommonfile`) |
| `repeattimecommonfile` | 2 | expands each session with values drawn from `specs.all` into the indifile format (`timecommonfile.new`) and writes `startlistenerfile` |
| `listener` | 3 | server: one process per port; forks a child per connection and answers each request |
| `generator_daemon` | 3 | client: reads an indifile, forks per session and per connection, connects and sends requests at the scheduled times |
| `startlistener` | 3 (original) | `startlistener -s <specs.all> -h <timecommonfile>`: prints `LISTEN <class> <vn> <port>` lines. It does not start listeners itself; the local driver does not use it. |
| `gettimeofday` | 3 | prints the current time (start-time synchronisation in the original scripts) |

### 3.2 Scripts (`scripts/`)

The original scripts are glue in bash and awk. The main entry points are:

| Script | Role |
|---|---|
| `swing_masterscript.sh` | original top level: stages 0, 1 and 2 |
| `swing_trace_convert_2way_2_1way.sh` | stage 0 |
| `swing_extractuserappnwparams.sh` | stage 1; calls `allinone_tcp_twoway.sh`, `makespecs.all`, the `getparams*` scripts and the binaries above |
| `swing_exptpreprocess.sh` → `createswingexpt.sh`, `runswingexpt.sh` | original stage 2: ModelNet topology, distribution of jobs to hosts, run, trace collection |
| `makeclasses.cdf`, `getsessstartcdf` | build `classes.cdf` for `genjobs` |
| `analysetimecommonfile`, `startlisteners`, `kickoff-clients`, `gexec_script` | split the indifile per host, start the listeners, and start `gexec_script` (which runs `generator_daemon`) on each virtual node with ModelNet's `vnrun` |

Our additions, all marked `GAMBIARRA` or `PATCH 2026`:

| Script | Role |
|---|---|
| `build_local.sh` | reproducible build into `<repo>/_install` ([setup.md](setup.md)) |
| `swing_local_basic.sh` | local driver: pcap to traffic on loopback, replacing the ModelNet/gexec part of stage 2 ([workflow.md](workflow.md)) |
| `tcpdump_modern2old` | rewrites tcpdump 4.x text into the 3.9 syntax that the parsers expect |

## 4. Data files and formats

The formats below were decoded from the code and confirmed by running the
pipeline.

- **`ports`**: `numports N`, followed by one line per port: `<port> tcp <NAME>`.
  NAME becomes the class name `<NAME>_like`.
- **`fileboth` / `file0` / `file1`**: tcpdump **3.9-style** text with the
  timestamp converted to seconds, for example
  `26227.311224 1.2.3.4.3372 > 5.6.7.8.80: S 951057939:951057939(0) win 8760 <mss 1460>`,
  `... : P 1:480(479) ack 1 win 9660` or `... : . ack 1 win 9660`. The direction
  (file0/file1) comes from the source MAC address of the first packet
  (`tcpdump -e`). Only lines containing `ack` or `win` are kept, so in practice
  UDP is dropped.
- **`specs.all`**: blocks of `class <NAME>_like`, followed by `param_<X>` lines in
  one of the syntaxes of Section 2.1. Stage 1 writes REQ, RSP, numpairs, numconn,
  interRRE, interconn, numrre, transport, serverthink, userthink and port.
  The server port is fixed at **20080** for HTTP and 22222 for other TCP (from
  `makespecs.all`). Lines starting with `#` are comments. Lines longer than 80
  characters are cut by `fgets(..., 80, ...)`.
- **`specs_param_<X>_<port>_<fh>`**: first line N, then N integer samples (bytes,
  or ms for times). For `sessstartcdf`, `clientdist` and `serverdist`, the file
  holds `x y` CDF pairs instead.
- **`classes.cdf`**: `class <C>_like 1 1 1 <nsessions> <totaltime> <starttime>`,
  then `cdf <K>`, then K lines `x y`. Each x is an inter-session gap as a
  fraction of totaltime, in time order; y = i/n.
- **`tmpoutfile`** (output of `genjobs`): verbose debug text plus
  `GENERATE <C>_like 0 normal 1 reserved 0 normal_req 1 reserved_req 1 total offset <ms> ...` lines.
- **`cdfdir/inputforgeneric_<CLASS>`**: `client N`, the list of client vn names,
  `server M`, the list of server vn names, `cdf K` and the client-distribution
  pairs, `cdf K` and the server-distribution pairs, `ratio R`. The whole block is
  then repeated for the other direction of the dumbbell. Both halves are required:
  with only one half, `generic` loops forever.
- **hosts file** (`$SWINGHOME/bin/latest/hosts`): `client<vn> <ip> # on unknown`.
  The IP address is the one the generator connects to.
- **`timecommonfile`**: `GENERATE <C>_like vn<client> client vn<server> server TIME <offset_ms>`.
- **indifile** (`timecommonfile.new`, one line per session; this is what
  `generator_daemon` reads):
  `GENERATE sessid <id> <C>_like client <vn> TIME <offset_ms> numrre <R> RRE 1 NUMCONN <n> CONN 1 SERVER <ip> port <p> numpairs <k> TRANSPORT 1 REQ <b> serverthink <ms> RSP <b> brate 2222 [reqthink <ms> REQ ... ]* [interconn <ms> CONN 2 SERVER ...]* [interRRE <ms> RRE 2 NUMCONN ...]*`.
  All times are in ms (`TIMESCALEFACTOR 1000`). `brate` is always 2222
  (hardcoded in `getparamvalue`).
- **`startlistenerfile`**: `<C>_like <server vn> <port> <transport>`, one line
  per connection; it must be deduplicated with `sort -u`.

### 4.1 Process arguments

| Program | Arguments |
|---|---|
| `genjobs` | `<classes.cdf> <duration_ms> <skipperiod> <0/1 cdf> <seed> <numsesstimes> [prchttp]` |
| `generic` | `<tmpoutfile> <seed> <multihops> -class <CLASS> <inputforgeneric file> [...]` |
| `repeattimecommonfile` | `<timecommonfile> <repeattimes> <duration_ms> <seed> [...]` (the original scripts pass four more scaling arguments) |
| `listener` | `-p <port> -c <class> [-t 1] [-m PKTSIZE]`; `-t 1` is TCP, `-t -1` is UDP |
| `generator_daemon` | `<indifile> <unix time to start> [pktsize] [REQTHINK] [INTERCONN] [INTERRRE]`. The last three have the form `TIMEStADDtFACTOR`, for example `0t0` or `1t0`, and scale the corresponding times. |

### 4.2 Wire protocol (TCP)

For each pair, the client sends a control message padded with the character `1`
up to REQ bytes:

```
R <REQ> <serverthink> <RSP> <brate> [close] #
```

The server answers `RSP <n> # 111...`, with RSP bytes in total. Details:

- `#` is the terminator (`TERM_STRING` in `workgen_header.h`). A
  `"22over22"` definition in `listener.c` is inside a comment and unused.
- The listener considers the request complete only when it has received at least
  REQ bytes (`r >= REQ`). Therefore REQ is also a read threshold. A peer that
  sends fewer bytes and closes gets no answer: the listener resets the parsed
  fields and logs `neither bytes sent nor code nor REQ`.
- `close` marks the last pair of the connection. The listener child serves pairs
  in a loop until it sees it, then closes.
- When REQ is shorter than the header, the client sends `<c> R ...`, where
  c = 'a' + floor(log2 RSP). In that case RSP is rounded to the middle of its
  power-of-2 bucket, unless that would lose more than 2000 bytes.
- In the TCP path, the listener does not wait for `serverthink`: the sleep is
  commented out in `listener.c`. We read this in the code but did not measure it;
  with the extracted specs, `serverthink` is always 0 anyway.
- The listener sets `TCP_NODELAY` and `TCP_MAXSEG` on its socket. UDP uses a
  different, 8-field message (`listener.c`, UDP branch); we did not exercise it.
- `NOPRINTFS` is defined in `workgen_header.h`, so most debug prints of
  `listener` and `generator_daemon` are compiled out.

## 5. The original orchestration layer

The binaries use plain BSD sockets (`socket`, `bind`, `connect`) and have no
dependency on ModelNet. ModelNet and gexec appear only in the stage 2 scripts:

- `swing_exptpreprocess.sh` and `create_topofiles`/`generatetopo` build a ModelNet
  topology with the extracted per-host RTT, capacity and loss, using the sample
  `hosts.xml` at the repository root.
- `swing_exptpreprocess.sh` restarts gexec/gexecd/authd (Duke NetOS remote
  execution tools, not packaged today) on the experiment nodes, and
  `kickoff-clients` runs the clients on virtual nodes with ModelNet's `vnrun`.
- `createswingexpt.sh` is hardcoded to the authors' cluster: trace name
  `mawi-casestudy-15-mins5`, `numhostss="12"`, `JOBDIRS`, ModelNet topology sizes
  `toposizes="1000"`/`"2000"`.

For these reasons we do not run the original stage 2. The local driver keeps the
stage 2 binaries and replaces only this layer (see [workflow.md](workflow.md)).
A modern substitute for ModelNet would be `tc netem` on loopback or on veth pairs,
which needs root; we did not implement it.
