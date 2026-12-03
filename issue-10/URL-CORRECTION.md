# Correction: Security V1 preview URL (2026-12-03)
Correct host (from Firebase): `darts-scorer-staging--security-v1-baol9ycz.web.app` (lower-case **L** after "bao").
Wrong host used in Claude's earlier instructions: `…bao19ycz…` (digit **1**). Claude also wrongly told the owner that the
owner's correct spelling was a typo. The wrong host made one verification run report 44 failures (host not found).

Occurrences found by audit (all branches + qa-evidence + issue #10 comments):
- issue-10/preview-verify/verify-preview.sh: wrong default URL → replaced by the staging branch's verifier (no default
  URL, `--resolve` via `preview-url.sh`, stops early on a wrong host).
- issue-10/preview-verify/README.md: corrected.
- issue-10/branding-final/sec-deploy.sh line 34: historic record of the script that was run on 2026-12-03; kept
  unchanged as evidence; superseded (future deploy scripts resolve the URL with scripts/preview-url.sh).
- Issue #10 comments 7391907745, 7392187773, 7392517720, 7393032119, 7393393278, 7393689517: corrected in place with a
  visible correction note.
- security-hardening-v1, staging/security-hardening-v1, main, staging/professional-v2: no hard-coded preview URL
  (enforced by tests/staging/test_preview_tools.py on the staging branch).
