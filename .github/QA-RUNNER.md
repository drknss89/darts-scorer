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
   - `qa-selftest/test_qa_tools.py`: 60 self-tests (stdlib, no network; revision 2 adds adversarial end-to-end runner tests). They cover the schema, git checks against a throwaway origin (fork-only SHA, other branch, wrong PR head, missing PR, unadopted or fork-only harness), judging, forbidden environment, re-judging, the report template and static workflow checks (permissions, pins, no inputs in shell text, gates).

## The flow

1. **ChatGPT** (reviewer):
   - pushes its tests to `qa-tests/<name>.py` and a request to `qa/requests/<id>.json` on a `qa/reviewer/<topic>` branch;
   - posts the **commit SHA** and the id on #27.
2. **Owner, on a phone:** github.com → Actions → *QA runner - independent tests* → *Run workflow* → paste the SHA and the id. While runs are wanted, the variable `DARTS_QA_RUNNER` must be `enabled`.
3. The workflow posts the report on #27 (PASS / FAIL / DIAGNOSTIC / INCOMPLETE) and keeps the evidence artifact for 14 days: `qa-summary.json`, `request.json`, `report.md`, `files.sha256`. ChatGPT can list artifacts and read job logs with its connector (verified 7662264849); the comment is the primary channel.

Example request (the `require` names are prefixes of PASS lines):
```json
{"schema": 1, "id": "pr35-q5", "candidate": {"sha": "<40-hex PR head>", "pr": 35},
 "harness": {"sha": "<40-hex commit whose tests/ the reviewer read>", "reviewed": true},
 "suites": ["rules", "forfeit", "phase2", "qa:spectator"],
 "manifest": {"rules": {"min_pass": 54, "require": []},
              "forfeit": {"min_pass": 186, "require": ["a seated guest marks itself online"]},
              "phase2": {"min_pass": 65, "require": []},
              "qa:spectator": {"min_pass": 3, "require": ["spectator sees the Play again result"]}},
 "note": "PR 35 acceptance"}
```
Reviewer suites run as `firebase emulators:exec … python3 -I qa-tests/<name>.py` from the assembled tree's `tests/` (the adopted harness), with `QA_ROOT` (the tree: candidate app files plus the adopted harness) and `QA_REVIEWER` set. They may import the adopted harness, and they must print one `TOTAL a/a PASS` line.

## R1: what runs, and who can influence the verdict (revision 2, after review 7662554450)

**Rule:** no candidate-authored script runs. ChatGPT's point was that a separate user plus a pipe can't authenticate output that candidate code produces. So candidate code no longer produces any output that's judged.
- **Candidate (PR head):** contributes **app files only**, plus its **committed rules JSON**:
  - the app files are served to the browser;
  - the rules JSON is loaded into the emulator as data. It's also exactly what gets published to Firebase.
- (Superseded by revision 3, finding 6: positive allowlist.) `emulator_runner.assemble` copied the candidate **without** `tests/`, `tools/`, `.github/`, `qa-tests/`, `qa/` or any file under `rules/` except `database.rules.*.json`. It refuses any symlink.
- **Harness:** `tests/` at `harness.sha`, a commit the reviewer **read and adopted** (`"harness": {"sha": …, "reviewed": true}`; it must be on a branch of this repository). Its dependencies come only from the reviewed lockfile; `npm ci` refuses a mismatch. The `rules` suite runs the adopted node tests directly, with no build script.
- **Reviewer suites:** `qa-tests/` at the request commit.
- **Verdict:** the runner judges output from the harness and reviewer code against the reviewer's manifest. `qa_report.py` then re-judges it outside the sandbox against the trusted request copy (harness, candidate, request SHAs and suite order must match), so the sandbox's verdict can only make a result worse.

**Residual, stated in every report:**
- A browser exploit by the app: the renderer runs as the sandbox user.
- An app written to deceive its tests. Behavioural tests can't rule that out; code review covers it.

**Evidence (this revision):**
- `qa-selftest/test_qa_tools.py`: **60/60**.
- `qa-selftest/integration_qa.sh` in the **real C1.1 sandbox** (root container, not hosted): **8/8**. A hostile candidate whose own tests, rules script and tools all try to forge a pass or plant a marker gets PASS only from the honest harness, and none of its scripts run. A forged TOTAL without the required names fails. A tampered summary (PASS below the trusted minimum) is DIAGNOSTIC. `FF_ONLY` gives NOT VERIFIED. A symlink is refused. Every step has a verified-cleanup marker.
- C1.1 `integration_ci_run.sh` with these tools installed: 28 PASS, plus 1 environment-only miss (L needs the merged C1 commit in the clone), the same as baseline. C1.1 `run_all.sh`: functional suites OK; three pinned-hash self-checks need new reference hashes.

## Revision 3 (after review 7664496832): six findings, all accepted

1. **Trusted observation boundary.**
   - Suite output reaches the runner through a pipe and is judged from the runner's **in-memory copy** (16 MB cap per suite; more is a FAIL), never re-read from a file.
   - The runner writes one `QAREC head|step|end` line per stage, carrying a random nonce, to **its own stdout**. `ci_run.sh` holds that as `/var/lib/darts-ci/qa.out` (root 0600, opened before the workload starts).
   - Suite processes only get the pipe. Re-opening the file through `/proc/<pid>/fd/1` is denied, which integration Q-H proves.
   - The trusted report step extracts those lines with `grep` as root, and `qa_report.py build --trusted` judges them.
   - The sandbox-written `qa-summary.json` must equal the record exactly; anything else is FAIL. A record without `end` can't pass. A malformed record (nonce change, order, extra lines) is DIAGNOSTIC.
   - **Scope, stated in every report:** the harness is trusted as reviewed. A malicious harness is out of scope, because it runs as the same user as the runner's children.
2. **PASS tied to a complete run.**
   - The report job posts a PASS only when `needs.tests.result == 'success'` (artifact upload included) and the artifact's sha256 digest is known. Otherwise the report becomes INCOMPLETE ("PASS withheld"); FAIL and DIAGNOSTIC reports are still posted.
   - Every report ends with the run id and attempt, `github.workflow_sha`, the tests job result and the artifact digest. Values that don't match their strict pattern show as `unknown`.
3. **Exact names.**
   - Names are compared after whitespace normalisation, and the k-th repeat of a name is `<name> #k`. Real suites repeat names such as "no JavaScript errors" up to 8×, so the rule is "every name unique and exact" rather than "no repeats".
   - Counts must reconcile:
     - PASS lines = the sum of TOTAL denominators;
     - node: `ok` lines = `# tests` + `# suites`, and `# pass` = `# tests`, with exactly one of each summary.
   - Any SKIP/TODO line or directive, or a non-zero `# skipped`/`# todo`, is a FAIL. Prefix matching is gone.
4. **Actor.**
   - Both jobs require `github.actor == 'drknss89'` **and** `github.triggering_actor == 'drknss89'`, so a re-run by anyone else is refused.
   - With the variable off, nothing runs and nothing is posted (the kill switch makes zero writes; both jobs show as skipped).
   - A cancelled or timed-out run posts INCOMPLETE.
5. **Approval.**
   - `reviewed: true` and reviewer-branch ancestry are labels, not approval.
   - Approval is the owner's own dispatch of an exact `request_sha`. Before each Q run, the owner confirms in chat the request, candidate and harness SHAs that the report echoes, and that is recorded in #27.
6. **Positive allowlist and no candidate git.**
   - The candidate contributes only:
     - top-level app files (`html js mjs css webmanifest png webp svg ico jpg jpeg gif woff2`);
     - `rules/database.rules.*.json`;
     - the served data directory `sec/` (`json` + images, any depth).
   - Nothing hidden (no `.git`, `.github`, `.gitattributes` or `.npmrc`), and no `package.json`, scripts, docs or Markdown.
   - A symlink among those files, or anywhere in the harness `tests/` (outside `node_modules`) or the reviewer `qa-tests/`/`qa/requests`, is refused.
   - The harness's own `git rev-parse` / `git show <old>:<path>` (compat, phase2, forfeit) read a **trusted mirror** (`git clone --mirror` of the trusted checkout, hooks removed) via `GIT_DIR`. Hooks go to `/dev/null`, no system or global config is read, and `safe.directory` names only that mirror.
   - The candidate's `.git` is never copied or read. Planted hooks, `core.fsmonitor` and `core.pager` never ran (self-test + integration Q-A).

**Evidence (revision 3):**
- `test_qa_tools.py`: **87/87**.
- `integration_qa.sh` in the real C1.1 sandbox: **9/9**. That includes Q-D (an internally consistent forged PASS summary against a FAIL record gives FAIL) and Q-H (a test process can't append to or truncate the runner record).
- C1.1 `integration_ci_run.sh`: 28 PASS plus the same environment-only L. C1.1 `run_all.sh`: functional suites OK, with the same three pinned-hash checks (blocker c).

## Revision 4 (after review 7664702483)

1. **Process and descriptor isolation, not just the file path.**
   - `no_dump()`: before any suite starts, the runner calls `prctl(PR_SET_DUMPABLE, 0)` and checks it took effect. Same-user processes then cannot `ptrace` it, use `process_vm_readv`/`writev` on it, or open `/proc/<pid>/mem`, `/environ` or `/fd/*`, whatever the kernel's Yama setting.
   - Suites inherit no descriptor of the record file: Popen closes other fds, and stdout is a pipe.
   - Integration Q-H runs a hostile Python test as the sandbox user. It finds the runner, then tries to append to and truncate the record via `/proc/<pid>/fd/1`, list its fds, open `mem` and `environ`, `PTRACE_ATTACH` and `process_vm_writev`, and looks for an inherited fd. All are refused, and the record has exactly head/step/end.
   - **Control run:** with `no_dump()` disabled, the same test listed the runner's fds and opened its memory, and `PTRACE_ATTACH` froze the run. So the protection is real, not vacuous.
   - **Trust scope, printed in every report:** the runner's record plus the harness and reviewer suites as reviewed. Hostile code *in* the harness is out of scope.
2. **Git mirror.**
   - Verified on a full clone: `git clone --mirror` keeps `refs/remotes/origin/*`. Both old commits the suites read (`0d1af8f` for compat/phase2 and `a4a47b2` for forfeit) resolve, and `git show <c>:index.html` works.
   - The mirror's `HEAD` is trusted `main`, not the candidate. No harness test reads `HEAD` (checked: only `rev-parse --show-toplevel`, which returns the QA tree, and `git show <fixed sha>:<path>`).
   - If either commit ever became unreachable (branch deleted), those suites fail loudly. They never fall back to the candidate.
3. **Node tests vs suite wrappers.**
   - Each TAP result is classified by its YAML `type: 'test'|'suite'`. Names, `min_pass` and required names come from **tests only**, so a suite wrapper can never satisfy a manifest name.
   - Results without exactly one type fail. Counts must equal `# tests` and `# suites`.
   - Checked on the recorded real run: 50 tests in 2 suites, no reasons. All 9 recorded PASS-line suites still judge clean.
4. **Repeat-suffix collision.** If a generated `<name> #k` collides with a test literally named that, the suite fails as "ambiguous test names".
5. **Per-suite limit enforced by the clock.**
   - `stream()` now reads with `select` against a monotonic deadline, so a silent or hung command (including one stuck mid-line) is stopped at the limit.
   - Once the command itself has exited, output is drained for at most 10 s. A process that escaped the group and still holds the pipe cannot keep the step open.
   - Tests cover a silent child, a partial line then a hang, an escaped `setsid` holder, a fail-line stop and full output retention.
6. **Accepted:** the kill switch's zero writes is an explicit deviation. Cancelled-run reports are best effort.

**Evidence (revision 4):**
- `test_qa_tools.py`: 97 run, **96 passed and 1 skipped**. The skipped one is root-bypassable, so Q-H covers it as the sandbox user. (The count was first posted as "97/97"; corrected in revision 5.)
- `integration_qa.sh`: **9/9**, with Q-H extended.
- C1.1: `integration_ci_run.sh` 28 PASS plus the environment-only L; `run_all.sh` functional OK, with the same three pinned-hash checks.

## Revision 5 (after review 7664891182): bounded `stream()` corrections

- **One deadline for reading and waiting.** A command that closed its output and kept running is waited on only until the original deadline. It is never killed early; past the deadline it gets TIMEOUT.
- **Every wait is bounded,** including after SIGKILL. A survivor is reported as "did not exit after SIGKILL", never waited on forever.
- **End of output not seen** 10 s after the command exited (an escaped process still holds the pipe) gives `OUTPUT INCOMPLETE`. That is fail-closed in every caller, even with exit code 0.
- **Caps:**
  - a partial line over 1 MB is written out rather than buffered;
  - over 64 MB of output per command stops it with `OUTPUT over …`, which also fails.
- **Tests:**
  - closed stdout + quiet child (not killed early);
  - closed stdout + hung child (TIMEOUT at the deadline);
  - escaped holder (fail-closed, judged FAIL);
  - a 3 MB line without a newline;
  - the output cap.

**Evidence (revision 5):**
- `test_qa_tools.py`: 101 run, **100 passed and 1 skipped** (as root).
- `integration_qa.sh`: **9/9**.
- C1.1 `integration_ci_run.sh`: 28 PASS plus the environment-only L.
- C1.1 `run_all.sh`: functional OK, with the same three pinned-hash checks.

**Remaining blockers before activation:**
- **(a) `i4_test_sha`: proposed.** It's `d47f54f` on `infra/i4-rules-lock` (rules-tests lockfile, 0 review problems) and is written into `targets.json`. It needs reviewer confirmation.
- **(b) Chromium provenance: resolved.** The owner accepted the risk at 22:24 ET (issue #10 comment 7665117502), and all three binaries are now pinned in `targets.json` (see `BINARIES-PROPOSED.md`).
- **(c) Reference: done.** `.github/QA-REFERENCE.md` lists the sha256 of every workflow, tool and dependency file and ties each one to C1.1 R3 (unchanged, changed or new), with the delta as `.github/qa-selftest/C1.1-R3-to-QA.diff`. A self-test keeps it current.
- The owner checks (`QA-OWNER-CHECKS.md`).
- Owner activation approval for an exact SHA.

## Follow-up after qualification runs Q1–Q4 (2026-12-13)

1. **Phase 5 helper from the harness.**
   - `tests/phase5/cleanup_test.py` imports `tools/cleanup_dryrun.py`. That file now comes from the **adopted harness commit**: the `hx` checkout is non-cone sparse `/tests/` + `/tools/cleanup_dryrun.py`, listed in `QA_HARNESS_TOOLS`. It is never taken from the candidate, whose `tools/` stays excluded.
   - It is a regular file only, part of the harness digest, and symlink-checked on every path component, so a symlinked `tools/` is refused too. If the harness lacks it, it simply isn't provided.
2. **INCOMPLETE reports name the refusal.**
   - `qa_request.py` writes the reason to the step output `refused` (allowlisted characters, one line, ≤120). The tests job exports it; the report job passes `--refused`; `qa_report.py status` re-validates it and prints `Reason: request refused: …`, or omits it if it's invalid.
3. **Scope wording.**
   - INCOMPLETE reports now say that no evidence was produced and that the report makes no claim about the candidate, harness or reviewer suites.
   - PASS, FAIL and DIAGNOSTIC reports (review 7666788291) now say the candidate's app files were available only for browser execution, and that the report doesn't show the app ran in a browser unless a requested suite demonstrates it. This replaces the earlier unqualified "ran only inside the browser".
4. **Baseline runs** (owner decision 2026-12-13, option B):
   - Instead of `"pr"`, a request may set `"candidate": {"sha": …, "baseline": "security-hardening-v1"}` (the only allowed branch, `BASELINE_BRANCHES`). The candidate must be that branch's **current** head (`git ls-remote` at run time), the same rule as for a PR head. If the branch has moved on, the run is refused.
   - Normalised internally as `pr: 0`. A PR summary can't pass as a baseline, or the reverse.
   - Reports say `RE: QA request <id> (BASELINE)` and `Candidate: … (BASELINE: current head of security-hardening-v1, not a pull request)`. They are never a result for any PR.
   - Dry run against the real branch: `204f2f2` resolves as baseline.
5. **Acceptance F-1** (review 7667333572): the harness `tests/package.json` check now uses `git ls-tree`. A missing file gives the specific refusal "harness commit has no tests/package.json" rather than a generic git error, and the entry must still be a regular-file blob (mode 100644/100755). A symlink, directory or submodule is refused. It still fails closed.
6. **Deferred:** per-suite raw logs in the evidence (to recompute `text_sha256`). That needs evidence-bundle size limits and an `evidence_collect.py` (C1.1) change, so it is a separate decision.

**Evidence:**
- `test_qa_tools.py`: 123 run, 122 passed, 1 skipped (root).
- `integration_qa.sh`: 9/9. Q-A now also checks that `tools/` in the QA tree holds only the harness helper and that the candidate's helper never ran.

## Runner r3: browser suites offline (after Q5a run 49172837148)
Design: `.github/QA-SDK-DESIGN.md` (rev 3, cleared in review 7683522384; implementation approved by the owner in issue 27
comment 7683614564). The app loads the Firebase JS SDK from `www.gstatic.com` at runtime, so in the offline QA step every
browser suite stalled on "Loading". r3 lets the unchanged suites run offline:
- `targets.json` pins `firebase@10.12.2` from the npm registry (sha512 integrity + sha256 + size; three members with
  sha256 + size), verified in the owner's own Cloud Shell (issue 27 comment 7683443218). `fetch_binaries.py` (kind
  `npm-members`) fetches it in the online `binaries` step: one request, redirects refused, streamed with a 64 MiB
  decompression cap, only the three named members read (each exactly once, regular, pinned), others skipped.
- `qa_sdk.py` (inside the non-dumpable runner, as the sandbox user): re-hashes the files into an in-memory snapshot,
  makes a per-run P-256 key and certificate with `/usr/bin/openssl` and deletes the key files before any harness
  process starts, and serves exactly the three paths for `Host: www.gstatic.com` on 127.0.0.1 with raw-byte checks,
  one total deadline per connection (handshake, head and response write), a capacity limit taken before the handshake,
  and counters by refusal reason (diagnostic only).
- `chrome-offline` / `chrome_offline.py` (CHROME): execs the pinned Chromium with `--no-proxy-server`, host-resolver
  rules mapping only `www.gstatic.com` to the server, and the one-key SPKI exception; refuses conflicting switches in any
  form, a bare `--`, control characters, a bad port (canonical, 1024-65535) or SPKI (canonical base64, 32 bytes); strips
  proxy, keylog and CHROME_*/GOOGLE_* variables; logs switch NAMES only. The denylist is defence in depth: containment
  rests on the per-run key's secrecy and the offline namespace.
- `AXE_JS` = the harness's own `node_modules/axe-core/axe.min.js` (version 4.11.0 checked, no symlinks, sha256 recorded).
- The candidate data allowlist gains exactly `rules/previous/{production,staging}.observed.json` (real directories and
  regular files only, at most 256 KiB, a JSON object).
- The runner record's head carries `sdk` (pins, axe sha256, Python versions, key files removed); its end carries the
  server counters and the launcher's switch names. `qa_report.py` validates both; neither affects a verdict, and a
  run without an end line (stopped or cancelled, cleanup unverified) is never a PASS.
- `qa_request.py` refuses a reviewer tree with anything under `qa-tests/` other than regular `*.py` / `*.json` files.
- Tests: `.github/qa-selftest/test_qa_r3.py` (server, launcher, fetch, inputs, hygiene, record schema) and the r3
  additions to `integration_qa.sh` (SDK server probe inside the real offline sandbox).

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
