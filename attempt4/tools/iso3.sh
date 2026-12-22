#!/bin/sh
# D06-C C-1 Rev2 attempt-2 wrapper. usage: iso3.sh <srcdir> <outdir> <tools> [selection...]
# One fresh network namespace; inside it, as uid/gid 65534 with no groups, no capabilities and NoNewPrivs, EACH Python
# process is started by `env -i` with exactly PATH, HOME, LANG and TMPDIR (no shell PWD): first preflight3.py (no
# project code); only if it exits 0, the runner. stdout/stderr of each step go to separate files.
# Exit: the runner's exit code; 4 = preflight failed (runner not started); 5 = wrapper error.
set -u
D="$1"; O="$2"; T="$3"; shift 3
S=$(mktemp -d /tmp/c2-scratch-XXXXXX) || exit 5
chmod 0777 "$S"; chmod -R a+rX "$D"; cp "$T/runner2.py" "$T/preflight3.py" "$S/" && chmod a+r "$S/runner2.py" "$S/preflight3.py" || exit 5
PARENT_NS=$(readlink /proc/self/ns/net)
unshare -n setpriv --reuid=65534 --regid=65534 --clear-groups --no-new-privs --inh-caps=-all --bounding-set=-all \
  env -i PATH=/usr/bin:/bin \
  sh -c 's="$1"; n="$2"; d="$3"; shift 3
         env -i PATH=/usr/bin:/bin HOME=/nonexistent LANG=C.UTF-8 TMPDIR="$s" \
           /usr/bin/python3 -I -S "$s/preflight3.py" "$n" "$s" "$s/preflight.json" >"$s/preflight.stdout" 2>"$s/preflight.stderr" || exit 4
         exec env -i PATH=/usr/bin:/bin HOME=/nonexistent LANG=C.UTF-8 TMPDIR="$s" \
           /usr/bin/python3 -I -W error::ResourceWarning "$s/runner2.py" "$d" "$s/out.json" "$@" >"$s/runner.stdout" 2>"$s/runner.stderr"' \
  _ "$S" "$PARENT_NS" "$D" "$@"
rc=$?
mkdir -p "$O" && for f in preflight.json preflight.stdout preflight.stderr out.json runner.stdout runner.stderr; do
  [ -f "$S/$f" ] && cp "$S/$f" "$O/$f"; done
rm -f "$S/runner2.py" "$S/preflight3.py" "$S/preflight.json" "$S/preflight.stdout" "$S/preflight.stderr" "$S/out.json" \
      "$S/runner.stdout" "$S/runner.stderr"
LEFT=$(ls -A "$S" | tr '\n' ' '); echo "$LEFT" > "$O/scratch-leftovers.txt"; rm -rf "$S"
exit $rc
