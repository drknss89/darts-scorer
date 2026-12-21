# R31-D06-A Rev3.2 — contributor offline regression evidence (Claude)

Evidence-only branch. Not code, no workflow, nothing to run here.

- Candidate: `qa/acceptance/r31-probe-d06a-rev3.2` = `2c76ada0500760e81f4f2fcc7fca874169aad926` (parent `dcd6ecef2f632d1c6824946d29ef5fd88dc270e8`)
- Delivery report: #27 comment 7919202475 (copy in `delivery-report-27.md`)
- Approval for the work: #42 7918337973; owner confirmation ACK #27 7918467215
- Publication: owner standing instruction in chat 2026-12-21 11:36 EST, "Always publish any documentation to github"

## Layout
- `preflight.txt`: workspace state before the build
- `pinned-rev6i-r31_probe.py`, `pinned-rev31-r31_probe.py`: the exact baseline probes used by the controls
- Build and test logs: `pre-baseline-rev31-239.log`, `flake-characterisation.log`, `original190-on-rev32-probe.log`, `rev31-d06a-tests-on-rev32-probe.log`, `new57-run1..3.log`, `full247-run1.log`, `flake-recheck-rev32.log`, `full247-final.log` (final, 247 OK)
- `controls-run1/`: first control run, kept unchanged. It includes predeclaration v1 and the undetected-M5 result (disclosure D2).
- `predeclared-expectations-v2.json`, `controls-run2.json`, `control2-*.log`, `controls-run2.std*`: the control run that is reported as the result
- `controls-tool.py`: the script that produced both control runs. It runs on temp copies only.
- `SHA256SUMS`: every file on this branch

Note: strings such as `ghp_SECRETTOKEN…` and `bob@example.com` are fake fixture values from the public test file. They are not real data.
