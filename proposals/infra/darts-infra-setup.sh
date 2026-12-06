#!/usr/bin/env bash
# =====================================================================================================================
# Darts Scorer: one-time keyless CI setup for the NON-PRODUCTION environments (issue #10)
#
#   Darts STG  darts-scorer-staging   (project number 743665199590)
#   Darts SEC  darts-scorer-security  (project number 77242497342)
#   Darts LIVE darts-scorer-c9db4     (project number 1060133831533)  -> READ-ONLY isolation checks only. Never changed.
#
# Run in Google Cloud Shell, signed in as the owner. Usage:
#   bash darts-infra-setup.sh inspect         read-only (default): what exists now, staging credential investigation,
#                                             cross-project isolation. Changes nothing.
#   bash darts-infra-setup.sh plan            read-only: inspect + every change "apply" would make. Changes nothing.
#   bash darts-infra-setup.sh apply           makes the changes below (asks you to type APPLY). Safe to re-run.
#   bash darts-infra-setup.sh verify          read-only: compares the result with the expected configuration.
#   bash darts-infra-setup.sh rollback-plan   read-only: prints the commands that would undo "apply". Runs none of them.
#
# What "apply" creates (nothing else; existing resources are never modified or deleted):
#   STG  APIs (only if missing): iam, iamcredentials, sts, cloudresourcemanager, firebase, firebasehosting,
#        firebasedatabase, identitytoolkit
#        custom roles  dartsRtdbRulesDeployer, dartsReadOnlyVerifier
#        WIF pool github-stg / provider github (repository id 1447799420; environments stg-hosting, stg-rules, stg-verify)
#        service accounts github-stg-hosting (Firebase Hosting Admin), github-stg-rules (dartsRtdbRulesDeployer),
#        github-stg-verify (dartsReadOnlyVerifier); each bound to ONE GitHub environment via workloadIdentityUser
#   SEC  same APIs (only if missing), same two custom roles
#        WIF pool github-sec-ops / provider github (environments sec-rules, sec-verify)
#        service accounts github-sec-rules, github-sec-verify
#        The existing SEC Hosting pool github-actions-security, its provider and github-security-deployer are NOT touched.
#   No service-account keys are created. No production project is ever written to.
#
# Output is safe to paste on the public issue: personal e-mail addresses are redacted, no tokens or keys are printed.
# =====================================================================================================================
set -Eeuo pipefail
trap 'echo; echo "STOPPED (line $LINENO). Nothing after this point ran. Paste the output on issue #10." >&2' ERR

MODE="${1:-inspect}"
REPO_ID="1447799420"; REPO="drknss89/darts-scorer"
ISSUER="https://token.actions.githubusercontent.com"
PROD_ID="darts-scorer-c9db4";    PROD_NUM="1060133831533"
STG_ID="darts-scorer-staging";   STG_NUM="743665199590"
SEC_ID="darts-scorer-security";  SEC_NUM="77242497342"
SEC_EXISTING_POOL="github-actions-security"; SEC_EXISTING_SA="github-security-deployer@${SEC_ID}.iam.gserviceaccount.com"
SEC_EXISTING_COND="assertion.repository_id == '1447799420' && assertion.ref == 'refs/heads/security-hardening-v1' && assertion.event_name == 'push'"
APIS=(iam.googleapis.com iamcredentials.googleapis.com sts.googleapis.com cloudresourcemanager.googleapis.com
      firebase.googleapis.com firebasehosting.googleapis.com firebasedatabase.googleapis.com identitytoolkit.googleapis.com)

# ---- custom roles (identical in STG and SEC) ------------------------------------------------------------------------
# Realtime Database has no rules-only permission: rules are read/written through the database REST API, which is
# authorised by the firebasedatabase.instances.* permissions that also authorise DATA access. This is the narrowest
# set we expect to work (must be proven in SEC first, see the test plan). It cannot create, delete or disable instances.
RULES_ROLE="dartsRtdbRulesDeployer"
RULES_PERMS=(firebase.projects.get firebasedatabase.instances.get firebasedatabase.instances.list
             firebasedatabase.instances.update)
# Read-only verification WITHOUT data access: no firebasedatabase.instances.get, no firebaseauth.users.*.
VERIFY_ROLE="dartsReadOnlyVerifier"
VERIFY_PERMS=(resourcemanager.projects.get resourcemanager.projects.getIamPolicy
              iam.serviceAccounts.list iam.serviceAccounts.get iam.serviceAccounts.getIamPolicy iam.serviceAccountKeys.list
              iam.roles.list iam.roles.get
              iam.workloadIdentityPools.list iam.workloadIdentityPools.get
              iam.workloadIdentityPoolProviders.list iam.workloadIdentityPoolProviders.get
              firebase.projects.get firebase.clients.list firebase.clients.get
              firebasehosting.sites.list firebasehosting.sites.get
              firebaseauth.configs.get firebasedatabase.instances.list serviceusage.services.list)

# ---- WIF conditions (exact strings; "verify" compares them byte for byte) ------------------------------------------
STG_POOL="github-stg"; SEC_POOL="github-sec-ops"; PROVIDER="github"
STG_COND="assertion.repository_id == '${REPO_ID}' && ((assertion.environment == 'stg-hosting' && assertion.event_name == 'push' && assertion.ref.startsWith('refs/heads/staging/')) || (assertion.environment == 'stg-rules' && assertion.event_name == 'push' && assertion.ref == 'refs/heads/staging/security-hardening-v1') || (assertion.environment == 'stg-verify' && ((assertion.ref == 'refs/heads/main' && assertion.event_name in ['workflow_dispatch', 'schedule']) || (assertion.event_name == 'push' && assertion.ref.startsWith('refs/heads/staging/')))))"
SEC_COND="assertion.repository_id == '${REPO_ID}' && ((assertion.environment == 'sec-rules' && assertion.event_name == 'push' && assertion.ref == 'refs/heads/security-hardening-v1') || (assertion.environment == 'sec-verify' && ((assertion.ref == 'refs/heads/main' && assertion.event_name in ['workflow_dispatch', 'schedule']) || (assertion.event_name == 'push' && assertion.ref == 'refs/heads/security-hardening-v1'))))"
MAPPING="google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.environment=assertion.environment,attribute.ref=assertion.ref,attribute.event_name=assertion.event_name"

# service account | project | display | project role | bound GitHub environment
SAS=(
  "github-stg-hosting|${STG_ID}|Darts STG Hosting deploy (GitHub, keyless)|roles/firebasehosting.admin|stg-hosting"
  "github-stg-rules|${STG_ID}|Darts STG database rules deploy (GitHub, keyless)|projects/${STG_ID}/roles/${RULES_ROLE}|stg-rules"
  "github-stg-verify|${STG_ID}|Darts STG read-only verification (GitHub, keyless)|projects/${STG_ID}/roles/${VERIFY_ROLE}|stg-verify"
  "github-sec-rules|${SEC_ID}|Darts SEC database rules deploy (GitHub, keyless)|projects/${SEC_ID}/roles/${RULES_ROLE}|sec-rules"
  "github-sec-verify|${SEC_ID}|Darts SEC read-only verification (GitHub, keyless)|projects/${SEC_ID}/roles/${VERIFY_ROLE}|sec-verify"
)

# ---- helpers --------------------------------------------------------------------------------------------------------
FAILS=0; CHANGES=0
say()  { printf '%s\n' "$*"; }
hdr()  { printf '\n=== %s ===\n' "$*"; }
ok()   { printf '  PASS  %s\n' "$*"; }
bad()  { printf '  FAIL  %s\n' "$*"; FAILS=$((FAILS+1)); }
note() { printf '  info  %s\n' "$*"; }
die()  { printf 'STOP: %s\n' "$*" >&2; exit 1; }
redact() { sed -E 's/(user|group|deleted:user):[^,;" ]+/\1:<redacted>/g; s/[A-Za-z0-9._%+-]+@(gmail|googlemail|outlook|hotmail|yahoo|icloud)\.[a-z.]+/<redacted>/g'; }
num_of() { case "$1" in "$STG_ID") echo "$STG_NUM";; "$SEC_ID") echo "$SEC_NUM";; *) die "unknown project $1";; esac; }
pool_of() { case "$1" in "$STG_ID") echo "$STG_POOL";; "$SEC_ID") echo "$SEC_POOL";; esac; }
cond_of() { case "$1" in "$STG_ID") echo "$STG_COND";; "$SEC_ID") echo "$SEC_COND";; esac; }
envs_of() { case "$1" in "$STG_ID") echo "stg-hosting stg-rules stg-verify";; "$SEC_ID") echo "sec-rules sec-verify";; esac; }
# Every write goes through w(): refuses production, prints the command, runs it only in apply mode.
w() {
  local a; for a in "$@"; do [[ "$a" == *"$PROD_ID"* || "$a" == *"$PROD_NUM"* ]] && die "refusing a write that names production: $*"; done
  CHANGES=$((CHANGES+1))
  if [[ "$MODE" == apply ]]; then printf '  RUN   %s\n' "$*"; "$@"; else printf '  WOULD %s\n' "$*"; fi
}
exists() { "$@" >/dev/null 2>&1; }

preflight() {
  hdr "Preflight"
  command -v gcloud >/dev/null || die "gcloud not found (run this in Cloud Shell)"
  command -v python3 >/dev/null || die "python3 not found"
  local acct; acct="$(gcloud auth list --filter=status:ACTIVE --format='value(account)' 2>/dev/null | head -1)"
  [[ -n "$acct" ]] || die "not signed in to gcloud"
  say "  signed in as: $(printf '%s' "$acct" | redact)   mode: $MODE   repo: $REPO ($REPO_ID)"
  [[ -z "${CLOUDSDK_CORE_PROJECT:-}" || "${CLOUDSDK_CORE_PROJECT}" != "$PROD_ID" ]] || die "CLOUDSDK_CORE_PROJECT is production; unset it"
  local p n
  for p in "$STG_ID" "$SEC_ID" "$PROD_ID"; do
    n="$(gcloud projects describe "$p" --format='value(projectNumber)' 2>/dev/null)" || die "cannot read project $p"
    case "$p" in "$PROD_ID") [[ "$n" == "$PROD_NUM" ]] || die "$p number $n != $PROD_NUM";;
                 *) [[ "$n" == "$(num_of "$p")" ]] || die "$p number $n != $(num_of "$p")";; esac
    ok "$p is project number $n"
  done
}

# ---- inspect (read-only) --------------------------------------------------------------------------------------------
inspect_project() {
  local p="$1" label="$2"
  hdr "$label $p: service accounts, user-managed keys, project roles"
  local sa keys roles
  while read -r sa; do
    [[ -z "$sa" ]] && continue
    keys="$(gcloud iam service-accounts keys list --iam-account "$sa" --project "$p" --managed-by=user \
            --format='value(name.basename(),validAfterTime.date("%Y-%m-%d"),disabled)' 2>/dev/null | awk 'NF{printf "%s(created %s%s) ", substr($1,1,8)"…", $2, ($3=="True"?", disabled":"")}' || true)"
    roles="$(gcloud projects get-iam-policy "$p" --flatten='bindings[].members' --filter="bindings.members:serviceAccount:$sa" \
             --format='value(bindings.role)' 2>/dev/null | sort -u | tr '\n' ' ' || true)"
    printf '  %-70s keys: %-30s roles: %s\n' "$sa" "${keys:-none}" "${roles:-none}"
  done < <(gcloud iam service-accounts list --project "$p" --format='value(email)' 2>/dev/null)
  hdr "$label $p: Workload Identity pools and providers"
  local pool
  while read -r pool; do
    [[ -z "$pool" ]] && continue
    note "pool $pool"
    gcloud iam workload-identity-pools providers list --workload-identity-pool "$pool" --location global --project "$p" \
      --format='value(name.basename(),state,oidc.issuerUri,attributeCondition)' 2>/dev/null | sed 's/^/        provider /'
  done < <(gcloud iam workload-identity-pools list --location global --project "$p" --format='value(name.basename())' 2>/dev/null)
  hdr "$label $p: custom roles"
  gcloud iam roles list --project "$p" --format='value(name.basename(),stage)' 2>/dev/null | sed 's/^/  /' || true
  hdr "$label $p: who holds Owner/Editor/IAM-admin style roles (people redacted)"
  gcloud projects get-iam-policy "$p" --flatten='bindings[].members' \
    --filter='bindings.role:(roles/owner OR roles/editor OR roles/iam.securityAdmin OR roles/resourcemanager.projectIamAdmin OR roles/iam.serviceAccountAdmin OR roles/iam.serviceAccountKeyAdmin OR roles/firebase.admin OR roles/firebasedatabase.admin)' \
    --format='value(bindings.role,bindings.members)' 2>/dev/null | redact | sed 's/^/  /'
}

isolation_check() {
  hdr "Cross-project isolation (IAM policies of all three projects, read-only)"
  local p other o n
  for p in "$PROD_ID" "$STG_ID" "$SEC_ID"; do
    local members; members="$(gcloud projects get-iam-policy "$p" --flatten='bindings[].members' --format='value(bindings.members)' 2>/dev/null | sort -u)" || die "cannot read the IAM policy of $p"
    local found=0
    for other in "$PROD_ID" "$STG_ID" "$SEC_ID"; do
      [[ "$other" == "$p" ]] && continue
      case "$other" in "$PROD_ID") n="$PROD_NUM";; *) n="$(num_of "$other")";; esac
      o="$(printf '%s\n' "$members" | grep -E "@${other}\.iam\.gserviceaccount\.com|projects/${n}/|${n}-compute@|${n}@cloudservices" || true)"
      if [[ -n "$o" ]]; then found=1; bad "$p grants roles to identities of $other:"; printf '%s\n' "$o" | sed 's/^/          /'; fi
    done
    [[ $found == 0 ]] && ok "$p: no member belongs to another Darts project"
  done
  local pools; pools="$(gcloud iam workload-identity-pools list --location global --project "$PROD_ID" --format='value(name.basename())' 2>/dev/null || true)"
  if [[ -z "$pools" ]]; then ok "$PROD_ID has no Workload Identity pools (no CI path into production)"; else note "$PROD_ID pools: $pools (review)"; fi
  local k; k="$(for s in $(gcloud iam service-accounts list --project "$PROD_ID" --format='value(email)' 2>/dev/null); do
            gcloud iam service-accounts keys list --iam-account "$s" --project "$PROD_ID" --managed-by=user --format='value(name)' 2>/dev/null; done | grep -c . || true)"
  note "$PROD_ID user-managed service-account keys: ${k:-0}"
}

staging_key_investigation() {
  hdr "Staging credential investigation (read-only): FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING"
  say "  The secret's value lives in GitHub (only the owner can see that it exists). Its Google side would be a"
  say "  user-managed key on a service account in $STG_ID, e.g. gh-staging-deploy@ (STAGING.md) or github-action-* (firebase init)."
  local sa any=0
  while read -r sa; do
    [[ -z "$sa" ]] && continue
    local keys; keys="$(gcloud iam service-accounts keys list --iam-account "$sa" --project "$STG_ID" --managed-by=user \
                        --format='value(name.basename(),validAfterTime,disabled)' 2>/dev/null || true)"
    [[ -z "$keys" ]] && continue
    any=1; bad "user-managed key(s) on $sa:"
    printf '%s\n' "$keys" | awk '{printf "          key %s… created %s disabled=%s\n", substr($1,1,8), $2, $3}'
  done < <(gcloud iam service-accounts list --project "$STG_ID" --format='value(email)' 2>/dev/null)
  [[ $any == 0 ]] && ok "no user-managed service-account keys exist in $STG_ID (the secret, if it exists in GitHub, holds no valid key)"
  say "  Key last-use (optional, read-only; needs the Policy Analyzer API, so it is only printed, not run):"
  say "    gcloud policy-intelligence query-activity --activity-type=serviceAccountKeyLastAuthentication --project=$STG_ID"
}

# ---- apply / plan ---------------------------------------------------------------------------------------------------
ensure_apis() {
  local p="$1" a enabled; enabled="$(gcloud services list --enabled --project "$p" --format='value(config.name)' 2>/dev/null)"
  for a in "${APIS[@]}"; do
    if grep -qx "$a" <<<"$enabled"; then ok "$p API $a enabled"; else w gcloud services enable "$a" --project "$p"; fi
  done
}
ensure_role() {
  local p="$1" role="$2"; shift 2; local perms=("$@") want have
  want="$(printf '%s\n' "${perms[@]}" | sort | tr '\n' ',' | sed 's/,$//')"
  # every permission must be allowed in custom roles, otherwise stop (fail closed, no silent fallback to a broader role)
  local testable; testable="$(gcloud iam list-testable-permissions "//cloudresourcemanager.googleapis.com/projects/$p" \
      --filter='NOT customRolesSupportLevel=NOT_SUPPORTED' --format='value(name)' 2>/dev/null)"
  local x; for x in "${perms[@]}"; do grep -qx "$x" <<<"$testable" || die "$x cannot be used in a custom role in $p (report; do not substitute)"; done
  if exists gcloud iam roles describe "$role" --project "$p"; then
    have="$(gcloud iam roles describe "$role" --project "$p" --format='value(includedPermissions)' | tr ';' '\n' | sort | tr '\n' ',' | sed 's/,$//')"
    [[ "$have" == "$want" ]] && ok "$p role $role already exact" || die "$p role $role exists with different permissions (have: $have); not changing it"
  else
    w gcloud iam roles create "$role" --project "$p" --title "$role" --stage GA \
      --description "Darts Scorer CI (issue #10). Managed by darts-infra-setup.sh." --permissions "$want"
  fi
}
ensure_pool() {
  local p="$1" pool; pool="$(pool_of "$p")"; local cond; cond="$(cond_of "$p")"
  if exists gcloud iam workload-identity-pools describe "$pool" --location global --project "$p"; then ok "$p pool $pool exists"
  else w gcloud iam workload-identity-pools create "$pool" --location global --project "$p" \
           --display-name "GitHub Actions ($pool)" --description "drknss89/darts-scorer (repository id $REPO_ID) only"; fi
  if exists gcloud iam workload-identity-pools providers describe "$PROVIDER" --workload-identity-pool "$pool" --location global --project "$p"; then
    local have; have="$(gcloud iam workload-identity-pools providers describe "$PROVIDER" --workload-identity-pool "$pool" --location global --project "$p" --format='value(attributeCondition)')"
    [[ "$have" == "$cond" ]] && ok "$p provider $pool/$PROVIDER condition exact" || die "$p provider $pool/$PROVIDER exists with a different condition; not changing it"
  else
    w gcloud iam workload-identity-pools providers create-oidc "$PROVIDER" --workload-identity-pool "$pool" --location global \
      --project "$p" --issuer-uri "$ISSUER" --attribute-mapping "$MAPPING" --attribute-condition "$cond" \
      --display-name "GitHub OIDC"
  fi
}
ensure_sa() {
  local name="$1" p="$2" display="$3" role="$4" env="$5" email="$1@$2.iam.gserviceaccount.com" num pool member
  num="$(num_of "$p")"; pool="$(pool_of "$p")"
  member="principalSet://iam.googleapis.com/projects/${num}/locations/global/workloadIdentityPools/${pool}/attribute.environment/${env}"
  if exists gcloud iam service-accounts describe "$email" --project "$p"; then ok "$email exists"
  else w gcloud iam service-accounts create "$name" --project "$p" --display-name "$display" \
           --description "Keyless (WIF) identity for GitHub environment $env. No keys. Issue #10."; fi
  if gcloud projects get-iam-policy "$p" --flatten='bindings[].members' --filter="bindings.members:serviceAccount:$email AND bindings.role:$role" --format='value(bindings.role)' 2>/dev/null | grep -qx "$role"; then
    ok "$email has $role"
  else w gcloud projects add-iam-policy-binding "$p" --member "serviceAccount:$email" --role "$role" --condition=None; fi
  if gcloud iam service-accounts get-iam-policy "$email" --project "$p" --flatten='bindings[].members' --format='value(bindings.role,bindings.members)' 2>/dev/null | grep -qF "roles/iam.workloadIdentityUser	$member"; then
    ok "$email impersonable only via environment $env"
  else w gcloud iam service-accounts add-iam-policy-binding "$email" --project "$p" --role roles/iam.workloadIdentityUser --member "$member"; fi
}

do_changes() {
  local p entry
  for p in "$STG_ID" "$SEC_ID"; do
    hdr "Changes for $p ($( [[ $p == "$STG_ID" ]] && echo 'Darts STG' || echo 'Darts SEC'))"
    ensure_apis "$p"
    ensure_role "$p" "$RULES_ROLE" "${RULES_PERMS[@]}"
    ensure_role "$p" "$VERIFY_ROLE" "${VERIFY_PERMS[@]}"
    ensure_pool "$p"
    for entry in "${SAS[@]}"; do IFS='|' read -r n pr d r e <<<"$entry"; [[ "$pr" == "$p" ]] && ensure_sa "$n" "$pr" "$d" "$r" "$e"; done
  done
}

# ---- verify (read-only) ---------------------------------------------------------------------------------------------
verify_all() {
  local p entry n pr d r e email num pool member
  for p in "$STG_ID" "$SEC_ID"; do
    hdr "Verify $p"
    pool="$(pool_of "$p")"; num="$(num_of "$p")"
    local c; c="$(gcloud iam workload-identity-pools providers describe "$PROVIDER" --workload-identity-pool "$pool" --location global --project "$p" --format='value(attributeCondition)' 2>/dev/null || true)"
    [[ "$c" == "$(cond_of "$p")" ]] && ok "provider $pool/$PROVIDER condition exact" || bad "provider $pool/$PROVIDER condition missing or different"
    local iss; iss="$(gcloud iam workload-identity-pools providers describe "$PROVIDER" --workload-identity-pool "$pool" --location global --project "$p" --format='value(oidc.issuerUri,state)' 2>/dev/null || true)"
    [[ "$iss" == "$ISSUER	ACTIVE" ]] && ok "issuer $ISSUER, ACTIVE" || bad "issuer/state: $iss"
    for entry in "${SAS[@]}"; do IFS='|' read -r n pr d r e <<<"$entry"; [[ "$pr" == "$p" ]] || continue
      email="$n@$p.iam.gserviceaccount.com"
      member="principalSet://iam.googleapis.com/projects/${num}/locations/global/workloadIdentityPools/${pool}/attribute.environment/${e}"
      local roles; roles="$(gcloud projects get-iam-policy "$p" --flatten='bindings[].members' --filter="bindings.members:serviceAccount:$email" --format='value(bindings.role)' 2>/dev/null | sort -u | tr '\n' ' ' | sed 's/ $//' || true)"
      [[ "$roles" == "$r" ]] && ok "$n project roles = $r only" || bad "$n project roles: '${roles}' (expected $r only)"
      local saPol; saPol="$(gcloud iam service-accounts get-iam-policy "$email" --project "$p" --flatten='bindings[].members' --format='value(bindings.role,bindings.members)' 2>/dev/null || true)"
      [[ "$saPol" == "roles/iam.workloadIdentityUser	$member" ]] && ok "$n impersonable only by environment $e" || bad "$n service-account policy: $(printf '%s' "$saPol" | redact | tr '\n' ';')"
      local k; k="$(gcloud iam service-accounts keys list --iam-account "$email" --project "$p" --managed-by=user --format='value(name)' 2>/dev/null | grep -c . || true)"
      [[ "${k:-0}" == 0 ]] && ok "$n has no user-managed keys" || bad "$n has $k user-managed key(s)"
    done
    local rr; for rr in "$RULES_ROLE" "$VERIFY_ROLE"; do
      exists gcloud iam roles describe "$rr" --project "$p" && ok "custom role $rr present" || bad "custom role $rr missing"; done
  done
  hdr "Verify existing SEC Hosting setup is unchanged"
  local c; c="$(gcloud iam workload-identity-pools providers describe github-actions --workload-identity-pool "$SEC_EXISTING_POOL" --location global --project "$SEC_ID" --format='value(attributeCondition)' 2>/dev/null || true)"
  [[ "$c" == "$SEC_EXISTING_COND" ]] && ok "SEC hosting provider condition unchanged" || bad "SEC hosting provider condition differs: $c"
  local roles; roles="$(gcloud projects get-iam-policy "$SEC_ID" --flatten='bindings[].members' --filter="bindings.members:serviceAccount:$SEC_EXISTING_SA" --format='value(bindings.role)' 2>/dev/null | sort -u | tr '\n' ' ' | sed 's/ $//')"
  [[ "$roles" == "roles/firebasehosting.admin" ]] && ok "github-security-deployer roles = Firebase Hosting Admin only" || bad "github-security-deployer roles: $roles"
  gcloud iam service-accounts get-iam-policy "$SEC_EXISTING_SA" --project "$SEC_ID" --flatten='bindings[].members' --format='value(bindings.role,bindings.members)' 2>/dev/null | redact | sed 's/^/  info  github-security-deployer binding: /'
  isolation_check
}

rollback_plan() {
  hdr "Rollback plan (printed only; run a line only after approval on issue #10)"
  local entry n p d r e num pool
  for entry in "${SAS[@]}"; do IFS='|' read -r n p d r e <<<"$entry"; num="$(num_of "$p")"; pool="$(pool_of "$p")"
    say "gcloud projects remove-iam-policy-binding $p --member serviceAccount:$n@$p.iam.gserviceaccount.com --role $r --condition=None"
    say "gcloud iam service-accounts disable $n@$p.iam.gserviceaccount.com --project $p     # reversible: 'enable'"
    say "gcloud iam service-accounts delete  $n@$p.iam.gserviceaccount.com --project $p     # undelete within 30 days; name reusable after 30 days"
  done
  for p in "$STG_ID" "$SEC_ID"; do pool="$(pool_of "$p")"
    say "gcloud iam workload-identity-pools providers disable $PROVIDER --workload-identity-pool $pool --location global --project $p   # instant cut-off, reversible"
    say "gcloud iam workload-identity-pools delete $pool --location global --project $p   # soft delete: 'undelete' within 30 days"
    say "gcloud iam roles delete $RULES_ROLE --project $p ; gcloud iam roles delete $VERIFY_ROLE --project $p   # 'undelete' within 7 days"
  done
  say "# APIs enabled by apply are harmless and are left enabled. Production is never involved."
  say "# Emergency stop for ALL new CI identities: disable the two providers (first two 'providers disable' lines)."
}

# ---- main -----------------------------------------------------------------------------------------------------------
case "$MODE" in
  inspect|plan|apply|verify|rollback-plan) ;;
  *) die "unknown mode '$MODE' (inspect | plan | apply | verify | rollback-plan)";;
esac
[[ "$MODE" == rollback-plan ]] && { rollback_plan; exit 0; }
preflight
case "$MODE" in
  inspect) inspect_project "$STG_ID" "Darts STG"; inspect_project "$SEC_ID" "Darts SEC"; staging_key_investigation; isolation_check ;;
  plan)    inspect_project "$STG_ID" "Darts STG"; inspect_project "$SEC_ID" "Darts SEC"; staging_key_investigation; do_changes
           hdr "Plan: $CHANGES change(s) would be made. Nothing was changed." ;;
  apply)   say; say "This creates the resources listed at the top of this script in $STG_ID and $SEC_ID only."
           read -r -p "Type APPLY to continue: " a; [[ "$a" == APPLY ]] || die "not confirmed"
           do_changes; hdr "Applied $CHANGES change(s). Now run: bash $0 verify" ;;
  verify)  verify_all ;;
esac
hdr "Done: $FAILS failure(s)"; [[ $FAILS == 0 ]] || exit 1
