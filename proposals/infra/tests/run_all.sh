#!/usr/bin/env bash
# Runs every local test of the proposal (no network beyond 127.0.0.1, no real cloud or GitHub). Python 3.10+, PyYAML.
set -uo pipefail
cd "$(dirname "$0")"
rc=0
export DARTS_REVALIDATE_TRIES=3 DARTS_REVALIDATE_WAIT_S=0   # revision 15: no real waiting in tests
for t in test_darts_infra.py test_ci.py test_recovery.py test_monitor.py test_trust.py test_isolation.py test_owner_checks.py test_review.py test_verify.py test_history.py test_ownership.py test_r14.py test_r15.py test_keycounts.py test_lockfile.py test_workflow_steps.py test_github_inspect.py; do
  echo "== $t"; python3 -W ignore "$t" 2>&1 | tail -4 || rc=1
  python3 -W ignore "$t" >/dev/null 2>&1 || rc=1
done
python3 -m py_compile ../github_inspect.py && echo "== github_inspect.py compiles" || rc=1
exit $rc
