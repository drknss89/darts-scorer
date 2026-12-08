# H1: production Realtime Database rules rollout (proposal only; NOT authorized)

**Status:** proposal for review (revision 20, 2026-12-08). Nothing here is executed.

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
| R0 | **Tests at the exact commit**, emulator only (`demo-` projects): `npm run rules` (S1–S12, final + transitional), `npm run compat` (S13: current production client works under transitional, is refused under final), `npm run phase2` … `phase6`, `npm run audits` | Ryan in Cloud Shell, or a reviewed CI run | all PASS; results posted with the commit SHA |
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

## Dependencies and open points
- **The legacy database secrets** (M1) bypass any rules. H1 limits ordinary users, not holders of a secret.
- **R0 has not been run in this session.** The emulator and npm dependencies need network access. It must be run and posted before R1.
- **Caps are provisional** until the Phase 4 measurements are re-confirmed on staging (`rules/README.md`).
- **Independent of the I-phases**, except R1, which uses I8's staging rules path. If I8 is not yet available, R1 can use Ryan's manual staging publication (`tools/staging-rules.sh`).
