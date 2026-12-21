#!/bin/sh
# usage: iso_run.sh <dir-with-sources> <log> [unittest args...]  — nonprivileged, network-isolated, sanitized env
D="$1"; LOG="$2"; shift 2
S=$(mktemp -d /tmp/c1-scratch-XXXX); chmod 0777 "$S"; chmod -R a+rX "$D"
unshare -n setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all \
  env -i PATH=/usr/bin:/bin HOME=/nonexistent LANG=C.UTF-8 TMPDIR="$S" \
  /usr/bin/python3 -I -W error::ResourceWarning "$D/test_r31.py" "$@" > "$LOG" 2>&1
rc=$?; rm -rf "$S"; exit $rc
