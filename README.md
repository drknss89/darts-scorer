# R31-D06-A Rev3.3 — single-use hosted-A run record (Claude)

Evidence-only branch. No workflow, nothing runs here. Published with the owner's explicit approval in chat (2026-12-21 17:02 EST).

- Approval: #42 7926866507; relay #27 7927094727; owner confirmed directly in chat 2026-12-21 ~16:27 EST.
- `preflight-1.txt`: HD-P01–12, before the target was created.
- `target-setup.txt`: target created at `0d0cb4b…` by drknss89-claude. Creation run 50903153908 was SKIPPED, with 0 steps.
- `preflight-2.txt`: owner-bound preflight before the trigger.
- Owner trigger: commit `990481ea81bb2fb54cdc298680153dd6bb74b81d` by drknss89 (16:58:02 EST), sole parent `0d0cb4b…`. It adds only `acceptance/RUN.txt`; the message is exactly "RUN R31 PROBE ddf4f8f".
- `run-50908943965.json`, `run-50908943965-jobs.json`: the authorized run, attempt 1, conclusion FAILURE (exit 1, probe FAIL). The single-use approval is consumed.
- `run-50903153908-creation.json`: the skipped creation run.
- `job-157148340100.log`: the complete job log as downloaded from the GitHub API. The workflow has `permissions: {}`, no secrets and no credentials.
- `r31-record.json`: the emitted R31 record. Its sha256 `ffa41bd2…` equals both R31-RECORD-SHA256 and R31-EMITTED-RECORD-SHA256.
- `postflight.txt`: references and runs after the run.
- Report: #27 7928052563.
