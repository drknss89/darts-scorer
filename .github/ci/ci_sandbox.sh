#!/usr/bin/env bash
# Proposed location: .github/ci/ci_sandbox.sh on main (revision 23, option C). Run ONCE per job with sudo, by trusted
# code, BEFORE any third-party code. Creates the isolation the credential-free emulator jobs rely on; it does not
# prove it (ci_isolation_check.py does, as the sandbox user, and the job stops if it cannot).
#   sudo bash ci_sandbox.sh <runner-user> <trusted-checkout> <dest> --deny PATH... --src DIR...
#   (each --src directory is copied into <dest>; --deny paths must be unreadable to the sandbox user. Revision 25: the
#    isolation parameters are written to /opt/darts-ci/isolation.json, root-owned, for the in-namespace pre-check.)
# 1. a NEW unprivileged user darts-test: not in sudo/adm/docker/lxd/systemd-journal, no sudo rule;
# 2. the runner's home (workspace, _temp with the event payload, tool caches) made unreadable to other users;
# 3. production endpoints of the app sinkholed in /etc/hosts for the whole job (the tests need none of them);
# 4. the cloud metadata and wire-server addresses rejected for darts-test (iptables owner match);
# 5. revision 24: the trusted tools installed to /opt/darts-ci (root-owned, 0755/0644, every ancestor root-owned and not
#    writable by others; verified by trusted_path.py before every use); /var/lib/darts-ci (root, 0700) for private
#    command output; the trees under test copied to <dest> owned by darts-test (data only).
set -euo pipefail
RUNNER="$1"; TCI="$2"; DEST="$3"; shift 3
DENY=(); SRC=(); mode=""
for a in "$@"; do
  case "$a" in
    --deny) mode=deny;; --src) mode=src;;
    *) if [ "$mode" = deny ]; then DENY+=("$a"); elif [ "$mode" = src ]; then SRC+=("$a"); else echo "STOP: usage"; exit 2; fi;;
  esac
done
[ "${#DENY[@]}" -ge 1 ] && [ "${#SRC[@]}" -ge 1 ] || { echo "STOP: --deny and --src are required"; exit 2; }
U=darts-test
[ "$(id -u)" = 0 ] || { echo "STOP: must run as root"; exit 2; }
if id "$U" >/dev/null 2>&1; then echo "STOP: user $U already exists"; exit 2; fi
useradd --create-home --shell /bin/bash --user-group "$U"
for g in sudo adm docker lxd systemd-journal; do gpasswd -d "$U" "$g" >/dev/null 2>&1 || true; done
RH="$(getent passwd "$RUNNER" | cut -d: -f6)"; [ -n "$RH" ] && [ -d "$RH" ] || { echo "STOP: runner home unknown"; exit 2; }
chmod 0750 "$RH"
HOSTS="script.google.com script.googleusercontent.com api.emailjs.com
darts-scorer-c9db4.firebaseio.com darts-scorer-c9db4-default-rtdb.firebaseio.com darts-scorer-c9db4.firebaseapp.com darts-scorer-c9db4.web.app
darts-scorer-staging.firebaseio.com darts-scorer-staging-default-rtdb.firebaseio.com darts-scorer-security.firebaseio.com darts-scorer-security-default-rtdb.firebaseio.com
identitytoolkit.googleapis.com securetoken.googleapis.com firebasedatabase.googleapis.com firebase.googleapis.com firebasehosting.googleapis.com
iamcredentials.googleapis.com sts.googleapis.com oauth2.googleapis.com drknss89.github.io"
{ echo "# darts-ci sinkhole (revision 23)"; for h in $HOSTS; do echo "0.0.0.0 $h"; echo ":: $h"; done; } >> /etc/hosts
for ip in 169.254.169.254 168.63.129.16; do iptables -I OUTPUT -m owner --uid-owner "$U" -d "$ip" -j REJECT; done
ip6tables -I OUTPUT -m owner --uid-owner "$U" -d fd00:ec2::254 -j REJECT 2>/dev/null || true
[ -e /opt/darts-ci ] && { echo "STOP: /opt/darts-ci exists"; exit 2; }
install -d -o root -g root -m 0755 /opt/darts-ci
put() { [ -f "$1" ] && [ ! -L "$1" ] || { echo "STOP: trusted file missing or not regular"; exit 2; }; install -o root -g root -m 0644 "$1" "/opt/darts-ci/$2"; }
for f in "$TCI"/.github/ci/*; do put "$f" "$(basename "$f")"; done
put "$TCI/.github/ci-tests/targets.json" targets.json
[ -e "$TCI/.github/ci-tests/r0/package-lock.json" ] && put "$TCI/.github/ci-tests/r0/package-lock.json" r0-package-lock.json
[ -e "$TCI/.github/ci-tests/requirements.txt" ] && put "$TCI/.github/ci-tests/requirements.txt" requirements.txt
install -d -o root -g root -m 0700 /var/lib/darts-ci
TREES=(); for src in "${SRC[@]}"; do TREES+=("$DEST/$(basename "$src")"); done
python3 -I -c 'import json, sys; u, n = int(sys.argv[1]), int(sys.argv[2]); a = sys.argv[3:]
json.dump({"runner_uid": u, "deny": a[:n], "trees": a[n:]}, open("/opt/darts-ci/isolation.json", "x"), indent=1)' \
  "$(id -u "$RUNNER")" "${#DENY[@]}" "${DENY[@]}" "${TREES[@]}"
chown root:root /opt/darts-ci/isolation.json; chmod 0644 /opt/darts-ci/isolation.json
python3 -I /opt/darts-ci/trusted_path.py /opt/darts-ci
install -d -o "$U" -g "$U" -m 0700 "$DEST"
for src in "${SRC[@]}"; do
  name="$(basename "$src")"
  [ -e "$DEST/$name" ] && { echo "STOP: $DEST/$name exists"; exit 2; }
  cp -a "$src" "$DEST/$name"; chown -R "$U:$U" "$DEST/$name"
done
echo "sandbox ready: user $U, dest $DEST"
