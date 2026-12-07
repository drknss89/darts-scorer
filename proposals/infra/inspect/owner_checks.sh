#!/usr/bin/env bash
# Owner-only, READ-ONLY consolidated checks for issue #10 (revision 8). Run in Cloud Shell:
#
#   bash proposals/infra/inspect/owner_checks.sh <reviewed proposal commit sha>
#
# Runs O1-O4 and O6. It does NOT run the staging data check (O5) and reads NO production Auth accounts, e-mails,
# identifiers or database contents. Nothing is created, changed, deleted or deployed.
# O1 runs first using git only. If the checkout is not exactly the reviewed commit or has local changes, the script
# STOPS there and runs no other code from the checkout (revision 8).
# Full detail goes ONLY to a private log (~/darts-owner-checks/<time>.log, folder 700, file 600) after masking e-mail
# addresses and token-like strings; the terminal shows a short summary.
#
#   O1 checkout is exactly the reviewed commit and clean (gate for everything else)
#   O2 Google Cloud inventory incl. cross-environment relevance gate and deny-policy listing (darts_infra.py inspect)
#   O3 base plan: STG 14, SEC 6, LIVE 0 expected                       (darts_infra.py plan --phase base)
#   O4 custom-role support METADATA of the 2 Hosting permissions      (same rule as plan; metadata only)
#   O6 temporary GitHub CLI login for drknss89 removed                (yes/no only; no token is read)
#
# Owner-accepted finding ids (after the private review, section 22):  ACCEPT_BINDINGS="id1 id2" bash ...
# Exit 0 only if EVERY check passed; anything else exits 1 (2 = usage error).
set -uo pipefail
umask 077
want="${1:-}"
[[ "$want" =~ ^[0-9a-f]{40}$ ]] || { echo "usage: owner_checks.sh <40-hex reviewed commit sha>"; exit 2; }
root="$(cd "$(dirname "$0")/../../.." && pwd)" || exit 2
cd "$root" || exit 2
logdir="${DARTS_OWNER_LOG_DIR:-$HOME/darts-owner-checks}"; mkdir -p "$logdir" && chmod 700 "$logdir"
log="$logdir/$(date -u +%Y%m%dT%H%M%SZ).log"; : > "$log"; chmod 600 "$log"
acc=(); for id in ${ACCEPT_BINDINGS:-}; do [[ "$id" =~ ^[0-9a-f]{12}$ ]] || { echo "bad ACCEPT_BINDINGS id"; exit 2; }; acc+=(--accept-binding "$id"); done
declare -A ST DT
say(){ printf '%s\n' "$*" | tee -a "$log"; }
summary(){
  say ""; local overall=PASS
  for k in O1 O2 O3 O4 O6; do say "$(printf '%-3s %-10s %s' "$k" "${ST[$k]:-NOT_RUN}" "${DT[$k]:-stopped before this check}")"; [ "${ST[$k]:-}" = PASS ] || overall=FAIL; done
  say "O5  separate   staging data indicator check: not run here (separate command and approval)"
  say ""; say "OVERALL $overall  (log: $log; e-mails and tokens masked)"
  [ "$overall" = PASS ] && exit 0 || exit 1
}
say "Darts owner checks (read-only), reviewed commit $want"
# ---- O1 (git only; nothing from the checkout is executed before it passes)
head=$(git rev-parse HEAD 2>/dev/null); dirty=$(git status --porcelain --untracked-files=all 2>/dev/null | wc -l)
printf '\n===== O1 =====\nHEAD=%s local_changes=%s\n' "$head" "$dirty" >> "$log"
if [ "$head" = "$want" ] && [ "$dirty" = 0 ]; then ST[O1]=PASS; DT[O1]="checkout $head, clean"
else ST[O1]=FAIL; DT[O1]="checkout is not the reviewed commit or has local changes: STOPPED, no further code was run"; summary; fi

san(){ python3 proposals/infra/inspect/checks_lib.py sanitize; }
detail(){ printf '\n===== %s =====\n' "$1" >> "$log"; }
# ---- O2
detail O2; o2=$(python3 proposals/infra/setup/darts_infra.py inspect "${acc[@]}" 2>&1); rc=$?
printf '%s\n' "$o2" | san >> "$log"
n_fail=$(printf '%s\n' "$o2" | grep -c '^  FAIL')
case $rc in
  0) ST[O2]=PASS; DT[O2]="inventory complete, no failure, nothing unverified";;
  1) ST[O2]=FAIL; DT[O2]="$n_fail failed check(s); see log";;
  2) ST[O2]=UNVERIFIED; DT[O2]="required item(s) unverified or findings to review; see log (accept only after review)";;
  *) ST[O2]=FAIL; DT[O2]="inspect exited $rc";;
esac
# ---- O3
detail O3; plan=$(python3 proposals/infra/setup/darts_infra.py plan --phase base "${acc[@]}" 2>&1); rc=$?
printf '%s\n' "$plan" | sed -E 's/--description .*//' | san >> "$log"
cnt(){ printf '%s\n' "$plan" | grep -E '^\s+WOULD' | grep -cE -- "(--project|projects add-iam-policy-binding) $1( |$)"; }
s=$(cnt darts-scorer-staging); e=$(cnt darts-scorer-security); l=$(cnt darts-scorer-c9db4)
nd=$(printf '%s\n' "$plan" | grep -cE '^\s+DEFERRED ')
dtxt=""; [ "$nd" -gt 0 ] && dtxt="; $nd permission(s) DEFERRED to apply-time revalidation (listed in the log)"
if [ $rc -eq 0 ] && [ "$s" = 14 ] && [ "$e" = 6 ] && [ "$l" = 0 ]; then ST[O3]=PASS; DT[O3]="STG 14, SEC 6, LIVE 0 (nothing changed)$dtxt"
elif [ $rc -eq 2 ]; then
  # revision 14: say WHY plan stopped. Exit 2 = "BLOCKED: N required inspection(s)"; each unaccepted relevance finding
  # is one of them (ids printed by inspect). Anything else unverified is counted separately.
  ids=$(printf '%s\n' "$plan" | grep -E '^\s+UNVERIFIED' | grep -oE 'id [0-9a-f]{12}: confirm' | cut -d' ' -f2 | sort -u | tr '\n' ' ')
  nid=$(printf '%s' "$ids" | wc -w); nall=$(printf '%s\n' "$plan" | grep -cE '^\s+UNVERIFIED')
  ST[O3]=FAIL; DT[O3]="blocked by design (exit 2): $nid unaccepted finding(s): ${ids:-none}; other unverified items: $((nall - nid)); nothing planned"
elif [ $rc -ne 0 ]; then ST[O3]=FAIL; DT[O3]="plan did not complete (exit $rc); see log"
else ST[O3]=FAIL; DT[O3]="unexpected counts STG $s, SEC $e, LIVE $l (expected 14/6/0); review before I2"; fi
# ---- O4 (JSON + the same metadata rule as plan)
detail O4; errf=$(mktemp); o4json=$(gcloud iam list-testable-permissions //cloudresourcemanager.googleapis.com/projects/darts-scorer-staging \
  --filter='name:(firebasehosting.sites.get OR firebasehosting.sites.update)' --format=json 2>"$errf"); rc=$?
{ printf '%s\n' "$o4json"; cat "$errf"; } | san >> "$log"; rm -f "$errf"
o4line=$(printf '%s' "$o4json" | python3 proposals/infra/inspect/checks_lib.py o4); prc=$?
if [ $rc -eq 0 ] && [ $prc -eq 0 ]; then ST[O4]=PASS; DT[O4]="$o4line (metadata only; deploy/rollback proof is H3/H4)"
else ST[O4]=FAIL; DT[O4]="${o4line:-no output} (gcloud exit $rc): decision H5 before I2, no admin fallback"; fi
# ---- O6 (targeted at the temporary drknss89 GitHub CLI login only; prints nothing secret)
detail O6; left=()
if command -v gh >/dev/null 2>&1 && gh auth status --hostname github.com 2>&1 | grep -qE '(account|as) drknss89\b'; then left+=("gh still logged in as drknss89"); fi
if git config --global --get-all credential.https://github.com.helper 2>/dev/null | grep -q 'gh auth git-credential'; then left+=("gh git credential helper still configured"); fi
if [ -f "$HOME/.git-credentials" ] && grep -qE '://drknss89(:[^@]*)?@github\.com' "$HOME/.git-credentials"; then left+=("~/.git-credentials holds a drknss89 github.com entry"); fi
if [ -f "$HOME/.bash_history" ] && grep -qE 'gh[opsu]_[A-Za-z0-9]{20,}' "$HOME/.bash_history"; then left+=("shell history holds a token-like value"); fi
printf '%s\n' "${left[@]:-nothing left}" >> "$log"
if [ ${#left[@]} -eq 0 ]; then ST[O6]=PASS; DT[O6]="no drknss89 CLI login, helper, stored credential or token-like history line found locally"
else ST[O6]=FAIL; DT[O6]="$(IFS='; '; echo "${left[*]}") (see IMPLEMENTATION-PLAN.md section 20)"; fi
summary
