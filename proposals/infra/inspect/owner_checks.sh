#!/usr/bin/env bash
# Owner-only, READ-ONLY consolidated checks for issue #10 (revision 6). Run in Cloud Shell:
#
#   bash proposals/infra/inspect/owner_checks.sh <reviewed proposal commit sha>
#
# Runs O1-O4 and O6. It does NOT run the staging data check (O5, separate command, separate approval) and reads
# NO production Auth accounts, e-mails, identifiers or database contents. Nothing is created, changed, deleted or
# deployed; no token, e-mail or identifier is printed. Full detail goes ONLY to a private log
# (~/darts-owner-checks/<time>.log, folder 700, file 600); the terminal shows a short summary.
#
#   O1 checkout is exactly the reviewed commit and clean
#   O2 Google Cloud inventory incl. cross-environment relevance gate      (darts_infra.py inspect)
#   O3 base plan: STG 14, SEC 6, LIVE 0 expected                           (darts_infra.py plan --phase base)
#   O4 custom-role SUPPORT METADATA of the 2 Hosting permissions          (metadata only; deploy/rollback proof is H3/H4)
#   O6 temporary GitHub CLI login for drknss89 removed                    (yes/no only; no token is read)
#
# Owner-accepted findings from O2 (ids it prints) can be passed as:  ACCEPT_BINDINGS="id1 id2" bash ...owner_checks.sh <sha>
# Exit 0 only if EVERY check passed; any failure, unverified item or unexpected count gives exit 1.
set -uo pipefail
umask 077
want="${1:-}"
[[ "$want" =~ ^[0-9a-f]{40}$ ]] || { echo "usage: owner_checks.sh <40-hex reviewed commit sha>"; exit 2; }
root="$(cd "$(dirname "$0")/../../.." && pwd)" || exit 2
cd "$root" || exit 2
logdir="${DARTS_OWNER_LOG_DIR:-$HOME/darts-owner-checks}"; mkdir -p "$logdir" && chmod 700 "$logdir"
log="$logdir/$(date -u +%Y%m%dT%H%M%SZ).log"; : > "$log"; chmod 600 "$log"
declare -A ST DT
say(){ printf '%s\n' "$*" | tee -a "$log"; }
detail(){ printf '\n===== %s =====\n' "$1" >> "$log"; }
acc=(); for id in ${ACCEPT_BINDINGS:-}; do [[ "$id" =~ ^[0-9a-f]{12}$ ]] || { echo "bad ACCEPT_BINDINGS id"; exit 2; }; acc+=(--accept-binding "$id"); done

say "Darts owner checks (read-only), reviewed commit $want"
# ---- O1
detail O1; head=$(git rev-parse HEAD 2>>"$log"); dirty=$(git status --porcelain 2>>"$log" | wc -l)
echo "HEAD=$head local_changes=$dirty" >> "$log"
if [ "$head" = "$want" ] && [ "$dirty" = 0 ]; then ST[O1]=PASS; DT[O1]="checkout $head, clean"
else ST[O1]=FAIL; DT[O1]="checkout is not the reviewed commit or has local changes"; fi
# ---- O2
detail O2; python3 proposals/infra/setup/darts_infra.py inspect "${acc[@]}" >> "$log" 2>&1; rc=$?
n_un=$(grep -c '^  UNVERIFIED' "$log"); n_fail=$(grep -c '^  FAIL' "$log")
case $rc in
  0) ST[O2]=PASS; DT[O2]="inventory complete, no failure";;
  1) ST[O2]=FAIL; DT[O2]="$n_fail failed check(s); see log";;
  2) ST[O2]=UNVERIFIED; DT[O2]="required item(s) unverified or cross-environment findings to review; see log (accept only after review)";;
  *) ST[O2]=FAIL; DT[O2]="inspect exited $rc";;
esac
# ---- O3
detail O3; plan=$(python3 proposals/infra/setup/darts_infra.py plan --phase base "${acc[@]}" 2>&1); rc=$?
printf '%s\n' "$plan" | sed -E 's/--description .*//' >> "$log"
cnt(){ printf '%s\n' "$plan" | grep -E '^\s+WOULD' | grep -cE -- "(--project|projects add-iam-policy-binding) $1( |$)"; }
s=$(cnt darts-scorer-staging); e=$(cnt darts-scorer-security); l=$(cnt darts-scorer-c9db4)
if [ $rc -eq 0 ] && [ "$s" = 14 ] && [ "$e" = 6 ] && [ "$l" = 0 ]; then ST[O3]=PASS; DT[O3]="STG 14, SEC 6, LIVE 0 (nothing changed)"
elif [ $rc -ne 0 ]; then ST[O3]=FAIL; DT[O3]="plan did not complete (exit $rc); see log"
else ST[O3]=FAIL; DT[O3]="unexpected counts STG $s, SEC $e, LIVE $l (expected 14/6/0); review before I2"; fi
# ---- O4
detail O4; o4=$(gcloud iam list-testable-permissions //cloudresourcemanager.googleapis.com/projects/darts-scorer-staging \
  --filter='name:(firebasehosting.sites.get OR firebasehosting.sites.update)' --format='value(name,customRolesSupportLevel)' 2>>"$log"); rc=$?
printf '%s\n' "$o4" >> "$log"
lvl(){ printf '%s\n' "$o4" | awk -v p="$1" '$1==p{print $2}'; }
g=$(lvl firebasehosting.sites.get); u=$(lvl firebasehosting.sites.update)
if [ $rc -eq 0 ] && [[ "$g" =~ ^(SUPPORTED|TESTING)$ ]] && [[ "$u" =~ ^(SUPPORTED|TESTING)$ ]]; then
  ST[O4]=PASS; DT[O4]="sites.get=$g sites.update=$u (metadata only; not proof that deploy/rollback works)"
else ST[O4]=FAIL; DT[O4]="sites.get=${g:-missing} sites.update=${u:-missing} (exit $rc): decision H5 before I2, no admin fallback"; fi
# ---- O6 (targeted at the temporary drknss89 GitHub CLI login only; prints nothing secret)
detail O6; left=()
if command -v gh >/dev/null 2>&1 && gh auth status --hostname github.com 2>&1 | grep -qE '(account|as) drknss89\b'; then left+=("gh still logged in as drknss89"); fi
if git config --global --get-all credential.https://github.com.helper 2>/dev/null | grep -q 'gh auth git-credential'; then left+=("gh git credential helper still configured"); fi
if [ -f "$HOME/.git-credentials" ] && grep -qE '://drknss89(:[^@]*)?@github\.com' "$HOME/.git-credentials"; then left+=("~/.git-credentials holds a drknss89 github.com entry"); fi
if [ -f "$HOME/.bash_history" ] && grep -qE 'gh[opsu]_[A-Za-z0-9]{20,}' "$HOME/.bash_history"; then left+=("shell history holds a token-like value"); fi
printf '%s\n' "${left[@]:-nothing left}" >> "$log"
if [ ${#left[@]} -eq 0 ]; then ST[O6]=PASS; DT[O6]="no drknss89 CLI login, helper, stored credential or token-like history line found locally"
else ST[O6]=FAIL; DT[O6]="$(IFS='; '; echo "${left[*]}") (see IMPLEMENTATION-PLAN.md section 20)"; fi
# ---- summary
say ""; overall=PASS
for k in O1 O2 O3 O4 O6; do say "$(printf '%-3s %-10s %s' "$k" "${ST[$k]}" "${DT[$k]}")"; [ "${ST[$k]}" = PASS ] || overall=FAIL; done
say "O5  separate   staging data indicator check: not run here (separate command and approval)"
say ""; say "OVERALL $overall  (log: $log; contains no secrets)"
[ "$overall" = PASS ] && exit 0 || exit 1
