# Staging candidate: security hardening V1 (branch `staging/security-hardening-v1`)

Built from tested commit `728e8c3e2bb1c084179ab46c4bd31362de843402` by `tools/make_staging.py`. **Never merge this branch into `main`.**
Nothing here is deployed automatically. Deploying staging, publishing staging rules and every production step
need the owner's explicit approval (issue #10). Full plan, device checklist, backup, rollback and the 48-hour
transition plan: `SECURITY-V1-RELEASE.md`.

## What differs from `728e8c3`
- `index.html`, `camera.html`: `FIREBASE_CONFIG` = darts-scorer-staging; `MAILER = null`, `EMAILJS = null` (no email).
- Amber "STAGING · security hardening 728e8c3" banner (thin stripe during play; taps pass through), STAGING titles.
- `manifest.webmanifest`: "Darts Scorer STAGING (security)", own `id` (installs separately). `sw.js`: cache `darts-staging-sec-v1`.
- Icons: the owner-approved staging icons from `staging/professional-v2` (f18edd4).
- Not served: `firebase.json` (Hosting only: no `database` section, so a deploy can never touch rules), `.firebaserc`,
  `scripts/build-staging.sh` (11-file allowlist, safety checks, SHA-256 list), this file.

## Isolation
- Own origin: a **preview channel** (`security-v1`), so the permanent staging site https://darts-scorer-staging.web.app
  (the graphical build) is not changed.
- Own data: the darts-scorer-staging database and accounts; no production project in any served file (checked by
  `scripts/build-staging.sh`). The banner shows the Firebase project actually in use and the measured connection times.
- Shared: the preview and the permanent staging site use the **same staging database**, so rule changes affect both
  (see SECURITY-V1-RELEASE.md §2 for the restore step).

## Owner steps (Cloud Shell), after approval: SECURITY-V1-RELEASE.md §2
```bash
cd ~/darts-scorer && git fetch origin && git checkout staging/security-hardening-v1 && git pull --ff-only
git log -1 --format=%H                         # must equal the staging commit on issue #10
bash scripts/staging-rules.sh check            # identity: account, project list, hosting channels (read-only)
bash scripts/staging-rules.sh backup-data      # private copy of the staging database (read-only)
# console: copy the current staging rules into ~/stg-backup/staging-rules-original.json (nano)
bash scripts/build-staging.sh                  # safety checks + SHA-256 list (compare with issue #10)
firebase hosting:channel:deploy security-v1 --project darts-scorer-staging --expires 14d
bash scripts/staging-rules.sh publish transitional   # phase A
bash scripts/staging-rules.sh publish final          # phase B
bash scripts/staging-rules.sh restore                # end: the original staging rules back
```
