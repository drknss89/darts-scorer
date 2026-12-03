# Issue #10, Security V1 branding final (SECURITY page titles, guarded deploy)
Staging candidate `3740b23b61111d0247ea5cf28811c95da500605e`. Verifier: commit c166caae6d7365a49620fa2281a9e22cffb28f4e, sha256 c2bbed90…04f5.
sec-prepare.sh / sec-deploy.sh: guarded Cloud Shell scripts for ~/darts-security (fast-forward only, clean tree, branch,
exact SHA, checksums). Simulated against a fresh clone: 9 guard cases stop as designed; prepare succeeds; deploy stops on any mismatch.
phase_a_rerun*: 92 pass / 0 fail / 4 manual. staging_tool.log: 70/70.
