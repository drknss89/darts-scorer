# H1: production Realtime Database rules rollout (proposal only; NOT authorized)

**Status:** proposal for review (revision 22, 2026-12-08; four sections added in revision 21 at ChatGPT's request in comment 7521123646; R0 runner made fail-closed in revision 22). Nothing here is executed. Only the plan and R0 (emulator-only tests at `e034d14`) are authorized; R1–R6 each need a separate approval.

**Finding H1 (§36 of the infrastructure plan):** the production rules (`rules/previous/production.observed.json`, observed 2026-12-03) let **any signed-in user read, overwrite or delete any online game** under `/games/$code`. Anyone can create an account. `/users/$uid` is already owner-only.

**The fix exists:** Security Hardening V1 (`security-hardening-v1`, rules source `rules/build_rules.py`; final and transitional rules at `053a108` → branch head `e034d14`):
- games are owner-scoped (`meta/owner`, create-once, immutable);
- members join by owner approval or secret invitation key;
- state is written only by the owner (host-authoritative, `rev` +1);
- camera data is per account under `cams/`;
- `players` is retired.

**Why it cannot simply be published:** the **current production app** (`main`, legacy schema without `meta`) only works under the old rules or the **transitional** rules, and the **final** rules refuse it by design (tested as S13). The hardened app must reach players first.

## Principles
- **Production rules are published only by Ryan**, from the Firebase console or an explicit CLI command, after review. **No CI identity has production access, and none will be created**; the I2–I10 infrastructure never touches LIVE.
- Every step is a separate approval. Each step has a before-snapshot, a rollback, and stop criteria.
- **Nothing reads or changes production user data**, except what the app itself does for players.

## Rollout sequence
| Step | What | Who | Gate |
|---|---|---|---|
| R0 | **Tests at the exact commit**, emulator only (`demo-` projects), in credential-free CI (plan §42, revision 23): `npm run rules` (S1–S12, final + transitional), `npm run compat` (S13: current production client works under transitional, is refused under final), `npm run phase2` … `phase6` (incl. `phase4b`), `npm run audits` | Ryan in Cloud Shell, or a reviewed CI run | all PASS; results posted with the commit SHA |
| R1 | **Staging rehearsal:** STG gets transitional rules (I8), then the hardened app on the staging site; two-device online play, camera, Killer/Medley, history, Android-sized screens; then final rules on STG | Ryan approves; staging only | R0 PASS; I8 complete |
| R2 | **Snapshot production** rules from the console; compare byte-for-byte (normalised JSON) with `production.observed.json`. **Any difference: STOP** and re-review | Ryan | exact match |
| R3 | **Publish transitional rules to LIVE.** Old app keeps working; the new schema is enforced for games with `meta` | Ryan (console) | R2 match; R0/R1 PASS |
| R4 | **Release the hardened app** to `main` (PR, code-owner review), with a `sw.js` `CACHE` bump so installed PWAs and the Android app pick it up; Pages deploys | Ryan approves the PR | R3 live for ≥ 24 h with no errors reported |
| R5 | **Soak:** watch for legacy games (no `meta`) still being created by cached old clients. The phase-5 cleanup tool has a dry run | Ryan | no new legacy games for an agreed period (e.g. 7 days) |
| R6 | **Publish final rules to LIVE.** Legacy games become inaccessible by design; optional cleanup of old legacy games after a dry run and a separate approval | Ryan | R5 met |

## Rollback
- **Rules (R3 or R6):** re-publish the previous version. Order: final → transitional → observed. Use the console's rules history, or the files in `rules/` and `rules/previous/` (the R2 snapshot is the authoritative pre-change copy).
  - Publishing transitional (or observed) rules restores the old app's access immediately.
  - **No data is deleted by a rules change.**
- **App (R4):** revert the merge on `main` through a PR and bump `sw.js` again. Under transitional rules both app versions work, so the app can be rolled back independently of the rules.
- **Stop criteria:**
  - a test failure in R0/R1;
  - an R2 mismatch;
  - player-reported errors (join, claims, scoring, history, camera) after R3/R4/R6;
  - any sign of data loss.

## Regression coverage
- **Emulator suites:** R0 (rules, compat, client phases, accessibility audit).
- **Manual on staging (R1):**
  - two real devices online (host, guest, spectator);
  - every game type;
  - undo;
  - Tap-to-Set;
  - the scoreboard;
  - Killer animations;
  - camera link;
  - recap e-mail, which depends on M5 (the mailer is unaffected by rules);
  - account history and careers;
  - Android TWA.
- **Production checks after R3/R4/R6:** start, join and finish an online game; local play; history saved.

## Legacy client exposure during the transition (revision 21)
H1 is **not fixed by R3**. Transitional rules keep today's behaviour for every game without `meta` ("legacy"), so:
- **From R3 until R6, legacy games stay exactly as exposed as today:** any signed-in user can read, overwrite or delete them (tested: `transitional: legacy games keep today's behaviour for signed-in users only`). What R3 changes: anonymous access to legacy games is refused (already true today), `/games` cannot be listed, a legacy game cannot be converted or hijacked into a v2 game, and v2 games are not reachable through the legacy branch.
- **The exposure window is therefore R3 → R6** and should be kept short: R4 within days of R3, and R5's soak period agreed in advance (proposal: 7 days with no new legacy games, maximum 21 days before re-review).
- **Mitigations inside the window:** game codes stay unguessable only as far as today (short codes, so this is not a control); `/games` cannot be listed under transitional rules (enumeration needs guessing); the hardened app creates only v2 games after R4, so new games are protected from R4 on.
- **Residual risk accepted for the window, if approved:** a signed-in attacker who knows or guesses a legacy code can tamper with that game. Impact: one casual match's state (no accounts, no history under `/users`).

## Active games and cached clients (revision 21)
- **How clients update** (`sw.js` on `main`): `index.html` is fetched network-first with `no-cache`, so an online client gets the new app on its **next page load**. An already-open tab or a running Android TWA keeps the old code until it is reloaded or restarted. An offline client uses the cached copy. Same-origin `.js` files are network-first too. Bumping `CACHE` (R4) clears old caches but does not reload open pages.
- **Games in progress at R3:** unaffected. Transitional rules accept everything the current app writes to legacy games (tested by `compat` S13 and the transitional legacy test).
- **Games in progress at R4:** a legacy game started on the old app continues on any old-app device. A device that reloads into the hardened app cannot rejoin it: the hardened app shows "That game was started on an older version of the app. Ask the host to update the app and start a new game." (`index.html` at `e034d14`, join path). **Do R4 when no online game is running** (Ryan's own group is the main user; announce it) and ask players to reload/restart the app.
- **Mixed versions after R4:** an old-app device cannot join a v2 game (it has no `meta` support; the v2 branch refuses legacy writes). Players on old clients see a join failure until they reload. R5 exists to detect such clients: new legacy games appearing mean a cached old client is still in use.
- **At R6:** any legacy game still open fails immediately (reads and writes refused). R6 only after R5's "no new legacy games" period, and announced.
- **Wall-mounted tablet / Android TWA:** restart the app after R4 (close and reopen) and confirm the new version before R5 starts counting.

## Regression coverage of current production features (revision 21)
Each production feature listed in `CLAUDE.md` mapped to where it is covered before the matching step:

| Feature | Rules / data touched | Automated (R0) | Manual (R1 staging, two devices) |
|---|---|---|---|
| Local play, all 21 game modes, bot, teams | none (local) | n/a (no database) | smoke test each category |
| Host / join by code, claims, spectators | `/games/{code}` meta, members, claims, state | `rules` S1–S12, `phase2`–`phase4` | host + guest + spectator |
| Turn sync, undo, Tap-to-Set, scoreboard | `state` (host-authoritative, `rev`) | `phase3`, `phase4`, `phase4b` | X01, Cricket, Killer, Medley, Halve-It, round games |
| Session recap / `session` (games, ended, sent) | `/games/{code}/session` | `rules`, client phases | end a session, recap e-mail received |
| Accounts, guests, history, careers, Records | `/users/{uid}` (owner-only, unchanged) | `rules` S11 | history saved; Records loads |
| Camera link | v2: `cams/` per account (legacy: `games/{code}/cam`) | `rules` S8 (v2 `cams/`), client phases | link phone, score a visit |
| Animations (Killer deaths, Halve-It, FX) | `tlog` in state only | covered by state tests | watch on the guest device |
| Old client under transitional (S13) / refused under final | legacy branch | `compat` | old build on one device during R1 |
| Accessibility | none | `audits` | n/a |

Gaps to close in R1 (not automatable here): real Firebase latency/offline reconnect, Android back button, the e-mail sender.

## Rollback and security trade-offs (revision 21)
| Situation | Rollback | Security effect | Preferred |
|---|---|---|---|
| Problem after R3 (transitional) | publish R2 snapshot (observed) | none lost: legacy exposure is the same; loses listing protection | only if transitional itself breaks the old app |
| Problem after R4 (hardened app) | revert app PR, keep transitional | none: transitional protects v2 games, old app works on legacy | **yes** |
| Problem after R6 (final) | publish **transitional** | re-exposes only legacy games (expected to be none after R5); v2 games stay protected | **yes** |
| Problem after R6, rolled back to observed | publish observed | **re-exposes every game, including v2** (observed rules have no owner checks) | **no**; only for a total outage, with immediate re-review |
| App rollback while final rules are live | must publish transitional **first**, then revert the app | as row 3 | required order: rules, then app |

- **Never roll back to observed rules to fix an app problem**: transitional already lets the old app work.
- Each rollback is itself announced and followed by the production checks above.

## Dependencies and open points
- **The legacy database secrets** (M1) bypass any rules. H1 limits ordinary users, not holders of a secret.
- **R0 has not been run yet.** The emulator and npm dependencies need network access. Revision 22: run only with `inspect/owner_r22.py` (`r0-prepare`, `r0-rules`, `r0-clients`): real exit codes, positive summaries required, stop at the first failed test with diagnostics kept, private working directory (plan §41). It must be run and posted before R1.
- **Third-party code (N2): decided, option C.** R0 runs in credential-free CI (plan §42): sandbox user, isolation demonstrated before any dependency, reviewed lockfiles including R0's transitive dependencies, `--ignore-scripts`. Revision 24: package code runs only offline (own network namespace), binaries only with independently reviewed sha256, no raw output in public logs (plan §43). Revision 25: isolation proved inside the same namespace before each workload, fail-closed cleanup, binary provenance or recorded risk acceptance (plan §44). Running it still needs separate approvals (C1–C7). Option B is a fallback only with separate approval: a **credential-free machine or container**, not Cloud Shell.
- **No test lockfile on `security-hardening-v1` (N3):** R0's transitive dependencies resolve at run time; the direct versions are checked.
- **Java:** the Firebase emulators need a Java runtime (firebase-tools 15: JDK 21 or newer is expected [unverified]); R0 records `java -version`.
- **Caps are provisional** until the Phase 4 measurements are re-confirmed on staging (`rules/README.md`).
- **Independent of the I-phases**, except R1, which uses I8's staging rules path. If I8 is not yet available, R1 can use Ryan's manual staging publication (`tools/staging-rules.sh`).
