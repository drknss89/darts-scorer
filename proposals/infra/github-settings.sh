#!/usr/bin/env bash
# =====================================================================================================================
# Darts Scorer: GitHub settings as code (issue #10). OPTIONAL alternative to clicking through Settings.
# Run by Ryan (repository owner) in Cloud Shell or any terminal where `gh auth login` was done AS drknss89.
#   bash github-settings.sh show     read-only: rulesets, environments, collaborators, secret NAMES, installed apps and
#                                    their permissions (Claude, ChatGPT Codex connector, ...), deploy keys
#   bash github-settings.sh apply    creates/updates the two rulesets and six environments below (asks for APPLY)
# Claude cannot run this: its GitHub access is blocked from these settings, and it must not hold admin rights.
# apply requires: CODEOWNERS (`* @drknss89`) merged on main first, and no automation acting as drknss89 any more
# (see the identity section of the report), otherwise "Ryan's approval" is not exclusively Ryan's.
# Afterwards: `gh auth logout` so no owner-level token is left in Cloud Shell.
# =====================================================================================================================
set -Eeuo pipefail
MODE="${1:-show}"; R="drknss89/darts-scorer"; OWNER_ID=93632931   # drknss89's numeric GitHub id
die(){ echo "STOP: $*" >&2; exit 1; }
command -v gh >/dev/null || die "gh not installed"
[[ "$(gh api user --jq .login)" == drknss89 ]] || die "gh must be logged in as drknss89 (the owner)"
[[ "$(gh api repos/$R --jq .id)" == 1447799420 ]] || die "unexpected repository id"

# ---- rulesets -------------------------------------------------------------------------------------------------------
# 1. Production. Every change to main needs a pull request approved by a CODE OWNER (CODEOWNERS: * @drknss89, i.e.
#    Ryan only) who is not the last pusher. Automation accounts cannot approve for each other (they are not code
#    owners) and have no bypass. Repository admins (Ryan) may bypass ONLY through a
#    pull request (lets Ryan merge his own emergency PR; no accidental direct pushes). Ryan can always edit or disable
#    a ruleset as owner, so this cannot lock him out. ruleset-test/** is a harmless target for proving the rules work.
RS_PROD='{
 "name": "LIVE production: main",
 "target": "branch", "enforcement": "active",
 "conditions": {"ref_name": {"include": ["~DEFAULT_BRANCH", "refs/heads/ruleset-test/**"], "exclude": []}},
 "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "pull_request"}],
 "rules": [
  {"type": "deletion"},
  {"type": "non_fast_forward"},
  {"type": "pull_request", "parameters": {
     "required_approving_review_count": 1, "dismiss_stale_reviews_on_push": true,
     "require_code_owner_review": true, "require_last_push_approval": true,
     "required_review_thread_resolution": false, "allowed_merge_methods": ["merge", "squash"]}}
 ]}'
# 2. Non-production and backup branches: no deletion, no force-push (admin may bypass, e.g. to regenerate a staging overlay).
RS_NONPROD='{
 "name": "Protect non-production, backup and evidence branches",
 "target": "branch", "enforcement": "active",
 "conditions": {"ref_name": {"include": ["refs/heads/security-hardening-v1", "refs/heads/staging/**",
                                          "refs/heads/backup/**", "refs/heads/qa-evidence"], "exclude": []}},
 "bypass_actors": [{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}],
 "rules": [{"type": "deletion"}, {"type": "non_fast_forward"}]}'

# ---- environments: name | required reviewer? | allowed branches -------------------------------------------------------
ENVS=(
  "sec-rules|yes|security-hardening-v1"
  "stg-rules|yes|staging/security-hardening-v1"
  "stg-hosting-live|yes|staging/live"
  "stg-hosting-preview|yes|staging/security-hardening-v1"
  "sec-verify|no|main"
  "stg-verify|no|main"
)

show(){
  echo "== rulesets"; gh api "repos/$R/rulesets" --jq '.[] | "\(.id)  \(.name)  \(.enforcement)"'
  echo "== branch protection on main"; gh api "repos/$R/branches/main/protection" >/dev/null 2>&1 && echo "classic protection present" || echo "none"
  echo "== environments"; gh api "repos/$R/environments" --jq '.environments[] | "\(.name)  rules: \([.protection_rules[]?.type] | join(","))  branches: \(.deployment_branch_policy // "any")"'
  echo "== collaborators"; gh api "repos/$R/collaborators" --jq '.[] | "\(.login)  admin=\(.permissions.admin) push=\(.permissions.push)"'
  echo "== Actions secrets (names only)"; gh api "repos/$R/actions/secrets" --jq '.secrets[] | "\(.name)  updated \(.updated_at)"'
  echo "== deploy keys"; gh api "repos/$R/keys" --jq '.[] | "\(.title)  read_only=\(.read_only)  created \(.created_at)"'
  echo "== GitHub Apps installed on your account (repository access and permissions)"
  gh api user/installations --jq '.installations[] | "\(.app_slug)  repos=\(.repository_selection)  permissions=\(.permissions)"'
  for e in $(gh api "repos/$R/environments" --jq '.environments[].name'); do
    gh api "repos/$R/environments/$e/secrets" --jq ".secrets[] | \"env $e: \(.name)  updated \(.updated_at)\"" 2>/dev/null || true; done
}

apply(){
  gh api "repos/$R/contents/.github/CODEOWNERS?ref=main" --jq .content | base64 -d | grep -qx '\* @drknss89' \
    || die "CODEOWNERS with '* @drknss89' must be on main first"
  read -r -p "Type APPLY to create/update the rulesets and environments: " a; [[ "$a" == APPLY ]] || die "not confirmed"
  local name body id
  for body in "$RS_PROD" "$RS_NONPROD"; do
    name="$(jq -r .name <<<"$body")"
    id="$(gh api "repos/$R/rulesets" --jq ".[] | select(.name == \"$name\") | .id")"
    if [[ -n "$id" ]]; then gh api -X PUT "repos/$R/rulesets/$id" --input - <<<"$body" >/dev/null; echo "updated ruleset: $name"
    else gh api -X POST "repos/$R/rulesets" --input - <<<"$body" >/dev/null; echo "created ruleset: $name"; fi
  done
  local e rev br b
  for entry in "${ENVS[@]}"; do IFS='|' read -r e rev br <<<"$entry"
    if [[ "$rev" == yes ]]; then
      body="{\"wait_timer\":0,\"prevent_self_review\":false,\"can_admins_bypass\":false,\"reviewers\":[{\"type\":\"User\",\"id\":$OWNER_ID}],\"deployment_branch_policy\":{\"protected_branches\":false,\"custom_branch_policies\":true}}"
    else
      body='{"wait_timer":0,"deployment_branch_policy":{"protected_branches":false,"custom_branch_policies":true}}'
    fi
    gh api -X PUT "repos/$R/environments/$e" --input - <<<"$body" >/dev/null
    local have; have="$(gh api "repos/$R/environments/$e/deployment-branch-policies" --jq '.branch_policies[].name')"
    IFS=',' read -ra bs <<<"$br"
    for b in "${bs[@]}"; do grep -qxF "$b" <<<"$have" || gh api -X POST "repos/$R/environments/$e/deployment-branch-policies" -f name="$b" -f type=branch >/dev/null; done
    echo "environment $e: reviewer=$rev branches=$br"
  done
  show
}
case "$MODE" in show) show;; apply) apply;; *) die "usage: show | apply";; esac
