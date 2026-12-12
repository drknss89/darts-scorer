# Independent QA runner — Claude technical and security assessment

Scope: the owner's request of 2026-12-12 18:42 (12 points). It reviews `INDEPENDENT-QA-RUNNER-PROPOSAL.md` (docs/project-management) and the repository as it is. This is investigation and design only: nothing was activated, dispatched, deployed or published, and no permission or setting was changed. PR #35 (head `80e2741`) and its evidence are untouched; it is reserved as the first acceptance exercise (section 11, stage Q5).

**Bottom line**
- The proposal's principles are right.
- Its biggest gap is that it designs a new runner from scratch, when this repository **already contains one**: C1, the credential-free emulator CI merged to `main` in PR #17 (`e83fc9b`, reviewed over 30 revisions). C1 already implements most of what the proposal asks for. It has never completed a run.
- **Recommendation:** build Option B as a generalisation of C1, not a second system. Two pieces are missing for ChatGPT, and the proposal doesn't specify either: a way to select the code and tests to run, and a results channel ChatGPT can actually read.
- Two security findings need owner action whichever design is chosen:
  - **F1:** the deploy identity is not bound to the deploy workflow (section 4);
  - **F2:** the ChatGPT account can push to the branch that auto-deploys (section 4).

---

## 1. Existing test environment (Claude) — inventory

Claude's workspace (cloud Linux container, 2 vCPU, 7 GB RAM, Linux 6.18):

| Component | Version | Notes |
|---|---|---|
| Node.js / npm | 22.23.5 / 10.9.9 | |
| Python | 3.13.18 | Playwright for Python **1.63.0** (C1 `targets.json` pins **1.59.0**: mismatch to settle) |
| Java | 21 | needed by the Database emulator |
| Browser | Chrome for Testing 158.0.8127.88 at `/usr/bin/google-chrome` | tests read `CHROME` |
| firebase-tools | 15.37.0 | Database emulator jar `firebase-database-emulator-v4.11.2.jar`; Auth emulator built in |
| npm devDependencies (`tests/package.json`) | `@firebase/rules-unit-testing` 5.0.2, `firebase` 12.19.0, `firebase-tools` 15.37.0, `axe-core` 4.11.0 | exact versions, but **no `package-lock.json` in `tests/`**: transitive versions aren't locked (C1 generates its own lockfiles; ours must be adopted) |
| Python test deps | `playwright` only | no `requirements.txt` with hashes yet |

**Emulators:** `tests/firebase.json`, Database 127.0.0.1:9000, Auth 127.0.0.1:9099, UI off. Project ids are all `demo-*` (`demo-darts`, `demo-darts-ff`, …). The harness rewrites the app's Firebase config to the emulators (`phase2_client.build_site`) and serves the site from 127.0.0.1:8767.

**Suites** (run from `tests/`). Results at PR #35 head `80e2741`:

| Script | What it runs | Approx. time (2 vCPU) | Result |
|---|---|---|---|
| `npm run rules` | rebuilds rules, `node --test` final + transitional | 1 min | 54/54 |
| `npm run compat` | legacy client vs v2 | 4 min | 15/15 |
| `npm run phase2` | online protocol, 2 devices | 6 min | 65/65 |
| `npm run phase3` | intents / guest scoring | 7 min | 56/56 |
| `npm run phase4` | client + equivalence + measure | 12 min | 27 + 44 + 1 |
| `npm run phase4b` | undo diffs + measure | 8 min | 44 + 1 |
| `npm run phase5` | long matches + cleanup | 15 min | 37 + 20 |
| `npm run phase6` | local save formats | 10 min | 42/42 |
| `npm run sec04` | error handling | 4 min | 26/26 |
| `npm run forfeit` | presence, forfeits, Play again, rejoin lifecycle, mixed versions (includes a real 130 s mixed-play test) | 30 min | 186/186 |
| `npm run audits` / `staging-tool` | local audits / staging helper (CLI) | — | not part of PR gates; **never against live projects** |

Total is about 100 minutes of sequential runs.

**Hidden dependencies a runner must provide:**
- full git history: `forfeit` and `compat` build older app versions with `git show 204f2f2:`, `a4a47b2:` and `0d1af8f…`;
- free loopback ports 9000, 9099 and 8767;
- the `CHROME` path;
- a writable `/tmp` (sites are built under `/tmp/ff-site` etc.).

Input hashes at `80e2741` (sha256, first 16 hex characters):

| File | Hash |
|---|---|
| index.html | `7e0810d379cc81c6` |
| rules final | `5b4425fb7cdde8d6` |
| tests/package.json | `da33e94c672b7627` |
| tests/firebase.json | `31ebe8a2a0846cfe` |
| phase2_client.py | `0f2d5790e946ba19` |
| forfeit_client.py | `aaf6701728977e7b` |
| rules/suite.mjs | `b8fa261dbbe35ecb` |

**Environment switches that shorten or skip tests:** `FF_ONLY`, `FF_MIX_S`, `P3_STEPS`, `P4_ONLY`, `P4E_ONLY`, `P4E_GAMES`, `P4M_ONLY`, `P4B_ONLY`, `P5_EXTREME_LEGS`, `COMPAT_BASE`. A qualifying run **must** have none of these set; C1's `ci_run.sh` already runs with an empty environment. The evidence must record that. Section 7 also requires expected-count manifests so a shortened run can't pass.

## 2. How ChatGPT can execute existing tests and its own

What ChatGPT has, from TESTING-REGISTER (2026-12-12, capability preparation) and the log:
- GitHub connector read and write. Branch write was verified on `test/chatgpt-capability-verification` (`9782c48`).
- Comments on #27.
- A local terminal **without** DNS to github.com or npm, and no Firebase CLI. So it cannot run the suites itself.
- **Workflow dispatch is unverified.**

Proposed flow:
1. **Reviewer tests live in the repository**, on ChatGPT-owned branches `qa/reviewer/<topic>`, under a separate directory `qa-tests/` with its own small harness. It reuses `tests/phase2/phase2_client.py` read-only from the candidate checkout.
   - They run in the same sandbox as the candidate but from a **separate checkout at a separate SHA**, so ChatGPT controls its assertions.
   - Reviewer tests are untrusted code too (sandboxed, offline); they get no extra privilege.
2. **A run request** names three full SHAs and the suites:
   - the candidate SHA;
   - the reviewer-suite SHA (optional);
   - the trusted-tools SHA, which is always the workflow's own `main` commit.
3. **Triggering, in phases:**
   - **Q-phase (now):** the owner dispatches from github.com on the phone (Actions → workflow → *Run workflow*) and pastes one value: a **request id**. ChatGPT commits the request file `qa/requests/<id>.json` (candidate SHA, reviewer SHA, suites, expected counts) to its branch and posts the id on #27. The trusted workflow reads the file from the **reviewer branch at a SHA the owner also confirms**, validates it, and echoes it into the evidence. Typing one id is phone-friendly; pasting 40-character SHAs is error-prone.
   - **Later, optional, only after qualification:** a `/qa run <id>` comment by `drknss89-chatgpt` on #27 triggers the run (`issue_comment`, gated on the commenter's login). This removes the owner from the loop. It is acceptable only because the job has no token and no secrets; the cost is denial-of-service-style misuse if the ChatGPT account is compromised, bounded by concurrency 1 and the kill switch. Separate owner decision.
   - If acceptance shows ChatGPT's connector **can** call `workflow_dispatch` (this needs `actions: write` on its token), that replaces the comment trigger. It is still gated on `triggering_actor in {drknss89, drknss89-chatgpt}`.
4. **Results:** see section 6. ChatGPT must be able to read them through the connector without downloading zip artifacts.

## 3. Runner options

| Option | Isolation | Cost | Fit |
|---|---|---|---|
| **GitHub-hosted `ubuntu-24.04`, standard (recommended)** | fresh VM per job, discarded after | free in a public repo (standard runners); artifacts use the owner's storage allowance; logs and job summaries don't | runs everything we need; 4 vCPU for public repos |
| GitHub-hosted larger runner | same | **paid even in public repos** | not needed |
| Self-hosted runner | persistent, shares host | free | **reject**: a public repo with self-hosted runners lets workflow code persist on the machine |
| Codespaces / Gitpod / cloud VM | varies | paid / setup | no advantage; adds credentials |
| Containers in Claude's workspace | not independent of Claude | — | not independent: rejected by the owner's rule |

The proposal's choice is right. The C1 job already uses it, with:
- an unprivileged `darts-test` user;
- an empty environment;
- an **offline network and mount namespace** whenever package code runs, with isolation proven inside that namespace immediately before;
- production hosts sinkholed in `/etc/hosts`;
- cloud metadata rejected;
- trusted tools root-owned;
- a hard time limit and fail-closed cleanup.

## 4. Credentials, data and deploy permissions

The job keeps C1's posture:
- `permissions: {}` at the top and `contents: read` for the test job;
- no `id-token`, secrets, environment or cloud auth;
- `persist-credentials: false`;
- actions pinned by full SHA;
- **no** `pull_request_target`, `workflow_run` or self-hosted runner.

There is no real player data anywhere in it: emulators only, `demo-*` ids. The app's real Firebase config (public client config) is rewritten by the harness and its hosts are sinkholed. The `MAILER` and EmailJS endpoints are sinkholed too, so a test bug can't send a real email. On top of that, the offline namespace blocks everything except loopback.

**Findings that need the owner (they apply whether or not the runner exists):**
- **F1 (high): the SEC deploy identity is not bound to the deploy workflow.**
  - `sec-hosting-deploy.yml` says the Workload Identity provider enforces repository id, ref and event (push to `security-hardening-v1`). It does not mention the workflow file.
  - Any workflow file that runs on a push to `security-hardening-v1` and asks for `id-token: write` (for example, one added to that branch by a merged PR) could mint the SEC deploy credentials.
  - **Fix:** add `assertion.job_workflow_ref == "drknss89/darts-scorer/.github/workflows/sec-hosting-deploy.yml@refs/heads/security-hardening-v1"` to the provider's attribute condition (a GCP console change), then re-run the WIF negative test.
  - The QA runner never requests `id-token`, but this is the control that makes that irrelevant.
- **F2 (high): ChatGPT's account has branch write access, and pushes to `security-hardening-v1` deploy automatically.**
  - Branch protection can't be read with our tokens, so whether a ruleset blocks direct pushes is unknown.
  - **Fix:** a repository ruleset on `main`, `security-hardening-v1` and `staging/*`: no direct pushes, PR required, code-owner review (CODEOWNERS is already `* @drknss89`), no force pushes or deletion, and **bot accounts not on the bypass list**.
  - ChatGPT's QA branches (`qa/**`) stay writable.
- **F3 (medium): public repository.** Workflow logs and artifacts are public. Evidence must contain no secrets, tokens or personal data. C1 already keeps command output root-only and publishes an allowlisted, validated bundle; screenshots show only emulator test accounts (`@example.com`).
- **F4: Actions settings to confirm** (Settings → Actions → General):
  - default `GITHUB_TOKEN` read-only;
  - "Allow GitHub Actions to create and approve pull requests" off;
  - fork PR workflows require approval for all outside contributors;
  - allowed actions limited to GitHub-owned, pinned.
  - These can't be read via our API access.

## 5. Coverage the runner must support

| Need | Today | Gap / proposal |
|---|---|---|
| Firebase emulators (DB + Auth) | yes | pin jar by sha256 (C1 `targets.json` `binaries` is still `null`, so C1 currently refuses to run) |
| Playwright + Chromium | yes | settle Playwright version (1.59 vs 1.63) and Chromium build; verify download hash or provenance (C1 does this) |
| Multiple accounts | yes (one browser context per device, separate sign-ups) | — |
| Multiplayer, host and guests | yes (phase2/3/5, forfeit) | — |
| Spectators | partial (phase2/sec04 roles) | reviewer tests should add spectator joins in Play-again and forfeit paths |
| Connection interruptions | client-level (`goOffline`/`goOnline`, stalled or failed writes, presence stubs) | network-level drops aren't simulated; optional loopback fault proxy (e.g. Toxiproxy) **inside** the offline namespace, pinned by hash |
| Screen sizes | one viewport (412×915) | add a viewport matrix via a config file (env is emptied): 360×780 (Fold cover-ish), 412×915, 800×1280 (Tab S4 portrait), 1280×800, 1920×1080; screenshots per size |
| Older app versions / mixed clients | yes (git history) | needs `fetch-depth: 0` (C1 already does for the candidate) |
| Android / TWA / real sleep and lock screen | **no** | stays physical acceptance (owner) |

## 6. Evidence

Each run publishes:
- `run.json`:
  - repo id, workflow path and blob SHA, `main` SHA (trusted tools);
  - candidate SHA plus its PR number and base SHA (verified by the workflow from the API, not taken from the request);
  - reviewer-suite SHA and request id;
  - runner image version;
  - tool versions (Node, Python, Java, Chromium, Playwright, firebase-tools, emulator jar) and the sha256 of every dependency file and binary;
  - exact commands, start and end times;
  - per-suite exit code, parsed pass/fail/skip counts and the **list of test names**.
- `files.sha256`: hashes of every file under `index.html`, `rules/`, `tests/` and `qa-tests/` as tested.
- Logs (sanitised) and screenshots, plus a `failures/` folder with the failing test, assertion text and screenshot.

**Where ChatGPT can read it (the proposal leaves this open):**
- Artifacts are zip downloads that need authentication, and connectors usually can't open them.
- **Recommended:** a second job, `publish`, after the sandbox job. It has `issues: write` **only**, runs only trusted `main` code and never touches candidate code. It posts one #27 comment from a fixed template: verdict, counts, failing test names, SHAs and hashes, the artifact name and digest. All text is escaped (no `@` mentions, no links built from test output).
- Also write the same to the job summary (free, public, readable via the check-run API).
- **Reject** writing evidence to a branch: that needs `contents: write`, and with F2 unresolved that token could push to a deploying branch.

## 7. Failed, skipped or incomplete never reported as passing

C1 already classifies a run as **PASS** only if:
- every workload step exited 0;
- cleanup was verified;
- the summary is complete.

Anything else is **DIAGNOSTIC** or not published. Additions for our suites:
1. **Expected-count manifest** per suite, owned by the reviewer: minimum test count plus required test names, e.g. `forfeit ≥ 186` including named checks. Fewer tests, or a missing name, means FAIL. This catches `FF_ONLY`-style skipping and deleted tests.
2. **Skips are failures** for required suites. Parse `node --test` output (`# skipped 0`, `# todo 0`) and the Python harness `TOTAL n/n PASS` line. A missing `TOTAL` line (crash) means FAIL.
3. **Forbidden-environment check:** the workflow asserts none of the switches in section 1 is set in the sandbox environment.
4. **No automatic retry to green.** A flaky failure stays DIAGNOSTIC. A rerun is a separate run, and both results are reported.
5. Timeout, cancellation or a missing artifact gives no PASS (C1 publishes nothing for these).
6. The workflow verifies each SHA exists **in this repository's branches** (`git branch -r --contains`), so commits from forks aren't accepted. It also verifies the candidate SHA equals the PR head the request names.

## 8. Compatibility with C1 and I4

- **C1 (emulator CI on `main`, PR #17):**
  - **Status:** `emulator-tests.yml` and `emulator-deps-prepare.yml` are on `main`, gated by owner dispatch, `triggering_actor == drknss89` and the repo variable `DARTS_EMULATOR_CI == enabled`.
  - The only run, prepare #48165005558 on 2026-12-08, **failed at the Sandbox step**: `TRUSTED-PATH FAIL ancestor /opt writable by group/others`. On the hosted ubuntu-24.04 image `/opt` is group- or world-writable, so the trusted-path rule correctly refused. That is a real, small fix: install the tools under a fresh root-owned directory with root-owned, non-writable ancestors, or tighten `/opt` first in the root step.
  - **Recommendation:** Option B = C1 generalised.
    - `r0` (fixed `security-hardening-v1` commit) becomes *candidate SHA*. `i4` becomes *trusted rules-test suite* (unchanged). Add *reviewer suite SHA*, *request validation*, *count manifests*, the *publish job* and the *viewport matrix*.
    - Keep everything else, including the two keys (reviewed file on `main` plus the owner variable), sandbox, offline namespace, PASS/DIAGNOSTIC rules and pinned actions.
  - **Challenge to the proposal:** a parallel workflow would duplicate about 1,500 lines of reviewed isolation code and split the review effort.
- **I4 (`infra/i4-review`, rules-test suite and `accept_live`):** C1 already checks out `infra/i4-review/.github/rules-tests` at a reviewed SHA as a trusted suite. The runner keeps that. **I4's own deploy tooling (`rules_deploy`, `accept_live`) must never run in the runner.** It talks to live projects, the offline namespace would block it anyway, and the workflow excludes it by path.
- **SEC deploy workflow:** separate concurrency group, never triggered by the runner (the runner pushes nothing). F1 closes the theoretical gap.
- **Production gates P1–P6 and the 48-hour adoption window** are unaffected. A green QA run is evidence, never approval.

## 9. Costs, limits, permissions and owner actions

- **Cost:** standard hosted runners are free for public repositories. Artifacts count against the owner's storage allowance (free personal plan: 500 MB); keep retention at 14 days and screenshots small. Logs and job summaries don't count. Keep the default $0 Actions spending limit so nothing can be billed.
- **Limits:** 6 h per job (we need about 2 h); 20 concurrent jobs on Free (we use 1, concurrency group). Hosted runners are shared and timing varies; our tests include real-time waits (the 130 s mixed test, presence beats), so the timeouts must have margin.
- **Permissions:** no new tokens or secrets. Test job `contents: read`; publish job `issues: write`; optional `pull-requests: read` to verify PR head and base.
- **Owner actions, when separately approved:**
  1. F1 attribute condition (GCP console).
  2. F2 ruleset (GitHub settings).
  3. Confirm the F4 Actions settings.
  4. Review and merge the runner PR to `main` (CODEOWNERS).
  5. Set `DARTS_EMULATOR_CI=enabled` only for qualification runs and unset it after. Its current value is unknown to me; the variables API is blocked for my token.
  6. Dispatch runs during the Q-phase.
  7. Decide later on the `/qa run` comment trigger.

## 10. Cleanup, rollback and emergency disable

- **Kill switch, fastest, phone-friendly:** Settings → Secrets and variables → Actions → Variables → set `DARTS_EMULATOR_CI` to anything but `enabled`. Every job refuses to start.
- **Disable the workflow:** Actions → workflow → ⋯ → *Disable workflow*.
- **Cancel a run:** Actions → run → *Cancel*. Cancelled runs publish nothing, and the VM is destroyed.
- **Rollback:** revert the runner PR on `main` (one commit). Previous evidence comments stay as history.
- **Cleanup:**
  - artifacts expire after 14 days and can be deleted early;
  - reviewer branches `qa/reviewer/**` and request files are deleted when the exercise closes;
  - no runner state persists between jobs (ephemeral VM, no caches across trust boundaries).
- **Incident:** if a run shows any unexpected network or credential access, set the kill switch, keep the run's logs, and post to #10/#27. No secrets exist to rotate, but if F1 is still open, also rotate or disable the WIF provider.

## 11. Acceptance test plan for the runner itself

A stage passes only with its evidence posted on #27 and checked by the other assistant.

| Stage | Checks |
|---|---|
| **Q0** static | `actionlint`, permissions diff (`{}` / `contents: read` / `issues: write` only), every action pinned by SHA, no `id-token`/secrets/`pull_request_target`/`workflow_run`, CODEOWNERS covers `.github/**` |
| **Q1** fail closed | each must give **no PASS**: wrong or unknown candidate SHA (including a fork-only SHA); request SHA ≠ PR head; reviewer SHA not on `qa/reviewer/**`; missing suite; count below manifest; a skipped test; forbidden env var set; a test that fails; a test that crashes (no TOTAL line); timeout; cancellation; variable not `enabled`; dispatcher not allowed |
| **Q2** isolation (negative tests run *as* the sandbox user inside the offline namespace) | no route to github.com, npm, googleapis or the production hosts; DNS fails; metadata IPs rejected; `$GITHUB_TOKEN`/`ACTIONS_*` absent; runner home, `_temp` and event payload unreadable; no sudo; `/opt/darts-ci` not writable; loopback emulators reachable |
| **Q3** positive | a synthetic passing suite (PASS); a synthetic failing assertion (FAIL, test named); browser smoke at all 5 viewports with screenshots |
| **Q4** evidence | `files.sha256` reproduces locally for the exact SHAs; the #27 comment matches the artifact; ChatGPT retrieves and verifies the comment and the job summary through its connector (**this is the item-12 proof**) |
| **Q5** baseline then candidate | frozen baseline `204f2f2` (all suites, counts as recorded); then **PR #35 at `80e2741`** with the full suite list, plus ChatGPT's own reviewer tests; results compared with Claude's 186/186 and others. Any difference is investigated, not averaged |
| **Q6** stability | the same candidate run twice: identical verdict; flaky tests listed |

## 12. Can ChatGPT actually start runs and read results? (to be verified, not assumed)

Unknown today, and it decides the trigger design. ChatGPT should test on `test/chatgpt-capability-verification` and report on #27:
1. Can it list workflows and runs (`GET /actions/workflows`, `/actions/runs`)?
2. Can it read a job's **check-run summary** or **job logs**?
3. Can it download an artifact? (Probably not; then the #27 comment is the channel.)
4. Can it call `workflow_dispatch` on a workflow? Test against a harmless, already-disabled workflow and expect a refusal: **do not activate anything**.
5. Can it create files on `qa/reviewer/test` (yes, already verified) and read them back by SHA?

My own tools, for comparison:
- I can list runs and jobs and read job logs (that's how I found the C1 failure cause).
- I can't read repository variables or branch protection: "not permitted through this proxy" or 403.
- I haven't tried and won't try to dispatch anything without approval.

## Challenges to the proposal (summary)

1. Generalise C1 instead of building a parallel B. It is already reviewed and on `main`.
2. Specify the run-selection mechanism: a request file plus owner dispatch by id now; an optional ChatGPT comment trigger later.
3. Specify a results channel ChatGPT can read: a trusted `issues: write` publish job plus the job summary. Not artifacts alone; not branch writes.
4. Add expected-count and name manifests, plus the forbidden-environment check (our suites have skip switches).
5. Record F1 and F2 as prerequisites. The runner itself is safe, but the repository around it has two higher-risk paths.
6. Add a viewport matrix and spectator / fault-proxy coverage. Keep the Android and physical gaps explicit.
7. Fix the known C1 blocker (`/opt` trusted-path), settle Playwright 1.59 vs 1.63, add a `tests/package-lock.json` and a hashed Python requirements file, and pin the emulator jar.
