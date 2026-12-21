#!/bin/sh
# usage: iso_py.sh <srcdir> <stdout-log> <runner.py> <json-out> [selection...] — nonprivileged, network-isolated, sanitized
D="$1"; LOG="$2"; RUN="$3"; OUT="$4"; shift 4
S=$(mktemp -d /tmp/c1-scratch-XXXX); chmod 0777 "$S"; chmod -R a+rX "$D"; cp "$RUN" "$S/runner.py"; chmod a+r "$S/runner.py"
unshare -n setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all \
  env -i PATH=/usr/bin:/bin HOME=/nonexistent LANG=C.UTF-8 TMPDIR="$S" \
  sh -c 'echo "uid=$(id -u) $(grep -E "^(CapEff|CapBnd|NoNewPrivs)" /proc/self/status | tr "\t\n" "  ")"; exec /usr/bin/python3 -I -W error::ResourceWarning "$@"' _ \
  "$S/runner.py" "$D" "$S/out.json" "$@" > "$LOG" 2>&1
rc=$?; cp "$S/out.json" "$OUT" 2>/dev/null; rm -rf "$S"; exit $rc
