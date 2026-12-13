# QA runner: owner preflight (prepared, nothing approved by this file)

There are three **separate** owner decisions, in this order. Each needs its own approval naming an exact SHA or setting. None follows from another.

## Gate 1: merge PR #36 (inert)

What merging changes on `main`:
- `.github/` files only: no app file, so the live site's content doesn't change.
- `qa-tests.yml` is added. It is `workflow_dispatch` only, and both jobs are skipped unless `vars.DARTS_QA_RUNNER == 'enabled'` and the actor is drknss89.
- The C1 workflows and tools move to C1.1 R3 plus the QA delta (`QA-REFERENCE.md`). They stay gated by `vars.DARTS_EMULATOR_CI == 'enabled'`.
- The push to `main` starts the usual **Pages build** (the same site files). This also serves as the F4b positive check (GitHub-created actions only).
- No secrets, environments, `id-token` or deployment are involved.

**Before merging** (look only; screenshots are fine):
1. Settings → Secrets and variables → Actions → **Variables**: names only. Expected: neither `DARTS_QA_RUNNER` nor `DARTS_EMULATOR_CI`.
2. Same page, **Secrets** tab: names only. Expected: none, or names unrelated to these workflows.
3. ChatGPT's review of the exact head SHA has no open findings, and `QA-REFERENCE.md` was recomputed independently.

The merge itself: the owner's **"Bypass rules and merge"** of PR #36 at the exact approved head (ruleset 28885379).

## Gate 2: activation (owner setting)

Settings → Secrets and variables → Actions → Variables → **New repository variable** `DARTS_QA_RUNNER` = `enabled`. Turning it off again (delete it, or change the value) stops new runs at once. Cancel a running run from its run page.

## Gate 3: each run (Q0–Q6)

- Before every dispatch, the owner confirms in chat the **request SHA**, the **candidate SHA (PR head)** and the **harness SHA**. The report echoes them.
- **Q0 first run, checks to confirm** (ChatGPT reads the evidence artifact):
  - Playwright 1.59.0 `browsers.json` gives chromium revision 1217, so the install folders `chromium-1217` and `chromium_headless_shell-1217` are right;
  - the emulator jar's sha256 matches `firebase-tools@15.37.0` `database.expectedChecksumSHA256` (`fetch_binaries` already enforces this);
  - `npm ci` lockfile integrity for r0 and the rules tests;
  - the reference hashes of the files that actually ran.
- **Q5** is PR #35 at its head. It stays **on hold for merging** whatever the result.

## Not part of this preflight

- The F1 negative test (separate approval).
- Collaborator ref deletion (known gap).
- Any SECURITY, STAGING or LIVE deployment.
