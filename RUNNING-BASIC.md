# Running Swing: basic local scenario (pcap → params → traffic on localhost)

Branch `run/basic-scenario`. Goal: run the original Swing pipeline end to end on a modern
Linux (Ubuntu, gcc 13, glibc 2.39, tcpdump 4.99) with **1 client and 1 server on localhost**.
Only the parts that need ModelNet/gexec (network emulation, cluster orchestration) are replaced.
Everything else uses the original binaries and scripts, with the small patches listed below.

Status (2026-12-21): **works end to end** for TCP/HTTP on `lan-gateway-10s.pcap`. See "Results".

## 1. Build

```bash
cd Swingxficgenerator
# the committed autotools files had a stale absolute path; refresh timestamps so make
# does not try to re-run aclocal-1.8, then configure into a local prefix
touch aclocal.m4; sleep 1; touch configure Makefile.in src/Makefile.in scripts/Makefile.in config.h.in
./configure --prefix=$PWD/_install
make && make install            # binaries + scripts -> _install/bin
```

`--prefix` matters: `SPECSFILE`, `HOSTSFILE` and `ERRFILECONNFORKS` are compiled into
`config.h` as `<prefix>/specs.all`, `<prefix>/bin/latest/hosts` and `<prefix>/errfileconnforks`.

### gawk

The `getparamsfromconnanalysis*` and `getparamsfromconninfo` scripts call `gawk` explicitly.
Ubuntu ships only `mawk`. To avoid a system install, the official Ubuntu packages were
unpacked locally:

```bash
mkdir /tmp/g && cd /tmp/g && apt-get download gawk libsigsegv2     # no sudo, no install
for d in *.deb; do dpkg -x $d root; done
cp -r root <repo>/_deps/gawk
cat > <repo>/_install/bin/gawk <<'EOF'
#!/bin/sh
D="$(dirname "$(readlink -f "$0")")/../../_deps/gawk"
LD_LIBRARY_PATH="$D/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" exec "$D/usr/bin/gawk" "$@"
EOF
chmod +x <repo>/_install/bin/gawk
```

`sudo apt install gawk` does the same thing. `_install/`, `_deps/` and `work/` are gitignored.

## 2. Run (one command)

```bash
export SWINGHOME=$PWD/_install PATH=$PWD/_install/bin:$PATH
swing_local_basic.sh ~/Workspace/Data/Pcaps/lan-gateway-10s.pcap work/lgw 80 HTTP 3335 Lgw
#                    <pcap>                                      <workdir> <port> <class> <seed> <filehandle>
```

`<class>` must be a class that `src/generic_class.cc` knows: HTTP, HTTPS, SMTP, FTP, NNTP, P2P,
KAZAA, NAPSTER, EDONKEY, BITTORRENT, NETBIOS, SQUID, RTSP, RSYNC, IMAP, WMEDIA, MMSTREAM, and others.

What `scripts/swing_local_basic.sh` does, in the same order as the original
`swing_masterscript.sh` / `runswingexpt.sh`:

| step | command | original equivalent |
|---|---|---|
| 0 | `swing_trace_convert_2way_2_1way.sh fileboth.dump` → `file0`, `file1`, `fileboth` | stage 0 |
| 1 | `swing_extractuserappnwparams.sh <fh> Swing` → `specs.all.<fh>`, `<port>/specs_param_*` | stage 1 |
| 2a | `makeclasses.cdf . <port> <fh> <CLASS>_like <totaltime> <starttime> > classes.cdf` | runswingexpt.sh |
| 2b | `genjobs classes.cdf <duration_ms> 1 1 <seed> 1 1.0 > tmpoutfile` | runswingexpt.sh |
| 2c | write `cdfdir/inputforgeneric_<CLASS>` (1 client vn0, 1 server vn1) | **stand-in** for script3_startfromspecsgen.sh (topology) |
| 2d | `generic tmpoutfile <seed> 1 -class <CLASS> cdfdir/inputforgeneric_<CLASS> \| grep -v UDP > timecommonfile` | runswingexpt.sh |
| 2e | write `$SWINGHOME/bin/latest/hosts` (vn0=127.0.0.1, vn1=127.0.0.2), copy `specs.all` to `$SWINGHOME` | **stand-in** for ModelNet hosts.xml/vn mapping |
| 2f | `repeattimecommonfile timecommonfile 1 <duration_ms> <seed>` → `timecommonfile.new`, `startlistenerfile` | runswingexpt.sh |
| 2g | `awk '/GENERATE/{print > "indifiles/indifile.vn"$6}' timecommonfile.new` | analysetimecommonfile |
| 3 | `listener -p <port> -c <CLASS>_like -t 1 -m 1448 &` for each line of `startlistenerfile`, then `generator_daemon indifiles/indifile.vn0 $(date +%s) 1448` (under `strace`) | startlisteners/st-listen/listen_script + kickoff-clients/gexec_script, minus vnrun/gexec |

The script runs with `LC_ALL=C`. This is required: under a `pt_BR` locale, awk/printf
write `0,0000`, and the extracted CDFs come out silently wrong.

## 3. Results (lan-gateway-10s.pcap, port 80, seed 3335)

```
generator_daemon rc=0 elapsed=10.77s           (trace duration 9-10 s)
spec:      sessions 67 conns 199 REQ bytes 782450 RSP bytes 2397761   (timecommonfile.new)
generated: connects 199 client sent 782450 client recv 2397761         (strace of generator_daemon)
source:    pkts 5162 to-port payload 323195 from-port payload 2807321 (tcpdump on the pcap, tcp port 80)
source:    SYNs to port: 195
lo delta:  pkts 5362 bytes 3.46 MB                                    (/sys/class/net/lo/statistics)
```

- **Generator vs. spec (confirmed):** the byte counts match exactly, for connections and for
  request and response bytes. `generator_daemon` and `listener` execute the indifile faithfully.
- **Source vs. spec:** connections are close (199 vs. 195). Response bytes are 0.85× the source
  and request bytes 2.4×. The extracted REQ distribution has a few very large values (177997,
  twice) that are replayed. That is model and extraction behaviour, not something this setup changed.
- **Timing (confirmed bug, not fixed):** all generated sessions start at t≈0 (see caveat 1). Connections per second:
  generated `73 42 28 20 18 9 4 4 1`, source `16 12 18 22 31 28 46 14 1 7`.
- `http.pcap` (43 packets, 2 connections) extracts fine, but genjobs produces **0 sessions**. The driver stops at
  "no sessions". Use traces with at least tens of sessions.

Capturing on `lo` with tcpdump needs CAP_NET_RAW, which this user does not have.
Validation was therefore done with `strace` (exact bytes per syscall) and the lo interface
counters. To capture:

```bash
sudo tcpdump -i lo -w swing.pcap 'tcp port 20080'
```

Alternatively, run `sudo setcap cap_net_raw,cap_net_admin=eip $(which tcpdump)` once.

## 4. File formats (decoded from the code, confirmed by running)

- **`ports`**: `numports N`, followed by one line per port: `<port> tcp <NAME>`. NAME is used as the class name `<NAME>_like`.
- **`fileboth` / `file0` / `file1`**: tcpdump **3.9-style** text with the timestamp converted to seconds,
  for example `26227.311224 1.2.3.4.3372 > 5.6.7.8.80: S 951057939:951057939(0) win 8760 <mss 1460>`
  or `... : P 1:480(479) ack 1 win 9660` or `... : . ack 1 win 9660`. Direction (file0/file1)
  comes from the source MAC of the first packet (`tcpdump -e`). Only lines containing `ack` or `win`
  are kept, so in practice UDP is dropped.
- **`specs.all`**: blocks of `class <NAME>_like`, followed by `param_<X> fixed <v>`, `param_<X> randval min <a> max <b>`
  or `param_<X> file <specs_param_file> SEED <s>`. Parameters are REQ, RSP, numpairs, numconn, interRRE,
  interconn, numrre, transport, serverthink, userthink and port. The server port is fixed at
  **20080** for HTTP and 22222 for other TCP (from `makespecs.all`). Lines longer than 80 chars are cut by `fgets(...,80,...)`.
- **`specs_param_<X>_<port>_<fh>`**: first line N, then N integer samples (bytes, or ms for
  times), which are replayed round-robin from a random start index. For `sessstartcdf`,
  `clientdist` and `serverdist` the file holds `x y` CDF pairs.
- **`classes.cdf`**: `class <C>_like 1 1 1 <nsessions> <totaltime> <starttime>`, then `cdf <K>`, then K lines `x y`.
  Each x is an inter-session gap as a fraction of totaltime, in time order. y = i/n.
- **`tmpoutfile`** (genjobs): verbose debug text plus
  `GENERATE <C>_like 0 normal 1 reserved 0 normal_req 1 reserved_req 1 total offset <ms> ...` lines.
- **`cdfdir/inputforgeneric_<CLASS>`**: `client N` / list of vn names / `server M` / list of vn names / `cdf K` + client-dist
  pairs / `cdf K` + server-dist pairs / `ratio R`. The whole block is then repeated for the
  other dumbbell direction. Both halves are required: with only one half, `generic` loops forever.
- **hosts file** (`$SWINGHOME/bin/latest/hosts`): `client<vn> <ip> # on unknown`. The IP is what the generator connects to.
- **`timecommonfile`**: `GENERATE <C>_like vn<client> client vn<server> server TIME <offset_ms>`.
- **indifile** (`timecommonfile.new`, one line per session, this is what `generator_daemon` reads):
  `GENERATE sessid <id> <C>_like client <vn> TIME <offset_ms> numrre <R> RRE 1 NUMCONN <n> CONN 1 SERVER <ip> port <p> numpairs <k> TRANSPORT 1 REQ <b> serverthink <ms> RSP <b> brate 2222 [reqthink <ms> REQ ... ]* [interconn <ms> CONN 2 SERVER ...]* [interRRE <ms> RRE 2 NUMCONN ...]*`.
  All times are in ms (`TIMESCALEFACTOR 1000`). `brate` is always 2222 (hardcoded in `getparamvalue`).
- **`startlistenerfile`**: `<C>_like <server vn> <port> <transport>`, one line per connection; apply `sort -u`.
- **Wire protocol (TCP)**: the client sends `R <REQ> <serverthink> <RSP> <brate> [close] #`, padded with `'1'` up to REQ bytes.
  The server answers `RSP <n> # 111...` with RSP bytes in total. When REQ is shorter than the
  header, the client sends `<c> R ...`, where c = 'a'+floor(log2 RSP). In that case RSP is
  rounded to the middle of its power-of-2 bucket, unless that would lose more than 2000 bytes.
- `generator_daemon` arguments: `<indifile> <unix time to start> [pktsize] [REQTHINK] [INTERCONN] [INTERRRE]`.
  The last three take the form `TIMEStADDtFACTOR`, for example `0t0` or `1t0`, and scale the corresponding times.

## 5. Patches (all marked `PATCH 2026` / `GAMBIARRA` in the code)

| file | change | why |
|---|---|---|
| `scripts/tcpdump_modern2old` (new) | rewrites tcpdump 4.99 TCP lines into 3.9 syntax | Swing parses tcpdump **text**; the 4.x format (`Flags [S.], seq 1, ack 2, ...`) breaks every parser |
| `scripts/swing_trace_convert_2way_2_1way.sh` | pipe through `tcpdump_modern2old` | as above |
| `scripts/filterforconndata` | `strtonum(x)` → `x+0` | gawk-only function, but the script calls plain `awk` (mawk). Without the change the output is empty and so are all params |
| `src/genjobs.cc` | `return sess_generated;` at the end of `process_class_cdf` | missing return in a non-void C++ function is UB. g++ -O2 turned it into an infinite loop (24 GB of output) |
| `src/generic_class.cc` | `command[10]`, `this_class[10]` → `[256]` | stack smashing on genjobs' debug lines and on long class names |
| `src/repeattimecommonfile.c` | `malloc(len+4)` → `+5`; `thisparam/thiskind/thisfile/dummyseed` buffers → 256 | glibc FORTIFY abort. File names like `specs_param_REQ_80_Lgw` overflow `[20]` |
| `src/generator_daemon.c` | removed `free(vnservernum)` inside the per-pair loop | double free for connections with numpairs > 1 (abort on modern glibc) |
| `src/generator_daemon.c` | session/connection children: `_exit(0)` and no `fclose(indifile)` | with modern glibc, `fclose`/`exit` in a forked child lseeks the fd it shares with the parent. The parent then re-read the indifile forever (16k connections in 2 minutes instead of 199) |
| `scripts/swing_local_basic.sh` (new) | the driver described above | replaces the ModelNet/gexec orchestration |
| autotools outputs (`Makefile`, `config.*`, `src/.deps`) | regenerated by `./configure --prefix=$PWD/_install` | the committed ones pointed to `/home/anderson/Workspace/Cpp/Swingxficgenerator-0.3.1` |

The model and the parameter semantics were not changed.

## 6. Caveats / known issues

1. **Session arrivals in `genjobs` are broken (confirmed, left as is).** In `process_class_cdf`,
   `getx` is already scaled by `default_time` and is then multiplied by `default_time` again in the
   acceptance test. It is also computed as the *difference* of two consecutive gap values, while
   `getsessstartcdf` writes gaps, not a cumulative time. As a result, a session is accepted (almost) only
   when that difference is ≤ 0. Every `TIME` offset comes out negative (for example -795176), so
   every session starts at t=0, and the connections inside a session are spread only by
   interconn/interRRE. The session *count* is still right, because it is capped at
   1.1 × the number of sessions. Fixing this means choosing a semantics, which is a model decision
   left to the user. The debug print "will advance by cdfx[thisx]*default_time" suggests the
   intent was: advance by a random empirical gap.
2. No network emulation. ModelNet per-host RTT/bandwidth/loss is not reproduced, and loopback
   RTT is about 0. Stage 1 still estimates RTT, capacity and loss (see `<port>/rtt_*`, `plr*`,
   `capaestimatefile`) but nothing uses them. A next step could be `tc netem` on `lo` or veth
   pairs, both of which need root.
3. Only one port/class per run in the driver, TCP only. `othertcp` params are extracted but
   not generated. UDP lines are dropped in stage 0 by the original `grep "ack\|win"`.
4. File direction (file0/file1) is decided by MAC address. On gateway captures it can be very
   unbalanced (lan-gateway: 227 vs. 19009 lines), and the per-direction `HTTP0/HTTP1` classes then
   reflect that. The driver uses the bidirectional-agnostic `HTTP_like` class.
5. `repeattimecommonfile` reads `specs.all` and `hosts` from the paths compiled in at configure
   time, and the driver overwrites them on every run. Do not run two experiments at once.
6. Tiny traces (http.pcap) produce 0 sessions in genjobs.
7. Compiler warnings remain (`%ld` vs. `int`, and an embedded `\0` in format strings). The UDP
   path (`udp_req` with `int` fields printed via `%ld`) was not exercised.
