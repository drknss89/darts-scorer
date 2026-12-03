#!/usr/bin/env bash
# Synchronise ~/darts-security to an approved staging-branch commit and verify it (read-only towards Firebase:
# no deploy, no rules change). Stops at the first failed prerequisite, verification or test.
set -euo pipefail
APPROVED=9044f1f981cd6a0d4dc269c150a84653307d81cd
EXPECT_RULES=transitional
BRANCH=staging/security-hardening-v1
stop(){ echo "STOP: $*" >&2; exit 1; }
cd ~/darts-security || stop "~/darts-security not found"
[[ "$(git rev-parse --abbrev-ref HEAD)" == "$BRANCH" ]] || stop "current branch is $(git rev-parse --abbrev-ref HEAD), expected $BRANCH"
[[ -z "$(git status --porcelain)" ]] || { git status --short >&2; stop "working tree is not clean"; }
git fetch origin "$BRANCH" </dev/null || stop "git fetch failed"
[[ "$(git rev-parse FETCH_HEAD)" == "$APPROVED" ]] || stop "origin/$BRANCH is $(git rev-parse FETCH_HEAD), not the approved $APPROVED"
git merge-base --is-ancestor HEAD "$APPROVED" || stop "local HEAD is not an ancestor of the approved commit (no fast-forward)"
git merge --ff-only "$APPROVED" </dev/null || stop "fast-forward failed"
[[ "$(git rev-parse HEAD)" == "$APPROVED" && -z "$(git status --porcelain)" ]] || stop "HEAD or working tree wrong after the merge"
sha256sum --check --strict --quiet release/tooling.sha256 || stop "tooling checksums differ"
echo "== live rules must be $EXPECT_RULES"
out="$(bash scripts/staging-rules.sh status </dev/null)" || stop "staging-rules.sh status failed (unsealed or invalid original backup, or CLI error)"
grep -qx "Live rules on darts-scorer-staging/darts-scorer-staging-default-rtdb: $EXPECT_RULES" <<<"$out" || { echo "$out" >&2; stop "live rules are not $EXPECT_RULES"; }
echo "== preview URL from Firebase"
URL="$(bash scripts/preview-url.sh)" || stop "preview URL could not be resolved"
echo "   $URL"
echo "== verify the deployed preview and the permanent site"
bash scripts/verify-preview.sh --resolve || stop "preview verification failed"
bash scripts/verify-preview.sh https://darts-scorer-staging.web.app --headers-only || stop "permanent site header check failed"
echo "== regression tests (each test's own exit status decides; output kept in /tmp)"
for t in test_preview_tools test_staging_rules test_deploy_preview; do
  if python3 "tests/staging/$t.py" > "/tmp/$t.log" 2>&1; then echo "   $t: $(tail -n 1 "/tmp/$t.log")"
  else tail -n 25 "/tmp/$t.log" >&2; stop "$t failed (full log: /tmp/$t.log)"; fi
done
echo "SYNCED AND VERIFIED: $APPROVED; live rules $EXPECT_RULES; preview $URL. Nothing deployed."
