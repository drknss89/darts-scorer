#!/usr/bin/env bash
# Runs every local test of the proposal (no network beyond 127.0.0.1, no real cloud or GitHub). Python 3.10+, PyYAML.
set -uo pipefail
cd "$(dirname "$0")"
rc=0
for t in test_darts_infra.py test_ci.py test_workflow_steps.py; do
  echo "== $t"; python3 -W ignore "$t" 2>&1 | tail -4 || rc=1
  python3 -W ignore "$t" >/dev/null 2>&1 || rc=1
done
bash -n ../github-settings.sh && echo "== github-settings.sh: syntax OK" || rc=1
exit $rc
