# Staging build (branch `staging/professional-v2` only)

This branch is the Professional Gameplay V2 build (16e8f75) set up for the separate Firebase project
**darts-scorer-staging**. It must never be merged into `main`.

## What differs from 16e8f75
- `index.html`, `camera.html`: `FIREBASE_CONFIG` = darts-scorer-staging (public web config). No production project left in any served file.
- `index.html`: `MAILER = null`, `EMAILJS = null` → `canEmail()` is false, so no recap email can be sent.
- Visible label: amber "STAGING" banner (thin stripe during play, taps pass through), page title "Darts Scorer STAGING", loading screen says STAGING, camera page title "STAGING – …".
- `manifest.webmanifest`: name "Darts Scorer STAGING", short name "Darts STG", own `id`.
- `sw.js`: cache `darts-staging-v2` (production uses `darts-v6`; bumped from v1 when the icons changed).
- Icons: owner-approved Precision V3 staging icons (with STAGING banner), installed byte-for-byte from `precision-v3-staging-icons.zip`:
  icon-192.png e583c176…cfaef861, icon-512.png f119d668…cd766a8278f, icon-maskable-512.png 7b778fdd…e6931c2, apple-touch-icon.png e35fb181…6cfe3 (SHA-256).
- New, not served: `firebase.json`, `.firebaserc`, `scripts/build-staging.sh`, `database.rules.staging.json` (reference copy), `.github/workflows/deploy-staging.yml`, this file.

## Hosting allowlist
`scripts/build-staging.sh` copies only these 11 files into `dist/` (Firebase Hosting `public`):
index.html, camera.html, sw.js, manifest.webmanifest, animation-engine.js, halveit-anim.js, killer-skull.webp,
icon-192.png, icon-512.png, icon-maskable-512.png, apple-touch-icon.png.
It aborts if index.html or camera.html isn't on `darts-scorer-staging`, if any served file mentions the production
project or mailer, or if email isn't disabled. `firebase.json` runs it automatically before every hosting deploy.
`firebase.json` has no `database` section, so a deploy can never overwrite the database rules.

## Deploy from Cloud Shell (only after the owner approves)
```bash
cd ~/darts-scorer
git fetch origin
git checkout staging/professional-v2
git pull --ff-only
git log -1 --format=%H          # must equal the commit reported on issue #9
firebase --version || npm install -g firebase-tools
firebase login --no-localhost   # skip if already logged in
firebase use staging            # = darts-scorer-staging
bash scripts/build-staging.sh   # dry run: builds dist/ and runs the safety checks
firebase deploy --only hosting --project darts-scorer-staging
```
Site: https://darts-scorer-staging.web.app (Firebase adds this domain to Auth's authorised domains automatically).

## Optional: manual GitHub Actions deploy (not in use)
The owner chose Cloud Shell. GitHub only registers a `workflow_dispatch` workflow when the file is on the default branch, so this one can't be run while it lives only on this branch; `main` is deliberately not changed for it.
`.github/workflows/deploy-staging.yml` runs only from the Actions tab ("Run workflow"), only on
`staging/professional-v2`, deploys Hosting only, to darts-scorer-staging only. To enable it:
1. Google Cloud console (project darts-scorer-staging) → IAM → Service accounts → create `gh-staging-deploy`
   with roles **Firebase Hosting Admin** and **API Keys Viewer** only. Create a JSON key.
2. GitHub → Settings → Environments → new environment `staging`; Deployment branches: only `staging/professional-v2`.
3. In that environment add secret `FIREBASE_SERVICE_ACCOUNT_DARTS_SCORER_STAGING` = the JSON key. Delete the downloaded key file afterwards.
The key can only deploy staging Hosting; it has no access to production.

## Database rules
`database.rules.staging.json` mirrors the documented production model: `games` and `players` readable/writable by
any signed-in user (the camera link lives under `games/{CODE}/cam`, so it's covered); `users/{uid}` only by that user.
Compare it with the live rules in the console; it isn't deployed by anything here.
