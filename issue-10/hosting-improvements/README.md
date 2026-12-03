# Issue #10, staging hosting improvements (robots meta tag, / no-cache)
Candidate `039f04e4c29de03a17a700257e4bc48f53a361aa` (vs 61757ab: tools/make_staging.py + one staging-tool test timing fix;
app index.html blob unchanged 32588a759bcf6ec9243d7d29c0245f9e5f479c14). Staging candidate `878b990af9e8d42111b74274868e59df39e07cd4`. Not deployed.
- staging_sha256.txt: dist/ + scripts/config. ../preview-verify/verify-preview.sh: updated (self-tested with fakehost.py).
- phase_a_rerun*: Phase A live suite on the final build (localhost pages, live staging backend, transitional rules): 92 pass, 0 fail, 4 manual.
- staging_tool.log 70/70, rules.log 50/50, phase6.log 42/42.
