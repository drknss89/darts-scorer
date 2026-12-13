# Pinned dependencies: proposed values for review (QA runner design patch)

These are inputs, not activation. **Update 2026-12-12 22:24 ET:** all three binaries are now written into `targets.json` (see the decision below), so `ci_targets.py tests` resolves. The runner still can't start without the owner's repository variable and an approved, merged PR. The values below were produced in Claude's workspace on 2026-12-12 with the same commands C1's prepare mode uses. Each needs independent confirmation by the reviewer, or by a separately approved prepare run, before it goes into `targets.json`.

## Committed in this PR (inert until `targets.json` is complete)

| File | What | sha256 |
|---|---|---|
| `.github/ci-tests/r0/package-lock.json` | `npm install --package-lock-only --ignore-scripts` for `tests/package.json` sha256 `da33e94c…` (the harness at PR #35 `80e2741`); 689 packages; `lockfile_review.py` 0 problems against `R0_PINNED` | `8abfa6db372ab0e623e0db97dbb61d3fe13d0b9d33a98eb7dcbe484b3f07ee59` |
| `.github/ci-tests/requirements.txt` | `playwright==1.59.0` (the version in `targets.json`) plus greenlet 3.2.5, pyee 13.0.1 and typing-extensions 4.16.0. Wheels only, cp312 / manylinux_2_17_x86_64 (the hosted image's Python 3.12). `check_requirements` reports 0 problems | (see file) |

`npm ci` refuses if the adopted harness's `tests/package.json` doesn't match this lockfile. A harness that changes its dependencies therefore needs a new reviewed lockfile; nothing is resolved on the fly.

## Binaries: entered into targets.json (owner decision recorded)

| Binary | URL | size | sha256 | Provenance |
|---|---|---|---|---|
| Database emulator 4.11.2 | `storage.googleapis.com/firebase-preview-drop/emulator/firebase-database-emulator-v4.11.2.jar` | 34495935 | `b70d99344caf17c98b6f910fa8f6edf32a7c016cb1035e8915f70d38901eb97f` | **upstream-package**: equals `database.expectedChecksumSHA256` in `firebase-tools@15.37.0` `lib/emulator/downloadableEmulatorInfo.json` (size matches `expectedSize`) |
| Chrome for Testing 147.0.7727.15 (`chrome-linux64.zip`) | `storage.googleapis.com/chrome-for-testing-public/147.0.7727.15/linux64/chrome-linux64.zip` | 178629879 | `04883e331b31448d6255fa058f0e1c7e8657c004da1f8a1c04eb28855a37ec6c` | **none published**: needs the owner's recorded risk acceptance (`issue-10#<comment id>`) or the C1 origin-vs-CDN comparison |
| Chrome for Testing 147.0.7727.15 (`chrome-headless-shell-linux64.zip`) | same folder | 117394312 | `cf779cd5486f3fc5a18bea4ac606026a1667ae16efaee15af51bd3ad3ae01092` | as above |

Chromium 147.0.7727.15 is the version Playwright 1.59.0 expects: `browsers.json` in the reviewed wheel lists `chromium` revision 1217, browserVersion 147.0.7727.15.

**Not confirmable from Claude's workspace:** `cdn.playwright.dev` is not reachable from it, so the CDN comparison has to come from the reviewer or a prepare run.

## `i4_test_sha` (blocker a, proposed)

`d47f54fe145fa6d680b2fec6592db81e73eb5e62` on the new branch `infra/i4-rules-lock`. It is `infra/i4-review` @ `95123c8` (unchanged) plus one file, `.github/rules-tests/package-lock.json`:
- produced with `npm install --package-lock-only --ignore-scripts` (C1's prepare command);
- 687 packages;
- `lockfile_review.py` against `RT_PINNED` (`@firebase/rules-unit-testing` 5.0.2, `firebase` 12.19.0, `firebase-tools` 15.37.0): 0 problems;
- 3 packages declare install scripts, which are never run (`npm ci --ignore-scripts`);
- sha256 `d0e2f07c1880401b9a9da5d12dd437ca775e00171406ed3e37cbe12d4d27aea9`.

That branch's workflows are `workflow_dispatch` / `workflow_call` only, so pushing it started no run (checked).

**Still needed before activation:**
- the Chromium provenance decision;
- an owner-approved, reviewed PR that writes these entries into `targets.json`.

## Chromium provenance decision (blocker b, resolved)

- **The comparison:** the owner chose "compare two sources". In the owner's Cloud Shell (22:23 ET), both Chrome for Testing files were byte-identical to Claude's values. However, `cdn.playwright.dev/builds/cft/…` turned out to **redirect to the same Google bucket**, so it isn't an independent source (#27 comment 7665099565).
- **The decision:** the owner accepted the residual risk (a compromise of Google's bucket) for exactly these two sha256 values: "Yes", 22:24 ET. It is recorded on issue #10, comment **7665117502**.
- **In `targets.json`:**
  - both Chromium entries use provenance `{"type": "none", "risk_acceptance": "issue-10#7665117502"}`;
  - their URL is Playwright's own download path. Every hop is allow-listed: `cdn.playwright.dev/builds/`, then `storage.googleapis.com/chrome-for-testing-public/`;
  - the emulator jar keeps **upstream-package** provenance (`firebase-tools@15.37.0`, `database.expectedChecksumSHA256`).
- **Checks:** `ci_targets.py tests` now resolves, and `fetch_binaries.check_entry` accepts all three entries.
- **Still to confirm in qualification:** the destination folder names (`chromium-1217`, `chromium_headless_shell-1217`), against Playwright 1.59.0's `browsers.json` revision 1217, in the first hosted run.
