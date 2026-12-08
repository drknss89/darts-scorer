#!/usr/bin/env bash
# Proposed location: .github/ci/ci_sandbox.sh on main (revision 23, option C). Run ONCE per job with sudo, by trusted
# code, BEFORE any third-party code. Creates the isolation the credential-free emulator jobs rely on; it does not
# prove it (ci_isolation_check.py does, as the sandbox user, and the job stops if it cannot).
#   sudo bash ci_sandbox.sh <runner-user> <dest> <src>...      (each src directory is copied into <dest>)
# 1. a NEW unprivileged user darts-test: not in sudo/adm/docker/lxd/systemd-journal, no sudo rule;
# 2. the runner's home (workspace, _temp with the event payload, tool caches) made unreadable to other users;
# 3. production endpoints of the app sinkholed in /etc/hosts for the whole job (the tests need none of them);
# 4. the cloud metadata and wire-server addresses rejected for darts-test (iptables owner match);
# 5. the trees under test copied to <dest> owned by darts-test; the trusted tools copied root-owned, read-only.
set -euo pipefail
RUNNER="$1"; DEST="$2"; shift 2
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
install -d -o "$U" -g "$U" -m 0700 "$DEST"
for src in "$@"; do
  name="$(basename "$src")"
  [ -e "$DEST/$name" ] && { echo "STOP: $DEST/$name exists"; exit 2; }
  if [ "$name" = trusted ]; then cp -a "$src" "$DEST/$name"; chown -R root:root "$DEST/$name"; chmod -R a+rX,go-w "$DEST/$name"
  else cp -a "$src" "$DEST/$name"; chown -R "$U:$U" "$DEST/$name"; fi
done
echo "sandbox ready: user $U, dest $DEST"
