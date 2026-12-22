# Swingxficgenerator


This is a re-upload for the Swing Traffic Generator. Its official homepage is located [**HERE**](https://cseweb.ucsd.edu/~kvishwanath/Swing/). 

The swing traffic generator is a tool used in the publication *Swing: Realistic and Responsive Network Traffic Generation*. But the original source code has a compilation error, and I fixed it.

I tried to contact the author some times by email, but with no response. If the author, or anyone related with the project find this repository, please, contact me. 

Since the Author [**Kashi Venkatesh Vishwanath**](AUTHORS) allowed to redistribute the code, according to its [**LICENCE**](LICENSE) I decided publish it here, so anyone can use this tool.

The original readme file, with a quick introduction, can be found [**here**](README).

## Documentation

The original instructions assume the authors' cluster (ModelNet, gexec, NFS). On branch
`run/basic-scenario`, we run the original pipeline on a single modern Linux host instead, with
minimal patches. The reference documentation is in [`Docs/`](Docs/):

| Document | Content |
|---|---|
| [Docs/architecture.md](Docs/architecture.md) | the model, binaries and scripts, data file formats, wire protocol |
| [Docs/workflow.md](Docs/workflow.md) | the pipeline stages (pcap → params → specs → sessions → traffic), original vs. local |
| [Docs/setup.md](Docs/setup.md) | dependencies, build, environment, compiled-in paths, capture permissions |
| [Docs/basic-run.md](Docs/basic-run.md) | the tested scenario, results, patches and known issues |
| [Docs/technical-report/](Docs/technical-report/TechnicalReport.md) | technical report: every change and decision of the 2026 refactoring, and the experimental validation |
| [Experiments/](Experiments/README.md) | the validation experiment: energy plots and tables, as in the Swing paper |
| [Docs/paper/](Docs/paper/) | the Swing papers |
| [Docs/kanban/](Docs/kanban/) | project task board |
| [ReleaseNotes.md](ReleaseNotes.md) | version history |

## Build

We tested the build on Ubuntu (gcc 13, glibc 2.39, tcpdump 4.99). First, we install the
dependencies:

```bash
sudo apt install build-essential python3 tcpdump gawk bc strace
```

Then, from the repository root:

```bash
scripts/build_local.sh
```

The script configures with `--prefix=<repo>/_install`, builds and installs everything there.
Autotools are not needed. If `gawk` is missing, the script unpacks the Ubuntu package locally
into `<repo>/_deps/` (no sudo). All build outputs are gitignored. See
[Docs/setup.md](Docs/setup.md) for details.

## Running the basic scenario

The local driver runs the whole pipeline with one client and one server on localhost:

```bash
_install/bin/swing_local_basic.sh <pcap> <workdir> [port=80] [class=HTTP] [seed=3335] [filehandle=Trace]
```

The tested command, with the `lan-gateway-10s.pcap` trace from our `Pcaps` data repository, is:

```bash
_install/bin/swing_local_basic.sh <pcaps>/lan-gateway-10s.pcap work/lgw 80 HTTP 3335 Lgw
```

It ends with a summary; the specification and the generated traffic must agree exactly:

```
spec:      sessions 63 conns 177 REQ bytes 748221 RSP bytes 2224144
generated: connects 177 client sent 748221 client recv 2224144
```

The driver needs no root privilege. To also capture the generated traffic into
`<workdir>/expt/swing.pcap`, we set `SWING_CAPTURE=1`; the driver then runs the generation
inside its own user and network namespaces, where it may capture without root:

```bash
SWING_CAPTURE=1 _install/bin/swing_local_basic.sh <pcaps>/lan-gateway-10s.pcap work/lgw 80 HTTP 3335 Lgw
```

Results, patches and known issues are in [Docs/basic-run.md](Docs/basic-run.md). The
validation experiment of the technical report (energy plots and tables, as in the Swing paper)
runs with `Experiments/run_lgw_http.sh <pcaps>` ([Experiments/README.md](Experiments/README.md)).

If you use **Swingxficgenerator** in any work, please, cite the original paper. I also recomment the reading for a deeper undertanding of the tool.

> **Plain Text**
> > K. V. Vishwanath and A. Vahdat, "Swing: Realistic and Responsive Network Traffic Generation," in IEEE/ACM Transactions on Networking, vol. 17, no. 3, pp. 712-725, June 2009, doi: 10.1109/TNET.2009.2020830.

> **BibTeX**
>> `@ARTICLE{4914755,
  author={Vishwanath, Kashi Venkatesh and Vahdat, Amin},
  journal={IEEE/ACM Transactions on Networking}, 
  title={Swing: Realistic and Responsive Network Traffic Generation}, 
  year={2009},
  volume={17},
  number={3},
  pages={712-725},
  doi={10.1109/TNET.2009.2020830}}`


I used this paper in my master thesis and on its paper, so I'm really greatefull for his work. 


My thesis can be found here:
[SIMITAR: synthetic and realistic network traffic generation](http://repositorio.unicamp.br/acervo/detalhe/1090415?guid=1657351507677&returnUrl=%2fresultado%2flistar%3fguid%3d1657351507677%26quantidadePaginas%3d1%26codigoRegistro%3d1090415%231090415&i=1)

And my article "**Automated Selection of Inter-Packet Time Models Through Information Criteria**" here:

> **Plain Text**
>> A. d. S. Paschoalon and C. E. Rothenberg, "Automated Selection of Inter-Packet Time Models Through Information Criteria," in IEEE Networking Letters, vol. 1, no. 2, pp. 56-59, June 2019, doi: 10.1109/LNET.2019.2905364.
> 
>**BibTeX**
>> @ARTICLE{8667676,
  author={Paschoalon, Anderson dos Santos and Rothenberg, Christian Esteve},
  journal={IEEE Networking Letters}, 
  title={Automated Selection of Inter-Packet Time Models Through Information Criteria}, 
  year={2019},
  volume={1},
  number={2},
  pages={56-59},
  doi={10.1109/LNET.2019.2905364}}










