# Swingxficgenerator release notes

## Version [v0.4.0.1](https://github.com/AndersonPaschoalon/Swingxficgenerator/releases/tag/v0.4.0.1)

#### Summary

Maintenance release after the merge and tag of v0.4.0.0: it updates the
release notes and the project kanban. The code and its behavior are the same
as in v0.4.0.0, and so are the known issues.

#### Major changes

- None.

#### Minor changes

- None.

#### Features

- None.

#### Fixes

- Release notes of v0.4.0.0: the summary no longer says that the version is
  untagged, and it points to the technical report.
- Kanban: the review and integration card of the v0.4.0.0 branch is done.

----

## Version [v0.4.0.0](https://github.com/AndersonPaschoalon/Swingxficgenerator/releases/tag/v0.4.0.0)

#### Summary

Swing runs end to end again on a modern Linux: from a pcap, it extracts the
model parameters and generates real TCP/HTTP traffic on localhost. The
extraction and the generation are Swing's own; two labeled stand-ins replace
the parts of the original testbed we do not have (ModelNet and gexec). The
build is reproducible from a fresh clone, with no versioned absolute paths.
Known issues: the driver handles one port (class) per run and TCP only; RTT,
capacity and loss are extracted but not emulated; in connections that started
before the capture, the extraction counts part of a response as a request,
which inflates the request bytes. See `Docs/basic-run.md` and the technical report in
`Docs/technical-report/`.

#### Major changes

- None.

#### Minor changes

- Swing runs on a single modern Linux host. `scripts/swing_local_basic.sh`
  runs the whole pipeline (pcap, parameters, traffic) on localhost, replacing
  the ModelNet/gexec orchestration of the original testbed; hosts are mapped
  to loopback addresses.
- The version is declared once, in `configure.ac` (`0.4.0.0`); the README
  title no longer repeats it.

#### Features

- `scripts/tcpdump_modern2old`: converts the text output of tcpdump 4.x to the
  3.9 syntax that Swing parses.
- `scripts/build_local.sh`: configures, builds and installs Swing into
  `_install/` inside the clone. When the system has no gawk, it downloads one
  into `_deps/` with `apt-get download` (no root needed).
- Documentation in `Docs/` (`setup.md`, `architecture.md`, `workflow.md`,
  `basic-run.md`), with the build and run instructions in the README, the
  original papers in `Docs/paper/` and the project kanban in `Docs/kanban/`.
- `SWING_CAPTURE=1` in `swing_local_basic.sh` captures the generated traffic
  into `<workdir>/expt/swing.pcap` without root privilege: the generation runs
  inside its own user and network namespaces, on an Ethernet-like loopback.
- `Experiments/`: the validation pipeline (energy plots of byte and packet
  arrivals, and tables of traffic and model parameters, as in the Swing paper),
  adapted from OpenLiTGen's `Analysis/`, with `run_lgw_http.sh`, which runs the
  whole experiment on `lan-gateway-10s.pcap`.
- Technical report (`Docs/technical-report/TechnicalReport.md`): every change
  and decision of this version, and the experimental validation.

#### Fixes

- The configure outputs (`config.h`, `config.status`, `config.log`, the
  generated Makefiles, `src/.deps`) were versioned and pointed to absolute
  paths of an old machine. They are no longer versioned (see `.gitignore`).
- `genjobs`: a missing `return` (undefined behavior) became an infinite loop
  with modern g++.
- `genjobs`: every session start offset was negative, so all sessions started
  at `t = 0`. Session start times now follow the inter-session times of the
  original trace, as the SIGCOMM'06 paper describes; the paper does not give
  the algorithm, and our reading is documented in `Docs/basic-run.md`.
- `build_local.sh`: once gawk is installed on the system, the local gawk
  wrapper of an earlier build is removed, so the system gawk is used.
- `generic_class` and `repeattimecommonfile`: stack buffer overflows (the
  latter aborted under `_FORTIFY_SOURCE`).
- `generator_daemon`: a double free; the child processes now call `_exit`
  and no longer close the shared `indifile`.
- `filterforconndata`: `strtonum` replaced with `x+0`, so that it also runs
  under mawk.

----

## Version [v0.3.2.0](https://github.com/AndersonPaschoalon/Swingxficgenerator/tree/da29e419256ed5aba190cdd5d09f17a281be65ab)

#### Summary

Swing imported into this repository (2022-07-09) with fixes so that it
compiles. Not tagged; the link points to the last commit of this version.

#### Major changes

- None.

#### Minor changes

- None.

#### Features

- None.

#### Fixes

- Fixed some compilation errors.

----

## Version [v0.3.1.0](https://github.com/AndersonPaschoalon/Swingxficgenerator/tree/985cf36f2754fc411a39fc3baf09482845fd9fb0)

#### Summary

The original Swing beta release (2008-09-19), by its original authors (see
`AUTHORS`). Not tagged; the link points to the commit that imported it into
this repository.

#### Major changes

- None.

#### Minor changes

- None.

#### Features

- None.

#### Fixes

- None.

----

## Template for new entries

The rules of this file (version numbers, sections, layout) are in the
release notes style of our projects. A new version copies the template
below to the top of the file.

```markdown
## Version [vX.Y.Z.W](link-to-the-tag)

#### Summary

One short paragraph: what this release is about. Known issues, if any.

#### Major changes

- Changes listed here increment X.
- From v1 on: changes that break the API or the behavior.
- The v1 milestone: the release that sets the API and the behavior in
  stone ("this is already a stable application"). It moves the version
  from v0.* to v1.

#### Minor changes

- Changes listed here increment Y.
- Business-level changes that required internal refactoring.
- New API parameters that keep backward compatibility.
- Any API change before v1: in a v0.* version, an API change increments
  Y, not X.

#### Features

- Changes listed here increment Z.
- New functionality or improvements that require no refactoring.

#### Fixes

- Changes listed here increment W.
- No new feature, behavior or business logic: only fixes to something
  that is broken, or might break. A fix may still require refactoring.
```

A section with no changes keeps its heading and lists `None.`. The newest
version is always at the top, previous entries are never removed, and
entries are separated by `----`.
