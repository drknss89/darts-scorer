# Staging build (branch `staging/professional-v2` only)

This branch is the Professional Gameplay V2 build (16e8f75) set up for the separate Firebase project
**darts-scorer-staging**. It must never be merged into `main`.

## What differs from 16e8f75
- `index.html`, `camera.html`: `FIREBASE_CONFIG` = darts-scorer-staging (public web config). No production project left in any served file.
- `index.html`: `MAILER = null`, `EMAILJS = null` → `canEmail()` is false, so no recap email can be sent.
- Visible label: amber "STAGING" banner (thin stripe during play, taps pass through), page title "Darts Scorer STAGING", loading screen says STAGING, camera page title "STAGING – …".
- `manifest.webmanifest`: name "Darts Scorer STAGING", short name "Darts STG", own `id`.
- `sw.js`: cache `darts-staging-v1` (production uses `darts-v6`).
- Icons: unchanged from 16e8f75. **Blocker: the owner-approved Precision V3 icon files have not been supplied yet.**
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

## Optional: manual GitHub Actions deploy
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
