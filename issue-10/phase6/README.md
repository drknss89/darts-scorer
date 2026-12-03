# Issue #10, Phase 6 evidence
Tested commit: `c8aabf6f93faf8c6eaa88711b0818f47a74b85d8` (branch `security-hardening-v1`), index.html blob `93d5a0c879509459fd0ddf29dff2f9abe828a922`.
Staging candidate: `896f387e399cb781b7fef8949655374616d23b93` (branch `staging/security-hardening-v1`, not deployed).
All online tests: Firebase emulators only (`demo-` projects). No live database, no deployment.

- `logs/`: rules, compat (production client under transitional/final), phase2, phase3, phase4, cleanup, phase5,
  phase4b (`p4b.log` first run with one test-timing failure, `p4b2.log` after the test fix), measure, phase6, equiv, audits.
- `logs/local/`: local UI suite (no Firebase). t12/t17/t42/t92 failures also fail on production main.
- `audits/`: contrast and axe/layout results for this branch and for production main (115 screens × 5 sizes).
- `phase6_results.json`: every Phase 6 check.
- `staging_build_smoke_fold_cover.png`: the staging build (dist/) opened at Fold cover size: banner, staging project, no errors.
