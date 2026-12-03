# Issue #10, Phase A (transitional rules) live verification on darts-scorer-staging
Run 2026-12-03 15:44 ET. Staging candidate f040bb6 (served bytes = dist/ of that commit: see served_sha256.txt).
Backend: live darts-scorer-staging (transitional rules, published by the owner). Pages served from the test machine (localhost):
exact build for the AUTH checks, the same build + one test-hook line for driving the app, and the permanent staging
client (byte-identical to https://darts-scorer-staging.web.app) + hook for the LEGACY checks.
Result: 91 PASS, 0 FAIL, 4 SKIP (manual). Disposable accounts @example.com; passwords generated at run time, never stored here.
Nothing deleted; rules, hosting and production untouched.
