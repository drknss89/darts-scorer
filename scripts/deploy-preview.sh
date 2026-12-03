#!/usr/bin/env bash
# Guarded deployment of the Security V1 PREVIEW channel (staging only). Run it only after explicit approval on issue #10.
#   bash scripts/deploy-preview.sh <approved 40-character commit SHA> <expected live rules: original|transitional|final>
# Order: every prerequisite, the live rules state, the preview URL (from Firebase) and the verifier are checked
# BEFORE anything is deployed; any failure stops here (exit 1). After the deploy the URL must be unchanged, the
# verifier must report 0 failures, the permanent site's headers must pass and the rules state must still match.
# It never changes rules, never touches the live (permanent) channel and never pushes to git.
set -euo pipefail
APPROVED="${1:-}"; EXPECT="${2:-}"
PROJECT="darts-scorer-staging"; INSTANCE="darts-scorer-staging-default-rtdb"; CHANNEL="security-v1"
BRANCH="staging/security-hardening-v1"; PERMANENT="https://darts-scorer-staging.web.app"
# tests only: a local stand-in for the permanent site (ignored unless VERIFY_ALLOW_TEST_HOST=1)
[[ "${VERIFY_ALLOW_TEST_HOST:-}" == 1 && -n "${TEST_PERMANENT_URL:-}" ]] && PERMANENT="$TEST_PERMANENT_URL"
FB="${FIREBASE_BIN:-firebase}"
stop(){ echo "STOP: $*" >&2; exit 1; }
step(){ echo "== $*"; }
[[ "$APPROVED" =~ ^[0-9a-f]{40}$ ]] || stop "usage: deploy-preview.sh <full approved commit SHA> <original|transitional|final>"
[[ "$EXPECT" =~ ^(original|transitional|final)$ ]] || stop "expected rules state must be original, transitional or final"
if [[ -n "${GOOGLE_CLOUD_QUOTA_PROJECT:-}" && "$GOOGLE_CLOUD_QUOTA_PROJECT" != "$PROJECT" ]]; then stop "GOOGLE_CLOUD_QUOTA_PROJECT is not $PROJECT"; fi
export GOOGLE_CLOUD_QUOTA_PROJECT="$PROJECT"
cd "$(dirname "$0")/.."

step "1/9 repository: branch, clean tree, approved commit, tooling checksums"
[[ "$(git rev-parse --abbrev-ref HEAD)" == "$BRANCH" ]] || stop "current branch is $(git rev-parse --abbrev-ref HEAD), expected $BRANCH"
[[ -z "$(git status --porcelain)" ]] || { git status --short >&2; stop "working tree is not clean"; }
[[ "$(git rev-parse HEAD)" == "$APPROVED" ]] || stop "HEAD is $(git rev-parse HEAD), not the approved $APPROVED (synchronise first)"
sha256sum --check --strict --quiet release/tooling.sha256 || stop "a tooling file differs from release/tooling.sha256"

rules_state(){ # prints the live rules state; fails unless staging-rules.sh succeeds and prints exactly one state line
  local out line
  out="$(bash scripts/staging-rules.sh status </dev/null)" || return 1
  line="$(grep -E "^Live rules on $PROJECT/$INSTANCE: (original|transitional|final|unknown)$" <<<"$out")" || return 1
  [[ "$(grep -c . <<<"$line")" == 1 ]] || return 1
  printf '%s' "${line##*: }"
}
step "2/9 live database rules must be: $EXPECT"
state="$(rules_state)" || stop "could not read the live rules state (staging-rules.sh status failed)"
[[ "$state" == "$EXPECT" ]] || stop "live rules are '$state', expected '$EXPECT'. Nothing was deployed."

step "3/9 preview URL from Firebase (channel $CHANNEL)"
URL1="$(bash scripts/preview-url.sh "$CHANNEL")" || stop "could not resolve the preview URL from Firebase. Nothing was deployed."
echo "   $URL1"

step "4/9 verifier present, unchanged and runnable"
bash -n scripts/verify-preview.sh || stop "scripts/verify-preview.sh does not parse"
[[ "$(grep -c . release/preview-dist.sha256)" == 11 ]] || stop "release/preview-dist.sha256 must list exactly 11 files"

step "5/9 build and compare every served file with release/preview-dist.sha256"
bash scripts/build-staging.sh </dev/null >/dev/null || stop "build-staging.sh failed"
[[ "$(find dist -maxdepth 1 -type f | wc -l)" == 11 ]] || stop "dist/ must hold exactly the 11 allowlisted files"
(cd dist && sha256sum --check --strict --quiet ../release/preview-dist.sha256) || stop "a built file differs from the approved checksums. Nothing was deployed."

step "6/9 deploy preview channel $CHANNEL (project $PROJECT)"
"$FB" hosting:channel:deploy "$CHANNEL" --project "$PROJECT" --expires 14d </dev/null || stop "channel deploy failed"

step "7/9 preview URL unchanged after the deploy"
URL2="$(bash scripts/preview-url.sh "$CHANNEL")" || stop "could not resolve the preview URL after the deploy"
[[ "$URL2" == "$URL1" ]] || stop "the preview URL changed ($URL1 -> $URL2); verify it before trusting the deploy"

step "8/9 verify the deployed preview and the permanent site's headers"
bash scripts/verify-preview.sh --resolve "$CHANNEL" || stop "PREVIEW VERIFICATION FAILED (the preview is deployed): report on issue #10"
bash scripts/verify-preview.sh "$PERMANENT" --headers-only || stop "permanent staging header check failed"

step "9/9 live database rules still: $EXPECT"
state="$(rules_state)" || stop "could not read the live rules state after the deploy"
[[ "$state" == "$EXPECT" ]] || stop "live rules are now '$state', expected '$EXPECT'"
echo "DEPLOYED AND VERIFIED: $APPROVED on preview channel $CHANNEL ($URL1); live rules: $EXPECT."
