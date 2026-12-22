"""
swing_plots.extract
-------------------
Stage 1: reads every capture and writes one CSV per capture, with one row
per TCP packet of the modeled application:

    arrival_time  seconds since the first kept packet of the capture
    size          IP total length, in bytes (headers included, link layer
                  excluded, so that Ethernet and loopback captures compare)
    direction     0 if sent to the server port, 1 if sent from it

Captures may be pcap or pcapng. Packets of other ports or protocols are dropped: Swing models one
application (class) at a time, so we compare only that application's
traffic in the source capture.
"""

import csv
from pathlib import Path
from typing import List, Optional, Tuple

import dpkt

from .config import ExperimentConfig

RAW_CSV_FIELDNAMES = ["arrival_time", "size", "direction"]

DLT_EN10MB = 1
DLT_RAW = 101
DLT_LINUX_SLL = 113


def _ip_of(datalink: int, buf: bytes) -> Optional[dpkt.ip.IP]:
    if datalink == DLT_EN10MB:
        frame = dpkt.ethernet.Ethernet(buf)
    elif datalink == DLT_LINUX_SLL:
        frame = dpkt.sll.SLL(buf)
    elif datalink == DLT_RAW:
        return dpkt.ip.IP(buf)
    else:
        raise ValueError(f"unsupported link type {datalink}")
    return frame.data if isinstance(frame.data, dpkt.ip.IP) else None


PCAPNG_MAGIC = b"\x0a\x0d\x0d\x0a"


def open_reader(f):
    """pcap or pcapng (for example, captures saved by Wireshark), by magic number."""
    magic = f.read(4)
    f.seek(0)
    return dpkt.pcapng.Reader(f) if magic == PCAPNG_MAGIC else dpkt.pcap.Reader(f)


def read_packets(pcap_path: Path, server_port: int) -> List[Tuple[float, int, int]]:
    rows = []
    first_ts = None
    with open(pcap_path, "rb") as f:
        reader = open_reader(f)
        datalink = reader.datalink()
        for ts, buf in reader:
            try:
                ip = _ip_of(datalink, buf)
            except (dpkt.dpkt.UnpackError, IndexError):
                continue
            if ip is None or not isinstance(ip.data, dpkt.tcp.TCP):
                continue
            tcp = ip.data
            if tcp.dport == server_port:
                direction = 0
            elif tcp.sport == server_port:
                direction = 1
            else:
                continue
            if first_ts is None:
                first_ts = ts
            rows.append((float(ts - first_ts), int(ip.len), direction))
    return rows


def run_extract_stage(experiment: ExperimentConfig) -> None:
    for source in experiment.all_sources():
        for run, pcap_text in enumerate(source.pcaps):
            pcap_path = experiment.resolve_path(pcap_text)
            if not pcap_path.is_file():
                raise FileNotFoundError(f"[{experiment.experiment_name}] pcap not found for '{source.name}': {pcap_path}")
            rows = read_packets(pcap_path, source.server_port)
            out = experiment.raw_csv_path(source, run)
            out.parent.mkdir(parents=True, exist_ok=True)
            with open(out, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(RAW_CSV_FIELDNAMES)
                writer.writerows(rows)
            print(f"[extract] {source.name} run {run}: {pcap_path.name} -> {out.name} ({len(rows)} packets)")


def read_raw_csv(path: Path) -> List[Tuple[float, int, int]]:
    if not path.is_file():
        raise FileNotFoundError(f"raw CSV not found: {path}. Run the 'extract' stage first.")
    with open(path, newline="") as f:
        return [(float(r["arrival_time"]), int(r["size"]), int(r["direction"])) for r in csv.DictReader(f)]
