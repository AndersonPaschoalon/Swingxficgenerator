#!/bin/bash
# GAMBIARRA (2026) driver: pcap -> Swing extraction -> Swing generation on localhost.
# Replaces the ModelNet/gexec parts of swing_masterscript.sh / runswingexpt.sh
# with: 1 client vn (vn0 = 127.0.0.1) and 1 server vn (vn1 = 127.0.0.2), no
# emulated network (no per-host RTT/bw/loss). Everything else calls the
# original Swing binaries/scripts in the same order runswingexpt.sh does.
#
# Usage: swing_local_basic.sh <pcap> <workdir> [port=80] [class=HTTP] [seed=3335] [fh=Trace]
#   class must be one generic_class.cc knows (HTTP, SMTP, FTP, NNTP, P2P, HTTPS, ...)
# Build first with scripts/build_local.sh. SWINGHOME defaults to the install prefix
# this script lives in (<repo>/_install); its bin/ is prepended to PATH.
set -u
pcap=$(readlink -f "$1"); work=$2; port=${3:-80}; class=${4:-HTTP}; seed=${5:-3335}; fh=${6:-Trace}
export LC_ALL=C   # awk/printf must print '.' decimals (pt_BR locale breaks the CDFs)
SWINGHOME=${SWINGHOME:-$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)}
export SWINGHOME PATH="$SWINGHOME/bin:$PATH"
[ -x "$SWINGHOME/bin/genjobs" ] || { echo "ERROR: Swing not built (run scripts/build_local.sh)" >&2; exit 1; }
die() { echo "ERROR: $*" >&2; exit 1; }

mkdir -p "$work" && cd "$work" || die "workdir"
cp "$pcap" fileboth.dump
printf 'numports 1\n%s tcp %s\n' "$port" "$class" > ports

echo "== stage 0: pcap -> one-way text traces (file0/file1/fileboth)"
swing_trace_convert_2way_2_1way.sh fileboth.dump > stage0.log 2>&1 || die "stage 0"
echo "== stage 1: extract user/app params (specs.all.$fh, $port/specs_param_*)"
swing_extractuserappnwparams.sh "$fh" Swing > stage1.log 2>&1 || die "stage 1"
[ -s "$port/specs_param_REQ_${port}_${fh}" ] || die "no params extracted for port $port"
totaltime=$( (head -n 1 fileboth; tail -n 1 fileboth) | awk '{ if(NR==1) st=$1; else printf "%d\n", $1-st }')
starttime=$(head -n 1 fileboth | awk '{ printf "%4f\n", $1 }')
[ "$totaltime" -ge 1 ] || totaltime=1

echo "== stage 2: sessions -> timecommonfile -> indifiles (duration ${totaltime}s)"
mkdir -p expt/cdfdir expt/indifiles && cd expt || die "expt"
cp ../"$port"/specs_param_* ../othertcp/specs_param_* . 2>/dev/null
cp ../specs.all."$fh" specs.all
makeclasses.cdf . "$port" "$fh" "${class}_like" "$totaltime" "$starttime" > classes.cdf
genjobs classes.cdf $((totaltime*1000)) 1 1 "$seed" 1 1.0 > tmpoutfile || die genjobs
# inputforgeneric_<CLASS>: what script3_startfromspecsgen.sh writes, but with a
# single client vn0 and a single server vn1 (dumbbell format needs both halves)
half() {
	echo "client 1"; echo "vn0 "; echo "server 1"; echo "vn1 "
	echo "cdf $(wc -l < specs_param_clientdist_${port}_${fh})"; cat specs_param_clientdist_${port}_${fh}
	echo "cdf $(wc -l < specs_param_serverdist_${port}_${fh})"; cat specs_param_serverdist_${port}_${fh}
}
{ half; echo "ratio 1.000"; half; } > cdfdir/inputforgeneric_${class}
generic tmpoutfile "$seed" 1 -class "$class" cdfdir/inputforgeneric_${class} | grep -v UDP > timecommonfile
[ -s timecommonfile ] || die "genjobs/generic produced no sessions (see expt/tmpoutfile; tiny traces with <~10 sessions hit this)"
cp timecommonfile timecommonfile.bak
# repeattimecommonfile reads SPECSFILE / HOSTSFILE from paths compiled in via configure --prefix
mkdir -p "$SWINGHOME/bin/latest"
printf 'client0 127.0.0.1 # on unknown\nclient1 127.0.0.2 # on unknown\n' > "$SWINGHOME/bin/latest/hosts"
cp specs.all "$SWINGHOME/specs.all"
repeattimecommonfile timecommonfile 1 $((totaltime*1000)) "$seed" > repeat.log 2>&1 || die repeattimecommonfile
awk '/GENERATE/{ print > "indifiles/indifile.vn"$6 }' timecommonfile.new   # = analysetimecommonfile
[ -s indifiles/indifile.vn0 ] || die "no sessions generated"

echo "== stage 3: run listener(s) + generator_daemon on localhost"
L=/sys/class/net/lo/statistics; rp0=$(cat $L/rx_packets); rb0=$(cat $L/rx_bytes)
lpids=""
for lp in $(sort -u startlistenerfile | awk '{ print $3":"$1":"$4 }'); do
	IFS=: read -r p c t <<< "$lp"
	listener -p "$p" -c "$c" -t "$t" -m 1448 >> listener.log 2>&1 &
	lpids="$lpids $!"
done
sleep 1
t0=$(date +%s.%N)
timeout $((totaltime*5+60)) strace -f -ttt -qq -e trace=connect,sendto,recvfrom -o gen.strace \
	generator_daemon indifiles/indifile.vn0 "$(date +%s)" 1448 > gen.log 2>&1
rc=$?
t1=$(date +%s.%N)
sleep 2
kill $lpids 2>/dev/null; pkill -u "$(id -u)" -f '^listener -p ' 2>/dev/null   # forked per-conn children
echo "generator_daemon rc=$rc elapsed=$(echo "$t1 - $t0" | bc)s"
echo "lo delta: pkts=$(( $(cat $L/rx_packets)-rp0 )) bytes=$(( $(cat $L/rx_bytes)-rb0 )) (includes any other lo traffic)"
awk '{ for(i=1;i<=NF;i++){ if($i=="REQ") q+=$(i+1); if($i=="RSP") r+=$(i+1); if($i=="CONN") c++ } }
	END { print "spec:      sessions", NR, "conns", c, "REQ bytes", q, "RSP bytes", r }' timecommonfile.new
awk '/connect\(/{ c++ } /sendto(\(| resumed).*= [0-9]+$/{ s+=$NF } /recvfrom(\(| resumed).*= [0-9]+$/{ r+=$NF }
	END { print "generated: connects", c, "client sent", s, "client recv", r }' gen.strace
tcpdump -nn -r ../fileboth.dump "tcp port $port" 2>/dev/null | awk -v p="$port" '{ n++; l=0
	if (match($0,/length [0-9]+/)) l=substr($0,RSTART+7,RLENGTH-7)+0
	split($5,d,"."); if (d[5]==p":") q+=l; else r+=l }
	END { print "source:    pkts", n, "to-port payload", q, "from-port payload", r }'
tcpdump -nn -r ../fileboth.dump "tcp dst port $port and tcp[tcpflags]&tcp-syn!=0 and tcp[tcpflags]&tcp-ack==0" 2>/dev/null | wc -l | sed 's/^/source:    SYNs to port: /'
