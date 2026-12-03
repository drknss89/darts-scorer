#!/usr/bin/env bash
# Issue #10 – synchronise ~/darts-security to the approved staging-branch commit and verify it.
# No deploy, no rules change, no write to ~/stg-backup. Stops at the first failure (no step's status is ever piped away).
# Run the backup check (sec-backup-check.sh) first, as its own step.
set -euo pipefail
APPROVED=d28dc1ab7bd3125c4bde62faf34a0a79bf6c467c
EXPECT_RULES=transitional
BRANCH=staging/security-hardening-v1
PROJECT=darts-scorer-staging
stop(){ echo "STOP: $*" >&2; exit 1; }
# Quota project for Cloud Shell's default credentials (they have none: Firebase CLI calls then fail with HTTP 403).
# Set before any Firebase call; never overrides a different value someone else set.
if [[ -n "${GOOGLE_CLOUD_QUOTA_PROJECT:-}" && "$GOOGLE_CLOUD_QUOTA_PROJECT" != "$PROJECT" ]]; then
  stop "GOOGLE_CLOUD_QUOTA_PROJECT is '$GOOGLE_CLOUD_QUOTA_PROJECT', not $PROJECT. Run: unset GOOGLE_CLOUD_QUOTA_PROJECT"
fi
export GOOGLE_CLOUD_QUOTA_PROJECT="$PROJECT"
echo "== 1/7 checkout ~/darts-security (quota project $GOOGLE_CLOUD_QUOTA_PROJECT)"
cd ~/darts-security || stop "~/darts-security not found"
[[ "$(git rev-parse --abbrev-ref HEAD)" == "$BRANCH" ]] || stop "current branch is $(git rev-parse --abbrev-ref HEAD), expected $BRANCH"
[[ -z "$(git status --porcelain)" ]] || { git status --short >&2; stop "working tree is not clean"; }
echo "== 2/7 fetch and fast-forward to $APPROVED"
git fetch origin "$BRANCH" </dev/null || stop "git fetch failed"
[[ "$(git rev-parse FETCH_HEAD)" == "$APPROVED" ]] || stop "origin/$BRANCH is $(git rev-parse FETCH_HEAD), not the approved $APPROVED"
git merge-base --is-ancestor HEAD "$APPROVED" || stop "local HEAD is not an ancestor of the approved commit (no fast-forward)"
git merge --ff-only "$APPROVED" </dev/null || stop "fast-forward failed"
[[ "$(git rev-parse HEAD)" == "$APPROVED" && -z "$(git status --porcelain)" ]] || stop "HEAD or working tree wrong after the merge"
echo "== 3/7 tooling checksums"
sha256sum --check --strict --quiet release/tooling.sha256 || stop "tooling checksums differ"
if [[ -f ~/sec-backup-check.sh ]]; then cmp -s ~/sec-backup-check.sh scripts/sec-backup-check.sh || stop "~/sec-backup-check.sh differs from scripts/sec-backup-check.sh"; fi
echo "== 4/7 Firebase identity: $PROJECT and its database instance (read-only)"
bash scripts/staging-rules.sh check </dev/null >/tmp/sec-check.log 2>&1 || { tail -n 15 /tmp/sec-check.log >&2; stop "staging-rules.sh check failed (log: /tmp/sec-check.log)"; }
echo "== 5/7 live rules must be $EXPECT_RULES (read-only)"
out="$(bash scripts/staging-rules.sh status </dev/null 2>&1)" || { echo "$out" >&2; stop "staging-rules.sh status failed (seal, backup folder, pinned rules or CLI)"; }
grep -qx "Live rules on $PROJECT/$PROJECT-default-rtdb: $EXPECT_RULES" <<<"$out" || { echo "$out" >&2; stop "live rules are not $EXPECT_RULES"; }
echo "== 6/7 preview URL from Firebase; verify preview and permanent site"
URL="$(bash scripts/preview-url.sh)" || stop "preview URL could not be resolved"
echo "   $URL"
bash scripts/verify-preview.sh --resolve || stop "preview verification failed"
bash scripts/verify-preview.sh https://darts-scorer-staging.web.app --headers-only || stop "permanent site header check failed"
echo "== 7/7 regression tests (each test's own exit status decides; logs in /tmp)"
for t in test_preview_tools test_staging_rules test_deploy_preview test_backup_check; do
  if python3 "tests/staging/$t.py" > "/tmp/$t.log" 2>&1; then echo "   $t: $(tail -n 1 "/tmp/$t.log")"
  else tail -n 25 "/tmp/$t.log" >&2; stop "$t failed (full log: /tmp/$t.log)"; fi
done
echo "SYNCED AND VERIFIED: $APPROVED; live rules $EXPECT_RULES; preview $URL. Nothing deployed."
