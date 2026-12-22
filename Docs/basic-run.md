# Basic run: one client and one server on localhost

This document records the scenario we tested on branch `run/basic-scenario`: the
original Swing pipeline, end to end, from a pcap to traffic on loopback. Only the
parts that need ModelNet or gexec are replaced; everything else uses the original
binaries and scripts with the small patches of Section 5. The build is in
[setup.md](setup.md), and the stages of the driver are in [workflow.md](workflow.md).

Status (2026-12-21): **works end to end** for TCP/HTTP on `lan-gateway-10s.pcap`,
on Ubuntu with gcc 13, glibc 2.39 and tcpdump 4.99.

## 1. Commands

```bash
scripts/build_local.sh
_install/bin/swing_local_basic.sh <pcaps>/lan-gateway-10s.pcap work/lgw 80 HTTP 3335 Lgw
#                                 <pcap>                        <workdir> <port> <class> <seed> <filehandle>
```

`<pcaps>` is the directory that holds the test traces (the `Pcaps` data
repository); the trace is not part of this repository. The driver needs no root
privilege. `work/` is gitignored.

## 2. Results (`lan-gateway-10s.pcap`, port 80, seed 3335)

```
generator_daemon rc=0 elapsed=13.27s           (trace duration 9-10 s)
spec:      sessions 63 conns 177 REQ bytes 748221 RSP bytes 2224144   (timecommonfile.new)
generated: connects 177 client sent 748221 client recv 2224144         (strace of generator_daemon)
source:    pkts 5162 to-port payload 323195 from-port payload 2807321 (tcpdump on the pcap, tcp port 80)
source:    SYNs to port: 195
lo delta:  pkts 4992 bytes 3.23 MB                                    (/sys/class/net/lo/statistics)
```

The elapsed time and the loopback counters vary from run to run; the spec and
generated lines are deterministic for a given seed.

- **Generator vs. specification (confirmed):** the byte counts match exactly, for
  connections and for request and response bytes. `generator_daemon` and
  `listener` execute the indifile faithfully.
- **Source vs. specification:** the number of sessions is close (63 vs. the 61
  that stage 1 found in the trace), and so is the number of connections (177 vs.
  195 SYNs). Response bytes are 0.79× the source and request bytes 2.3×. The extracted REQ
  distribution has a few very large values (177997, twice) that are replayed.
  This is model and extraction behaviour, not something our setup changed.
- **Timing:** sessions now start over the whole duration of the trace (0 to
  8.9 s), drawn from the inter-session times of the source (see Section 6,
  item 1). Connections per second, counted from the first one: generated
  `22 19 22 12 10 23 24 24 13 8`, source `17 12 19 21 31 28 47 12 4 4`. Before
  the fix, all sessions started at t≈0 and the generated series was
  `73 42 28 20 18 9 4 4 1`.
- `http.pcap` (43 packets, 2 connections) is extracted correctly, but `genjobs`
  produces **0 sessions**, and the driver stops with "no sessions". We should use
  traces with at least tens of sessions.

## 3. Capturing the generated traffic

Without a capture, the driver validates the run with `strace` (exact bytes per
system call) and with the loopback counters.

To capture the generated traffic as a pcap, we set `SWING_CAPTURE=1`. No root
privilege is needed: the driver runs stage 3 inside new user and network
namespaces (`unshare -rn`), where it may run tcpdump on a private loopback
interface that carries only Swing's traffic. That loopback has an MTU of 1500
bytes and no segmentation offload, so the capture holds Ethernet-sized packets.
The capture is written to `<workdir>/expt/swing.pcap`:

```bash
SWING_CAPTURE=1 _install/bin/swing_local_basic.sh <pcaps>/lan-gateway-10s.pcap work/lgw 80 HTTP 3335 Lgw
```

The server port is 20080 for HTTP and 22222 for other classes. This requires
unprivileged user namespaces, which most distributions allow; where they are
disabled, we can still capture on the host's loopback with
`sudo tcpdump -i lo -w swing.pcap 'tcp port 20080'`, started before the driver.
The technical report ([technical-report/TechnicalReport.md](technical-report/TechnicalReport.md),
Section 3.6) explains the design.

## 4. Smoke test of the listener alone

To check the server side without the rest of the pipeline, we can start a
listener and send one control message by hand (protocol in
[architecture.md](architecture.md), Section 4.2):

```bash
_install/bin/listener -p 20080 -c HTTP_like -t 1 &
sleep 1
python3 -c "
import socket
s = socket.create_connection(('127.0.0.1', 20080))
s.sendall(b'R 5 0 500 22222 close #')
data = b''
while len(data) < 500:
    chunk = s.recv(65536)
    if not chunk: break
    data += chunk
print(len(data), data[:20])
"
kill %1
```

The expected output is `500 b'RSP 500 # 1111111111'`. REQ must not exceed the
length of the message (here 5 ≤ 23 bytes); otherwise the listener waits for more
bytes and never answers.

## 5. Patches

All patches are marked `PATCH 2026` or `GAMBIARRA` in the code.

| File | Change | Why |
|---|---|---|
| `scripts/tcpdump_modern2old` (new) | rewrites tcpdump 4.99 TCP lines into the 3.9 syntax | Swing parses tcpdump **text**; the 4.x format (`Flags [S.], seq 1, ack 2, ...`) breaks every parser |
| `scripts/swing_trace_convert_2way_2_1way.sh` | pipes through `tcpdump_modern2old` | as above |
| `scripts/filterforconndata` | `strtonum(x)` → `x+0` | gawk-only function, but the script calls plain `awk` (mawk). Without the change the output is empty, and so are all parameters |
| `src/genjobs.cc` | `return sess_generated;` at the end of `process_class_cdf` | a missing return in a non-void C++ function is undefined behaviour. g++ -O2 turned it into an infinite loop (24 GB of output) |
| `src/genjobs.cc` | session arrivals in `process_class_cdf`: the next session starts one sampled inter-session gap after the previous one | every session started at t = 0 (Section 6, item 1) |
| `src/generic_class.cc` | `command[10]`, `this_class[10]` → `[256]` | stack smashing on the debug lines of `genjobs` and on long class names |
| `src/repeattimecommonfile.c` | `malloc(len+4)` → `+5`; `thisparam`/`thiskind`/`thisfile`/`dummyseed` buffers → 256 | glibc FORTIFY abort: file names such as `specs_param_REQ_80_Lgw` overflow `[20]` |
| `src/generator_daemon.c` | removed `free(vnservernum)` inside the per-pair loop | double free for connections with numpairs > 1 (abort on modern glibc) |
| `src/generator_daemon.c` | session/connection children: `_exit(0)` and no `fclose(indifile)` | with modern glibc, `fclose`/`exit` in a forked child moves the file offset it shares with the parent. The parent then re-read the indifile forever (16k connections in 2 minutes instead of 199) |
| `scripts/swing_local_basic.sh` (new) | the local driver ([workflow.md](workflow.md)) | replaces the ModelNet/gexec orchestration |
| `scripts/build_local.sh` (new) | reproducible build into `<repo>/_install` ([setup.md](setup.md)) | replaces the manual configure/make steps |
| autotools outputs (`Makefile`, `config.*`, `stamp-h1`, `src/.deps`) | removed from git and gitignored | they embed the absolute `--prefix` of whoever ran configure (the old ones pointed to another author's machine) |

The model and the parameter semantics were not changed.

## 6. Known issues and caveats

1. **Session arrivals in `genjobs` (fixed in v0.4.0.0).** In the original
   `process_class_cdf`, `getx` was already scaled by `default_time` and was then
   multiplied by `default_time` again in the acceptance test. It was also
   computed as the *difference* of two consecutive gap values, while
   `getsessstartcdf` writes gaps, not a cumulative time. As a result, a session
   was accepted (almost) only when that difference was ≤ 0. Every `TIME` offset
   came out negative (for example -795176), so every session started at t = 0,
   and the connections inside a session were spread only by interconn and
   interRRE. The SIGCOMM'06 paper (Section 4) states the intent: session start
   times are generated "according to the distribution of inter-session times
   measured in the original trace". The paper does not detail the algorithm,
   so we adopted the simplest reading, which the original debug print ("will
   advance by cdfx[thisx]*default_time") also suggests: the next session starts
   one gap after the previous one, with the gap drawn from the empirical
   inter-session distribution and scaled by the trace duration. The gap is still
   divided by `NUMSESSION_TIMES` (and `PRCHTTP` for HTTP), as in the original
   code, so that scaling the number of sessions keeps the duration. Generation
   stops at the end of the trace duration or at 1.1 × the number of sessions,
   whichever comes first. This is our assumption, not the authors' code.
2. **No network emulation.** ModelNet per-host RTT, bandwidth and loss are not
   reproduced, and loopback RTT is about 0. Stage 1 still estimates RTT, capacity
   and loss (see `<port>/rtt_*`, `plr*`, `capaestimatefile`), but nothing uses
   them. A next step could be `tc netem` on `lo` or on veth pairs, both of which
   need root.
3. **One port/class per run, TCP only.** `othertcp` parameters are extracted but
   not generated. UDP lines are dropped in stage 0 by the original
   `grep "ack\|win"`.
4. **Direction by MAC address.** The split into file0/file1 is decided by the
   source MAC address. On gateway captures it can be very unbalanced
   (lan-gateway: 227 vs. 19009 lines), and the per-direction `HTTP0`/`HTTP1`
   classes reflect that. The driver uses the direction-agnostic `HTTP_like` class.
5. **No concurrent runs.** `repeattimecommonfile` reads `specs.all` and `hosts`
   from the paths compiled in at configure time, and the driver overwrites them on
   every run ([setup.md](setup.md), Section 3).
6. **Tiny traces** (for example `http.pcap`) produce 0 sessions in `genjobs`.
7. **Compiler warnings remain** (`%ld` vs. `int`, and an embedded `\0` in format
   strings). The UDP path (`udp_req` with `int` fields printed with `%ld`) was not
   exercised and may misbehave on 64-bit systems.
8. **`serverthink` is not applied** by the TCP listener (the sleep is commented
   out). This has no effect today, because stage 1 writes `serverthink fixed 0`.
9. **Requests inflated in connections without a handshake (open).** When a
   connection started before the capture, stage 1 may record the rest of a
   response as a second request. In `lan-gateway-10s.pcap`, two such requests
   of 177997 bytes hold 48% of the extracted request bytes, so Swing sends about
   twice the request bytes of the trace. We did not find out whether this comes
   from the original extraction or from `tcpdump_modern2old`. See the technical
   report, Sections 4.4.2 and 4.5.
