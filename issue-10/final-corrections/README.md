# Issue #10, final corrections evidence
Release candidate: `728e8c3e2bb1c084179ab46c4bd31362de843402` (`security-hardening-v1`), index.html blob `32588a759bcf6ec9243d7d29c0245f9e5f479c14`.
All suites ran on the tree of `df2c05b7fd83773b094fe8c1a45db01dd9d23c7b`; `728e8c3` only adds `STAGING_BASE` to `tools/make_staging.py` (not served, not part of any test).
Staging candidate: `1fc66a3a41ef2ee31d32503231508b8bfb24670a` (`staging/security-hardening-v1`) = 728e8c3 + staging overlay. Not deployed.
Emulator only (`demo-` projects). No live database access.
- logs/: rules, compat, phase2–6, cleanup, measure, equivalence, audits; logs/local: local UI suite (t12 fails on production too).
- t93.py: Cricket tap-area test; t42.py: Killer test using SKIP instead of removing the overlay from the DOM.
- staging_dist_sha256.txt: every file `scripts/build-staging.sh` puts in dist/.
