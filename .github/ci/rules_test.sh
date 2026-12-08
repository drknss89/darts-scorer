#!/usr/bin/env bash
# Proposed location: .github/ci/rules_test.sh on main. Run by trusted-rules-deploy.yml in the `test` job, which has
# NO id-token permission and NO cloud credential. Tests the caller's rules file as DATA with the TRUSTED suite and
# TRUSTED lockfile from .github/rules-tests on main (the exact trusted commit). No caller script, package.json,
# lockfile or test file is used, so a caller branch cannot weaken or fake the security tests.
#   rules_test.sh <trusted-dir> <caller-dir> <env sec|stg>   -> prints target=<file> sha256=<hex> (also to GITHUB_OUTPUT)
set -euo pipefail
T="$1"; C="$2"; ENVKEY="$3"
work="$(mktemp -d)"
# 1. target + exact bytes, validated by trusted code BEFORE anything else runs
python3 "$T/.github/ci/rules_target.py" --caller "$C" --env "$ENVKEY" --copy-to "$work/rules.json" > "$work/target.env"
cat "$work/target.env"
# 2. trusted suite and lockfile only (npm ci fails if the lockfile and package.json disagree; no install scripts)
mkdir "$work/suite" && cp -R "$T/.github/rules-tests/." "$work/suite/"
cd "$work/suite"
npm ci --ignore-scripts --no-audit --no-fund
# 3. emulator only (demo- projects never reach a real database); the suite reads RULES_FILE and RULES_CLASS
. "$work/target.env"
RULES_FILE="$work/rules.json" RULES_CLASS="$class" npx --no-install firebase emulators:exec --only database --project demo-darts-trusted \
  "node --test run.test.mjs"
# 4. the file must not have changed while the tests ran (exact bytes passed to the deploy job)
[ "$(sha256sum "$work/rules.json" | cut -d' ' -f1)" = "$sha256" ] || { echo "STOP: rules file changed during tests"; exit 1; }
if [ -n "${GITHUB_OUTPUT:-}" ]; then printf 'target=%s\nsha256=%s\n' "$target" "$sha256" >> "$GITHUB_OUTPUT"; fi
echo "trusted rules tests passed for $target ($sha256)"
