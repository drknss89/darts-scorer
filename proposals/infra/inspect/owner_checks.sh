#!/usr/bin/env bash
# Owner-only, READ-ONLY consolidated checks for issue #10 (Phase I1 follow-up). Run in Cloud Shell from the proposal
# checkout at the commit named in the report. Nothing is created, changed, deleted, deployed or exported; no token,
# e-mail, user id or record is printed. Output goes to the screen and to ~/darts-owner-checks/<time>.log (mode 600).
#
#   bash proposals/infra/inspect/owner_checks.sh <expected proposal commit sha>
#
#   O1  checkout is exactly the reviewed commit
#   O2  Google Cloud inventory incl. effective-access indicators          (darts_infra.py inspect)
#   O3  base plan with the least-privilege Hosting role, per-project count (darts_infra.py plan --phase base)
#   O4  custom-role support of the two Hosting permissions               (gcloud iam list-testable-permissions)
#   O5  staging data isolation, counts only                               (staging_isolation.py; asks once, hidden, optional)
#   O6  local GitHub CLI credential cleanup state, yes/no only            (no token is read or shown)
set -uo pipefail
umask 077
want="${1:?usage: owner_checks.sh <expected commit sha>}"
cd "$(dirname "$0")/../../.." || exit 2
mkdir -p ~/darts-owner-checks && log=~/darts-owner-checks/$(date -u +%Y%m%dT%H%M%SZ).log
exec > >(tee "$log") 2>&1
echo "== O1 checkout"; head=$(git rev-parse HEAD); echo "HEAD $head"
[ "$head" = "$want" ] || { echo "STOP: checkout is not the reviewed commit"; exit 2; }
[ -z "$(git status --porcelain)" ] && echo "working tree clean" || { echo "STOP: local changes present"; exit 2; }

echo; echo "== O2 inventory"; python3 proposals/infra/setup/darts_infra.py inspect; echo "O2 exit $?"

echo; echo "== O3 base plan"
plan=$(python3 proposals/infra/setup/darts_infra.py plan --phase base); rc=$?
printf '%s\n' "$plan" | grep -E '^\s+WOULD' | sed -E 's/--description .*//; s/--permissions ([^ ]+).*/--permissions \1/'
for p in darts-scorer-staging darts-scorer-security darts-scorer-c9db4; do
  printf 'O3 %-24s %s change(s)\n' "$p" "$(printf '%s\n' "$plan" | grep -E '^\s+WOULD' | grep -cE -- "(--project|projects add-iam-policy-binding) $p( |$)")"
done
printf '%s\n' "$plan" | tail -1; echo "O3 exit $rc"

echo; echo "== O4 Hosting permissions in custom roles (staging)"
gcloud iam list-testable-permissions //cloudresourcemanager.googleapis.com/projects/darts-scorer-staging \
  --filter='name:(firebasehosting.sites.get OR firebasehosting.sites.update)' --format='value(name,customRolesSupportLevel)'
echo "O4 exit $? (SUPPORTED or TESTING expected for both; NOT_SUPPORTED = stop, owner decision, no fallback)"

echo; echo "== O5 staging data isolation"; python3 proposals/infra/inspect/staging_isolation.py; echo "O5 exit $?"

echo; echo "== O6 local GitHub CLI credential state (yes/no only)"
yn(){ if eval "$1" >/dev/null 2>&1; then echo yes; else echo no; fi; }
echo "gh hosts file present:                 $(yn 'test -s ~/.config/gh/hosts.yml')"
echo "gh hosts file holds an oauth token:    $(yn "grep -q oauth_token ~/.config/gh/hosts.yml")"
echo "git credential helper for github.com:  $(yn "git config --global --get-regexp '^credential\..*github\.com.*\.helper'")"
echo "~/.git-credentials mentions github.com: $(yn "grep -q github.com ~/.git-credentials")"
echo "shell history holds a gh_/ghp_ token:   $(yn "grep -qE 'gh[opsu]_[A-Za-z0-9]{20,}' ~/.bash_history")"
echo; echo "Done. Log: $log (contains no secrets; paste it into the issue or keep it)."
