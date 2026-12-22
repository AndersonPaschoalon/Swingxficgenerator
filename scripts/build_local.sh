#!/bin/bash
# GAMBIARRA (2026): reproducible local build of Swing into <repo>/_install.
# No absolute path is stored in the repository: configure is run here, with the
# prefix derived from this script's location, so config.h / Makefiles are
# generated per checkout (they are gitignored).
#
# Usage: scripts/build_local.sh
# Then:  export SWINGHOME=<repo>/_install PATH=<repo>/_install/bin:$PATH
set -eu
REPO=$(cd "$(dirname "$(readlink -f "$0")")/.." && pwd)
PREFIX="$REPO/_install"
cd "$REPO"

# The committed autotools inputs were made by automake-1.8. Refresh timestamps so
# make does not try to re-run aclocal/automake (not installed on modern systems).
touch aclocal.m4; sleep 1
touch configure Makefile.in src/Makefile.in scripts/Makefile.in config.h.in

# --prefix matters: SPECSFILE, HOSTSFILE, STARTLISTENERFILENAME and ERRFILECONNFORKS
# are compiled into config.h as paths under the prefix.
./configure --prefix="$PREFIX"
make
make install

# gawk: some extraction scripts call `gawk` explicitly; Ubuntu ships only mawk.
# Use the system gawk if present, otherwise unpack the distro package locally
# (no sudo, nothing installed system-wide) into <repo>/_deps/gawk.
# The search skips $PREFIX/bin, so that our own wrapper is not taken for a
# system gawk; once gawk is installed, a wrapper left by an earlier build goes.
SYSPATH=$(printf '%s' "$PATH" | tr ':' '\n' | grep -vxF "$PREFIX/bin" | paste -sd: -)
if PATH="$SYSPATH" command -v gawk >/dev/null 2>&1; then
	rm -f "$PREFIX/bin/gawk"
else
	if [ ! -x "$REPO/_deps/gawk/usr/bin/gawk" ]; then
		tmp=$(mktemp -d)
		(cd "$tmp" && apt-get download gawk libsigsegv2 && for d in *.deb; do dpkg -x "$d" root; done)
		mkdir -p "$REPO/_deps"
		rm -rf "$REPO/_deps/gawk"
		mv "$tmp/root" "$REPO/_deps/gawk"
		rm -rf "$tmp"
	fi
	cat > "$PREFIX/bin/gawk" <<'EOF'
#!/bin/sh
# wrapper for the locally unpacked gawk (see scripts/build_local.sh)
D="$(dirname "$(readlink -f "$0")")/../../_deps/gawk"
LD_LIBRARY_PATH="$D/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}" exec "$D/usr/bin/gawk" "$@"
EOF
	chmod +x "$PREFIX/bin/gawk"
fi

echo
echo "Built into $PREFIX. Now run:"
echo "  export SWINGHOME=\"$PREFIX\" PATH=\"$PREFIX/bin:\$PATH\""
