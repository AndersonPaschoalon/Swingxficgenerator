"""
swing_plots.relabel
-------------------
Gives every IP address of an Ethernet capture its own MAC address:
02:00:<the four bytes of the IPv4 address>. A loopback capture has
00:00:00:00:00:00 on both sides, and Swing's stage 0
(swing_trace_convert_2way_2_1way.sh) splits the two directions by the
source MAC of each packet; without this step, it would put both
directions of a loopback capture in one file. Only the MAC fields change.

    python -m swing_plots.relabel <in.pcap> <out.pcap>
"""

import sys

import dpkt


def mac_of(ip_bytes: bytes) -> bytes:
    return b"\x02\x00" + ip_bytes


def relabel(in_path: str, out_path: str) -> int:
    count = 0
    with open(in_path, "rb") as fin, open(out_path, "wb") as fout:
        reader = dpkt.pcap.Reader(fin)
        if reader.datalink() != dpkt.pcap.DLT_EN10MB:
            raise ValueError(f"{in_path}: link type {reader.datalink()} is not Ethernet")
        writer = dpkt.pcap.Writer(fout, snaplen=reader.snaplen, linktype=dpkt.pcap.DLT_EN10MB)
        for ts, buf in reader:
            frame = dpkt.ethernet.Ethernet(buf)
            if isinstance(frame.data, dpkt.ip.IP):
                frame.src = mac_of(frame.data.src)
                frame.dst = mac_of(frame.data.dst)
                buf = bytes(frame)
            writer.writepkt(buf, ts)
            count += 1
    return count


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print(f"[relabel] {relabel(sys.argv[1], sys.argv[2])} packets -> {sys.argv[2]}")
