# PR #40 acceptance — phase 1 official run evidence

These files are copied byte-for-byte from Claude's container. Nothing was edited afterwards.

## Run
- Owner authorization: issue #27 comment 7668621925. Owner's words: "Approve both will work on phase 2 later though...heading to bed" (2026-12-13 03:01 EST).
- Run time: 2026-12-13 08:02:10 → 08:02:32 UTC (`start.txt` holds the start time).
- Script: `acceptance/run_phase1_allowlisted.sh` at `238d7ed6462ca81efac7c8cd4130439888705bbf`, sha256 `68d54853021c0312e92dada27ced763ecd68974828440c02878905ae2c07f5e3`.
- Candidate: `b5f92918beab186b27648e1c48a59b220d9574f5`.
- Result: issue #27 comment 7668631430.

## Files
- `evidence/sanitized/*`: the evidence the script's EXIT trap wrote, after it checked each copy against the source. The work path is replaced by `<work>`.
- `evidence/console.txt`: the script's full stdout+stderr.
- `evidence/exit.txt`: the exit status the console run recorded (`exit=0`).
- `EVIDENCE.sha256`: the sha256 of every file above, as computed when the files were committed.

The single NOT RUN self-test is `test_real_logs_shape`. It needs a recorded rules log that the clean root doesn't contain, and it is not counted as a pass.
