# Staging candidate: security hardening V1 (branch `staging/security-hardening-v1`)

Built from tested commit `039f04e4c29de03a17a700257e4bc48f53a361aa` by `tools/make_staging.py`. **Never merge this branch into `main`.**
Nothing here is deployed automatically. Deploying staging, publishing staging rules and every production step
need the owner's explicit approval (issue #10). Full plan, device checklist, backup, rollback and the 48-hour
transition plan: `SECURITY-V1-RELEASE.md`.

## What differs from `039f04e`
- `index.html`, `camera.html`: `FIREBASE_CONFIG` = darts-scorer-staging; `MAILER = null`, `EMAILJS = null` (no email).
- Amber "STAGING · security hardening 039f04e" banner (thin stripe during play; taps pass through), STAGING titles.
- `<meta name="robots" content="noindex, nofollow">` in both pages (preview channels serve their own `X-Robots-Tag: noindex`
  instead of the configured header). Hosting: `/` gets `Cache-Control: no-cache` like `index.html` (both checked by build-staging.sh).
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
  (SECURITY-V1-RELEASE.md §2: after Phase B, `rollback` returns to the transitional rules; `restore original` is a
  separate, separately approved end step; `emergency-restore` is for emergencies only).

## Owner steps (Cloud Shell), after approval: SECURITY-V1-RELEASE.md §2
`scripts/staging-rules.sh` (tested copy of `tools/staging-rules.sh`) fixes the project and database instance, sets the
quota project, checks every exit code, validates and atomically saves backups (600, outside any git repo) and never
prints their contents. Run `bash scripts/staging-rules.sh` with no arguments for the command list.

## Security V1 preview branding (approved on issue #10, comment 7393178646)
Applied on this branch by `tools/brand_security_preview.py` (idempotent; run after `tools/make_staging.py` if the overlay
is ever regenerated):
- Manifest `name` "Darts Scorer SECURITY", `short_name` "Darts SEC"; icon URLs `?v=sec2`. `id`, `start_url`, `scope` unchanged.
- Icons: the approved Precision V3 staging artwork (f18edd4) with the yellow STAGING badge replaced by a red SECURITY badge
  in the same place (maskable badge inside the 80% safe zone).
- Red environment banner with white text: "SECURITY TESTING · V1 · build <commit> · project … · email off" + timings.
- Page titles "Darts Scorer SECURITY" and "SECURITY – Darts Scorer · Camera".
- `sw.js` cache `darts-staging-sec-v2` (was v1) so installed copies drop the cached old manifest and icons.

## Preview URL: always resolve it, never type it
The preview host contains a random hash (`security-v1-<hash>.web.app`) that is easy to mistranscribe (the Security V1
hash has a lower-case L, not a digit 1). Use:
```bash
bash scripts/preview-url.sh                      # prints the URL Firebase reports for channel security-v1 (validated)
bash scripts/verify-preview.sh --resolve         # full preview check against that URL
bash scripts/verify-preview.sh https://darts-scorer-staging.web.app --headers-only   # permanent site headers
```
`preview-url.sh` accepts only one channel with that id on site darts-scorer-staging of project darts-scorer-staging,
with an https URL of the expected form that hasn't expired; anything else stops it. `verify-preview.sh` has no default
URL, refuses hosts outside darts-scorer-staging, and stops before any check if `/` doesn't answer 200.
Tests: `python3 tests/staging/test_preview_tools.py`.

## Future preview deployments (after explicit approval only)
```bash
bash scripts/deploy-preview.sh <approved 40-character commit SHA> <expected live rules: original|transitional|final>
```
Before deploying it checks: branch, clean tree, HEAD = the approved SHA, `release/tooling.sha256`, the live rules state
(must equal the expected one), the preview URL from Firebase, and that every built file matches
`release/preview-dist.sha256`. After deploying: unchanged URL, `verify-preview.sh --resolve` with 0 failures, the
permanent site's headers, and the rules state again. Any failure stops with `STOP:` (exit 1).
Tests: `python3 tests/staging/test_deploy_preview.py`.
