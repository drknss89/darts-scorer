# Proposed location: .github/ci/ci_lib.sh, installed to /usr/lib/darts-ci (revision 26). Sourced by ci_run.sh only.
# Process-state primitives with an explicit THREE-way result (ChatGPT review of ea91a5f, item 1):
#   pgrep: exit 0 = processes found, 1 = none found, anything else (2 syntax, 3 fatal, 126/127 missing, signals)
#   = the state could NOT be determined. pkill: 0 = signalled, 1 = none matched, anything else = not verifiable.
# A clean marker is written ONLY after "none found" was positively observed; any detection failure means
# NOT VERIFIED and no marker, so cleanup_verify.py and the workflow refuse to publish or upload.
# The caller sets PGREP and PKILL to absolute paths (ci_run.sh: /usr/bin/pgrep, /usr/bin/pkill); tests use fakes.
SANDBOX_USER=darts-test

# procs_state -> return 0 none, 1 found, 2 not verifiable
procs_state() {
  local s
  "$PGREP" -u "$SANDBOX_USER" >/dev/null 2>&1; s=$?
  case "$s" in 1) return 0;; 0) return 1;; *) return 2;; esac
}

# kill_and_verify [polls] -> return 0 verified none, 1 processes survive, 2 not verifiable
kill_and_verify() {
  local polls="${1:-10}" k s i
  "$PKILL" -KILL -u "$SANDBOX_USER" >/dev/null 2>&1; k=$?
  case "$k" in 0|1) ;; *) return 2;; esac
  for ((i = 0; i < polls; i++)); do
    procs_state; s=$?
    case "$s" in 0) return 0;; 2) return 2;; esac
    sleep "${POLL_SLEEP:-1}"
  done
  procs_state; s=$?
  case "$s" in 0) return 0;; 1) return 1;; *) return 2;; esac
}

# cleanup_marker <marker> -> same codes as kill_and_verify; writes <marker> ONLY on 0
cleanup_marker() {
  local r
  kill_and_verify "${2:-10}"; r=$?
  if [ "$r" = 0 ]; then : > "$1"; fi
  return "$r"
}
