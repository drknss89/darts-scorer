# QA runner (Option B): C1 generalised. Design patch, NOT ACTIVE

**Owner approvals:** 2026-12-12 18:42 (investigate and design) and 18:52 (write this as a PR to `main`, not merged, not switched on).
**Background:** assessment in `QA-RUNNER-ASSESSMENT-CLAUDE.md` (docs/project-management @ `2b6222d`); ChatGPT review in #27 7662264849.
**Status:** nothing here runs. `qa-tests.yml` refuses unless all of these hold:
- the file is on `main`;
- `drknss89` dispatches it;
- the repository variable `DARTS_QA_RUNNER` is exactly `enabled`;
- reviewed lockfiles and binary hashes exist (`ci_targets.py tests` stops while `targets.json` `binaries` is `null`).

## What this PR contains

1. **C1.1 R3, promoted unchanged** from `proposal/infra-automation` @ `58ab209`. It fixes the C1 sandbox failure on hosted runners (A1 incident 1: `/opt` is 0777 there) by installing the tools to `/usr/lib/darts-ci` and adding the execution-closure, read-only-mount and preflight hardening. Byte-identical to `proposals/infra/c1/C1.1-review.diff`; the diff reverse-applies cleanly.
2. **QA generalisation (new):**
   - `workflows/qa-tests.yml`: owner dispatch with two inputs, the request commit SHA and the request id. It has two jobs:
     - `tests`: `contents: read` only, everything third-party in the C1.1 sandbox;
     - `report`: `issues: write` only, trusted code only.
   - `ci/qa_request.py` (trusted, before any third-party code) resolves and validates the request:
     - the request commit must be on `qa/reviewer/**` of this repository;
     - the file is `qa/requests/<id>.json` **at that commit**, strict schema;
     - the candidate must be on a branch of this repository **and** be the current head of the named PR (`git ls-remote refs/pull/N/head`, no token);
     - suites come from an allowlist;
     - every suite needs a manifest entry: minimum passing count plus required test names.
   - `ci/emulator_runner.py qa` (in the sandbox, offline):
     - refuses if any test-shortening switch is set (`FF_ONLY`, `P4_ONLY`, …);
     - uses only the **pinned** Chromium (never the image's own browser; plain C1 never set `CHROME`);
     - runs every requested suite to completion (each with a timeout) so all failing names are reported;
     - judges each suite against the manifest; for node suites, a skip or a missing `# skipped` summary is a failure;
     - hashes the candidate and reviewer files.
   - `ci/evidence_collect.py`: allows `logs/qa-summary.json`.
   - `ci/qa_report.py`:
     - `build` (runner user, after cleanup) **re-judges every suite against the trusted request copy made outside the sandbox**. The sandbox's own verdict can only make a result worse. Anything malformed becomes DIAGNOSTIC.
     - `status` produces INCOMPLETE for cancelled, timed-out or refused runs.
     - `post` validates the fixed template (printable ASCII, no mentions or links built from test output) and posts one comment on #27.
   - `qa-selftest/test_qa_tools.py`: 51 self-tests (stdlib, no network). They cover the schema, git checks against a throwaway origin (fork-only SHA, other branch, wrong PR head, missing PR), judging, forbidden environment, re-judging, the report template and static workflow checks (permissions, pins, no inputs in shell text, gates).

## The flow

1. **ChatGPT** (reviewer):
   - pushes its tests to `qa-tests/<name>.py` and a request to `qa/requests/<id>.json` on a `qa/reviewer/<topic>` branch;
   - posts the **commit SHA** and the id on #27.
2. **Owner, on a phone:** github.com → Actions → *QA runner - independent tests* → *Run workflow* → paste the SHA and the id. While runs are wanted, the variable `DARTS_QA_RUNNER` must be `enabled`.
3. The workflow posts the report on #27 (PASS / FAIL / DIAGNOSTIC / INCOMPLETE) and keeps the evidence artifact for 14 days: `qa-summary.json`, `request.json`, `report.md`, `files.sha256`. ChatGPT can list artifacts and read job logs with its connector (verified 7662264849); the comment is the primary channel.

Example request (the `require` names are prefixes of PASS lines):
```json
{"schema": 1, "id": "pr35-q5", "candidate": {"sha": "<40-hex PR head>", "pr": 35},
 "suites": ["rules", "forfeit", "phase2", "qa:spectator"],
 "manifest": {"rules": {"min_pass": 54, "require": []},
              "forfeit": {"min_pass": 186, "require": ["a seated guest marks itself online"]},
              "phase2": {"min_pass": 65, "require": []},
              "qa:spectator": {"min_pass": 3, "require": ["spectator sees the Play again result"]}},
 "note": "PR 35 acceptance"}
```
Reviewer suites run as `firebase emulators:exec … python3 -I qa-tests/<name>.py` from the candidate's `tests/` directory, with `QA_CANDIDATE` and `QA_REVIEWER` set. They can import the candidate's harness read-only, and they must print one `TOTAL a/a PASS` line.

## Must be done before any result can clear a merge (blocking)

- **R1, separate identity for candidate code.**
  - The verdict file is written inside the sandbox, by the same user that runs the candidate's code. Hostile candidate code could overwrite it or write into the runner's output.
  - `qa_report.py` re-judges against the trusted request, so a forged summary must still be **consistent** with the manifest. It can't skip a required name or report fewer tests than the minimum, but a deliberately malicious candidate could fake the whole thing.
  - **Fix (next revision):** run the candidate and reviewer suites as a second unprivileged user (`darts-cand`) from a root-launched wrapper. The runner (`darts-test`) only reads their output through a pipe, and the summary directory is not writable by `darts-cand`.
  - Until then, results are only valid for non-adversarial candidates, and every report carries that trust note (`qa_report.py` `R1_OPEN`).
- **Prerequisites C1 already requires** (the run refuses without them):
  - reviewed `tests/` lockfile (`.github/ci-tests/r0/package-lock.json`; there is no lockfile in `tests/` today) and hashed `requirements.txt`;
  - `targets.json` `i4_test_sha` and `binaries` (sha256 plus provenance), from a prepare run;
  - the Playwright version agreed: `targets.json` says 1.59.0, Claude's local runs use 1.63.0.
- **C1.1's pinned-hash self-tests** (`C1Diff`, `C1Review`, `Manifest`) fail on the two modified C1 files, as expected; they need their reference hashes updated after review. Every functional C1.1 test still passes (run_all.sh: all suites OK except those three pin checks).

## Not covered here (later revisions or physical tests)

- A viewport matrix (360×780, 412×915, 800×1280, 1280×800, 1920×1080), via a reviewer harness option or a config file (the sandbox environment is emptied).
- Network-level fault injection inside the offline namespace (optional).
- Android / TWA, real background and lock-screen suspension: the owner's physical tests.

## Owner checks that are not part of this PR (assessment F1, F2, F4)

- **F1:** bind the SEC Workload Identity provider to `job_workflow_ref` of `sec-hosting-deploy.yml`.
- **F2:** a ruleset blocking direct pushes to `main`, `security-hardening-v1` and `staging/*`, with no bot bypass.
- **F4:** Actions settings: read-only default token, no PR creation, fork-PR approval.

## Kill switch, rollback, cleanup

- **Stop new runs:** unset `DARTS_QA_RUNNER` (Settings → Secrets and variables → Actions → Variables).
- **Stop a running run:** Actions → the run → *Cancel workflow*.
- **Disable:** Actions → *QA runner* → ⋯ → *Disable workflow*.
- **Rollback:** revert this PR's merge commit (C1 stays disabled by its own variable).
- **Cleanup:** artifacts expire after 14 days; reviewer branches are deleted when the exercise closes. The VM is discarded after every job.

## Qualification after activation approval (Q0–Q6, assessment section 11)

| Stage | What |
|---|---|
| Q0 | static review |
| Q1 | refusal cases |
| Q2 | isolation proofs |
| Q3 | synthetic pass and fail, plus browser smoke |
| Q4 | evidence round-trip read by ChatGPT |
| Q5 | baseline `204f2f2`, then **PR #35** at its head |
| Q6 | repeat for stability |
