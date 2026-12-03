# Staging candidate: security hardening V1 (branch `staging/security-hardening-v1`)

Built from tested commit `c8aabf6f93faf8c6eaa88711b0818f47a74b85d8` by `tools/make_staging.py`. **Never merge this branch into `main`.**
Nothing here is deployed automatically. Deploying staging, publishing staging rules and every production step
need the owner's explicit approval (issue #10). Full plan, device checklist, backup, rollback and the 48-hour
transition plan: `SECURITY-V1-RELEASE.md`.

## What differs from `c8aabf6`
- `index.html`, `camera.html`: `FIREBASE_CONFIG` = darts-scorer-staging; `MAILER = null`, `EMAILJS = null` (no email).
- Amber "STAGING · security hardening c8aabf6" banner (thin stripe during play; taps pass through), STAGING titles.
- `manifest.webmanifest`: "Darts Scorer STAGING (security)", own `id` (installs separately). `sw.js`: cache `darts-staging-sec-v1`.
- Icons: the owner-approved staging icons from `staging/professional-v2` (f18edd4).
- Not served: `firebase.json` (Hosting only: no `database` section, so a deploy can never touch rules), `.firebaserc`,
  `scripts/build-staging.sh` (11-file allowlist, safety checks, SHA-256 list), this file.

## Isolation
- Separate origin: deploy to a **preview channel** (`security-v1`), not the live staging site, so the earlier
  staging build at https://darts-scorer-staging.web.app stays as it is.
- Separate data: the darts-scorer-staging database and accounts. No production project in any served file.
- Shared caveat: the preview channel uses the same staging **database** as the earlier staging build. Publishing the
  transitional rules there (step 2) retires the `players` grant for that older staging build too.

## Deploy (Cloud Shell, owner only, after approval)
```bash
cd ~/darts-scorer && git fetch origin && git checkout staging/security-hardening-v1 && git pull --ff-only
git log -1 --format=%H                     # must equal the staging commit reported on issue #10
bash scripts/build-staging.sh              # safety checks + dist/ + SHA-256 list (compare with issue #10)
firebase hosting:channel:deploy security-v1 --project darts-scorer-staging --expires 14d
```
Firebase prints the channel URL (`https://darts-scorer-staging--security-v1-….web.app`). If sign-in says the domain
isn't authorised: Firebase console (darts-scorer-staging) → Authentication → Settings → Authorized domains → add it.

## Staging database rules (owner only, after approval, staging project only)
1. Console → darts-scorer-staging → Realtime Database → Rules → copy the current rules into a private note (rollback).
2. Paste `rules/database.rules.transitional.json` from this branch → Publish. (Final rules later, after the
   transition test; see SECURITY-V1-RELEASE.md.)
