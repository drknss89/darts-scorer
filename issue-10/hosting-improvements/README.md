# Issue #10, staging hosting improvements (robots meta tag, / no-cache)
Candidate `05cace6dd357e6ab3e828dd75fcc27d2353705c8` (only tools/make_staging.py changed vs 61757ab; app index.html blob unchanged 32588a7).
Staging candidate `295a42f75779b06806e8b4a925e78660ea89aab5`. Not deployed.
- staging_sha256.txt: dist/ (build-staging.sh output) + scripts/config.
- ../preview-verify/verify-preview.sh: updated (new checksums, / no-cache, robots meta, channel-aware X-Robots-Tag). Self-tested with fakehost.py.
- phase_a_rerun*: Phase A live suite on the new build (localhost pages, live staging backend, transitional rules): 92 pass, 0 fail, 4 manual.
- staging_tool.log: tests/staging 70/70.
