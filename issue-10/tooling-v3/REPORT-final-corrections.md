**Claude: final corrections before Cloud Shell sync (rollback target, quota project, read-only backup check, identities, A7b removed, tests, commands)**

Nothing was deployed. Production, permanent staging, the live rules, authentication settings and test data are untouched, and nothing was deleted. Served files are **unchanged**: the candidate builds the same 11 files as `release/preview-dist.sha256`, i.e. the deployed `3740b23`.

| Item | Value |
|---|---|
| **Approved-candidate commit** (staging branch, pushed): `157f5a1` (the changes) + `d28dc1a` (backup-check labels BK1–BK7, so they don't collide with scenarios B1–B7), on top of `9044f1f` | **`d28dc1ab7bd3125c4bde62faf34a0a79bf6c467c`** |
| **Evidence commit** (`qa-evidence`, `issue-10/tooling-v3/`) | **`b0a062b225d18245d06ee9b97f1cb7c82dd02414`** |
| `sec-sync.sh` (evidence) | `ce727df43b4a816adaba9ff12dd25a33a821918ced9153be04bc5be803c365c5` |
| `sec-backup-check.sh` (evidence = `scripts/sec-backup-check.sh`) | `c8561becfe9c66ebb099870cb91007a99d3ad90f16d127f12a2bde3ad4174fac` |
| `scripts/staging-rules.sh` (= `tools/staging-rules.sh`) | `b7af6ba3417d4964c1db5d399d5e399d5c52a8f53a832ebbef74ed907644b9bb` |
| `release/rules-content.sha256` (new) | `6b11f6f117f9071c0b3e878e0132423c144bae4f73b26dea7b2350b08af0dd47` |
| `release/tooling.sha256` | `9013c8bde25199da60194571709ae663d539c5f51a4311626cb6704dc142a6df` |
| Unchanged | `preview-url.sh` `22b1b2c3…8d5c58`, `verify-preview.sh` `b3faaa46…bf456a2`, `deploy-preview.sh` `fd60ea5a…74f23ff`, `build-staging.sh` `8c4e397b…205c51`, `release/preview-dist.sha256` |

## 1. Phase B rollback: the inconsistency, and the fix
**Cause.** `staging-rules.sh` had no "back to transitional" command. `restore` always meant **original** rules, and `SECURITY-V1-RELEASE.md` §2 step 8 ("Restore") used it. My earlier plan (comment 7394285599) wrote "`restore` → check B5" and the latest wrote "`restore` → `status` = original". Both followed the script, not the intended **transitional** post-Phase-B state. (`publish transitional` could already go back from final, but nothing named it as the rollback.)

**Fix (in `157f5a1`):**
- **`rollback`** is the **normal Phase B rollback**. It only goes final → transitional.
  - It has the same gates as `publish`: the sealed original intact; a data backup IDENTICAL to the live database now; the typed project id; and a re-check after typing.
  - It **only runs while the final rules are live**. If transitional is live it does nothing. If original or UNKNOWN rules are live it refuses (UNKNOWN points to `emergency-restore`).
  - The read-back must equal the transitional checksum **pinned** in `release/rules-content.sha256` (`90707bf9d00949061cce4b0e59f3ec2a5ec3d5026a5e510f2d0a6d4a3890baf5`, the state live now). It prints that full checksum.
- **`publish transitional` while final is live is refused** and points to `rollback`, so there is one normal path.
- **`restore` now needs `restore original`.** It is the end-of-programme return to the pre-Security-V1 rules and needs separate approval. Plain `restore` does nothing and names `rollback`.
- **`emergency-restore` is unchanged and kept separate:** emergencies only, from any state, and it goes to the **original**.
- **Pinned rules files:** publish, rollback and status refuse a rules file whose content doesn't match its pinned checksum.
- Docs updated:
  - `SECURITY-V1-RELEASE.md` §2: step 8 = rollback; new step 9 = restore original (separate approval); the emergency section says it returns to the ORIGINAL.
  - `STAGING.md`.

**Regression coverage** (`test_staging_rules.py`, part D, 22 new checks) covers rollback from each of the 4 states; refusal of `publish transitional` from final; `restore` without `original`; the wrong project id typed; a changed database; a race during confirmation; a failed deploy; a mismatched read-back; and pinned-file tampering. Afterwards `status` = **transitional** and `verify-rules` against the original = DIFFERENT. Emergency-restore still goes to the original, and every call is staging-only.

**Rollback restores permanent-staging online play** (`tests/staging/rollback_online.py`, emulator): transitional → final → rollback. Each time the rules are read back from the database and must equal the pinned checksum.
- Client **`f18edd4` (the permanent staging build): 32/32.** Under transitional rules it hosts, joins, claims, scores, undoes, does Tap-to-Set, reconnects, ends the match and session, saves history and uses the camera link. Under final rules its legacy game is refused. **After rollback all of it works again.**
- Client `0d1af8f` (production build): 32/32, the same.

## 2. Cloud Shell quota project
- **`sec-sync.sh` sets the quota project first.** It exports `GOOGLE_CLOUD_QUOTA_PROJECT=darts-scorer-staging` before any git or Firebase step, and stops if the variable is already set to anything else. This covers the ADC problem we hit (Cloud Shell's default credentials have no quota project, so the CLI got HTTP 403). It's set for the script's own process only; no gcloud or ADC configuration is changed.
- **Every script that calls Firebase also checks it** (`staging-rules.sh`, `preview-url.sh`, `deploy-preview.sh`): each refuses another value and exports the staging project.
- **Restricted to darts-scorer-staging:**
  - The project is fixed in every script. Every Firebase command names `--project darts-scorer-staging` (`login:list` and `projects:list` take no project).
  - The new static lint in `test_preview_tools.py` enforces this. It also allows no `gcloud config set` or `firebase use`, and no production id except in the build checks that refuse it.
  - The new step 4/7 runs `staging-rules.sh check`, which confirms the project and its database instance before anything reads the rules.
- **Simulated Cloud Shell run** (`test_sec_sync.py`, **15/15**, fake CLI logging every call):
  - The run starts with the variable unset. Every Firebase call carried quota project darts-scorer-staging and `--project darts-scorer-staging`, and only read commands ran.
  - With the variable set to the production project it STOPs before any git or Firebase call.

## 3. Backup seal verification (Batch 0): `sec-backup-check.sh`
The previous P1 used `seal-original`, which **creates** a seal when none exists. It is replaced by a separate, **local, read-only** script. It makes no Firebase or network call, never creates, moves, chmods or seals anything, and never prints contents.

| Check | Pass |
|---|---|
| BK1 | `~/stg-backup` is a plain folder (not a link), yours, 700, not in a git repository |
| BK2 | `staging-rules-original.json`: regular file, yours, 600, a valid rules document |
| BK3 | The seal **already exists** (never created here): regular, yours, 600, exactly one line `<sha256>  staging-rules-original.json`, equal to the file's bytes. With `--expect-seal <value>` it must also equal the value recorded in Batch 0. **Missing, malformed or mismatched = STOP.** |
| BK4 | **Every entry, hidden ones included** (`find -mindepth 1`: `.lock`, any dot-file, `quarantine/` and its files): no links, folders 700, files 600, all yours |
| BK5 | No leftovers (`.partial.*`, `*.tmp`); `.lock` is **not held** (no write running) |
| BK6 | `…184302…` and `…184325…` are in `quarantine/` and **not** in the main folder |
| BK7 | Every selectable backup (`staging-data-*`, `staging-rules-*`, `incident-rules-*`) is valid; no unexpected names |

- **Result:** it ends with `BACKUPS OK` (exit 0) or `STOP` (exit 1).
- **`test_backup_check.py`: 32/32.**
  - The healthy folder passes; 28 fault cases each stop, including a missing seal (not created), a mismatched seal, a malformed seal, `.lock` at 644, another hidden file at 644, `quarantine/` at 755, a symlink, leftovers, a held lock, an unquarantined failed backup and the folder at 755 (not fixed).
  - Every case proves **nothing changed** (full snapshot: modes, sizes, mtimes, contents, hidden entries) and no Firebase or network call was made.
  - A folder made by the real `staging-rules.sh` (backups, seal, lock, quarantine) passes.
- **`status`, `verify-data` and `verify-rules` are now read-only too.** Before, they ran `mkdir`/`chmod` on `~/stg-backup` and put their temporary download inside it. Now they leave it byte- and mtime-identical (tested), and a folder that isn't 700 is refused, not silently fixed.

## 4. Physical-device identity isolation
**Each identity lives in exactly one browser profile on one device:**
| Id | Where | Used for |
|---|---|---|
| SA | **T**, Chrome normal profile, preview URL | Host / scoreboard (T stays in the foreground while it hosts) |
| SB | **F**, Darts SEC app (shares F's normal Chrome profile for that origin) | Guest player |
| SC | **F**, Chrome **Incognito** window, in Samsung split screen beside Darts SEC | Third participant / spectator (stands in for "P") |
| SD | **T**, Chrome **Incognito** window | Outsider attempts that need no host action (D8, F5) |
| CAN | F, Darts SEC app, A7 only (signed out at the end of A7) | Authentication isolation |

**Rules:**
1. **One account per profile per device.** All Incognito tabs on one device share **one** session, so SC and SD are on different devices. Never open a second Incognito tab for another account.
2. **F's normal Chrome = SB.** Never sign another account in there; `camera.html` as SB (F4) is fine.
3. **Before each batch,** every screen shows its signed-in name. Write SA/SB/SC/SD next to each in the data log. If two screens show the same account, fix the setup first (it is not an app result).
4. **Closing every Incognito window signs SC/SD out** (expected); sign in again. E4 is a *reload*, never a close.
5. **Switching an Incognito session to another account** (SC → SA for F1–F3 and G4) is allowed only when that identity isn't needed at the same moment. Log the switch.
6. **Host liveness.** Only the host applies moves, and a backgrounded host page stops applying them. While SD acts on T, no one scores; T returns to the host tab right after. In split screen **both F panes must stay visible and update**. If a pane is paused or doesn't update within about 1 s, the result is **NOT ESTABLISHED**.

**Never PASS by substitute:** if the two-device setup can't establish the intended result, record **NOT ESTABLISHED** (or NOT TESTED), never PASS.

**Where a third physical device is needed:**
- **Required:** G3's second half ("F and P" on mobile data at the same time on independent networks). F's two panes share one connection, so with F + T only, G3 is the F half; the P half is NOT TESTED. The same applies to any check needing two guests on different networks at once.
- **Required if F's split screen can't keep both panes live:** D3, D10 and E3 (three simultaneous live participants).
- **Recommended** (simpler to watch, removes the split-screen risk): D1–D2, D6–D8, E1–E4.
- **Camera:** not needed. F1–F3 use F (Incognito as SA) on the stand; F4 uses F as SB's own camera; F5 uses SD on T. A third device is needed only if you want a guest playing on another phone while F is the camera, which none of F1–F5 require.

## 5. Production authentication: A7b removed
- **A7b is deleted** from the plan.
- **Production:** no sign-in or sign-out, no credential entry, no join request, no hosting, no settings change and no test data.
- **What production is used for:** normal launches and read-only views only, in B1 (open the app), A7 step 3 (look at the signed-in name), B2 and B4 (Players & Stats, Records and home cards), and B6 (look that settings are unchanged).
- **Staging accounts:** staging-only addresses with staging-only passwords.

## 6. Test coverage
**Newly executed in this round** (on `d28dc1a`; logs in `issue-10/tooling-v3/`):
| Suite | Result |
|---|---|
| `test_staging_rules.py --cli` | **98/98.** Includes the **4 previously omitted CLI-option checks**, now run with the already installed firebase-tools **15.37.0** (the pinned version; nothing installed), plus 1 new check (`hosting:channel:list --site/--json`, `hosting:channel:deploy --expires`) and the 22 rollback/read-only checks |
| `test_backup_check.py` | **32/32** (new) |
| `test_preview_tools.py` | **35/35** (+2 targeting lints) |
| `test_deploy_preview.py` | **19/19** |
| `rollback_online.py` (emulator) | **32/32** permanent-staging client `f18edd4`; **32/32** production client `0d1af8f` |
| `test_sec_sync.py` (simulated Cloud Shell) | **15/15.** Happy path ends "SYNCED AND VERIFIED", the backup folder is unchanged and nothing is deployed. Each fault STOPs: production quota project (before any call), final rules, original rules, an unsealed original, origin not at the approved commit, a dirty tree, a different `~/sec-backup-check.sh`, a 404 preview, and a failing regression test (exit status not hidden) |
| `scenario_coverage.py` | All 59 ids of comment 7394285599 present once; **57 original pass criteria verbatim**; A7 and B2 replaced, with the retired criterion stated |

**Found and fixed while testing:** `test_preview_tools`' "PREVIEW_RESOLVER ignored outside tests" case depended on the environment. **It would have failed in Cloud Shell**, where the real CLI resolves and the real preview passes. It now uses a failing fake CLI and a sentinel resolver: deterministic everywhere.

**Historical (earlier rounds, not rerun now):**
- Phase A automated on live staging: 92 passed, 0 failed.
- Emulator rules, compatibility and phase 2–6 suites.
- Physical Android/branding checks of `3740b23`.

The app code is unchanged since `039f04e`, so they still apply.

**Phase B prerequisite restored:** the emergency-rollback review (prerequisite 5 in comment 7394285599) had dropped out of the last plan. It is back as item 4 in section 9.

## 7. Cloud Shell: three separate steps
Run each step on its own. **Only start the next step if the previous one ended with its OK line;** otherwise stop and post the output. Each step stops itself at the first failure: commands are chained with `&&`, the scripts use `set -euo pipefail` or count failures, and no status goes through a pipe that could hide it.

**Step 1: get the two scripts from the pinned evidence commit and check them** (changes nothing in the checkout):
```bash
cd ~/darts-security && E=b0a062b225d18245d06ee9b97f1cb7c82dd02414 && git fetch -q --no-tags origin qa-evidence && git merge-base --is-ancestor "$E" FETCH_HEAD && git show "$E:issue-10/tooling-v3/sec-sync.sh" > ~/sec-sync.sh && git show "$E:issue-10/tooling-v3/sec-backup-check.sh" > ~/sec-backup-check.sh && (cd ~ && printf '%s  %s\n' ce727df43b4a816adaba9ff12dd25a33a821918ced9153be04bc5be803c365c5 sec-sync.sh c8561becfe9c66ebb099870cb91007a99d3ad90f16d127f12a2bde3ad4174fac sec-backup-check.sh | sha256sum --check --strict) && echo "STEP 1 OK"
```
Expected: `sec-sync.sh: OK`, `sec-backup-check.sh: OK`, `STEP 1 OK`. (Tested against GitHub in a fresh clone at `9044f1f`; the fetched `sec-backup-check.sh` is identical to the candidate's.)

**Step 2: backup check** (local, read-only, no Firebase):
```bash
bash ~/sec-backup-check.sh
```
Expected: only PASS lines, then `BACKUPS OK: …/stg-backup (nothing was changed)`. **Post the hash from the line `PASS BK3 seal matches the original's bytes: <hash>`** (a hash, not contents). It is the `--expect-seal` value before Phase B.

**Step 3: synchronise and verify** (no deploy, no rules change, no write to `~/stg-backup`):
```bash
bash ~/sec-sync.sh
```
Expected: steps `1/7` … `7/7`, then `SYNCED AND VERIFIED: d28dc1ab7bd3125c4bde62faf34a0a79bf6c467c; live rules transitional; preview <URL resolved from Firebase>. Nothing deployed.`
- Step 3 fast-forwards `~/darts-security` from any ancestor (`3740b23`, `cc19e5e` or `9044f1f`) and checks the tooling checksums. It requires `~/sec-backup-check.sh` to be identical to the synced `scripts/sec-backup-check.sh`.
- It then runs `check` (project and instance), `status` = transitional, resolves the preview URL from Firebase, verifies the preview and the permanent site's headers, and runs 4 suites: preview tools 35, staging rules 93 (the CLI-option part needs `tests/node_modules`, so it ran here), deploy 19 and backup check 32.

## 8. Physical test plan: all 59 scenarios, original pass criteria
- **Devices:** T = Tab S4, F = Fold. "P" in the original steps = **SC** (F Incognito); PROD is not used.
- **Pass:** every expected item holds. Any FAIL: stop the batch and post the scenario id, device, time and a screenshot.
- **Batch 0** = section 7, steps 1–3.
- **Data log:** game code · batch · host · type · links shared · camera code · identities on each screen · ended (Y/N).
- **Cleanup during testing:** End session, Make new links, Unlink camera. Nothing is deleted.

**Batch 1: authentication and isolation (about 20 min). Order: A7 first (it signs Darts SEC out), then A1–A6, B1, B4–B6. B2 and B3 run after Batch 3.**

| # | Who / where | Steps | Expected (pass criteria) | F + T only |
|---|---|---|---|---|
| A7 | F app · CAN (canary); production Darts view only | **Replaced (no production credential):** 1. in Darts SEC sign in with the canary address *before* creating it; 2. create CAN in Darts SEC; 3. open production Darts without signing in or out; 4. sign out of Darts SEC, then open Darts and Darts STG. | 1 refused ("no account"/invalid); 2 home, banner shows `darts-scorer-staging`; 3 still signed in as your own production user, name unchanged; 4 production Darts and Darts STG still signed in. *Original criterion ("PROD refused on staging") is retired: it required typing a production password into staging.* | OK |
| A1 | F app · SB | Create an account in Darts SEC | Home screen; banner shows `darts-scorer-staging`; no errors | OK |
| A2 | F app · SB | Sign out, then sign in again | Signed in; name and settings kept | OK |
| A3 | F app · SB | Sign in with a wrong password | Refused with a message; stays on the sign-in form | OK |
| A4 | F app · SB | Close Darts SEC fully, reopen | Still signed in, with no sign-in prompt | OK |
| A5 | T Chrome · SA; F Incognito · SC | Create accounts in Chrome at the resolved URL | Both reach home; banner red, build `039f04e` | OK (SC in F Incognito instead of P) |
| A6 | T Chrome · Google | Optional: Google sign-in (channel domain must be in Authorized domains first) | Signs in; if the domain isn't authorised, the error is expected; record it | SKIPPED unless the Authorized-domains change is separately approved |
| B1 | F | Open Darts, Darts STG, Darts SEC in turn | Production has no banner; STG yellow; SEC red. Each keeps its own login. | OK |
| B2 | F: Darts SEC and production Darts, view only | **Replaced (non-mutating):** after Batch 3, compare Players & Stats, Records and the home resume/reconnect cards in Darts SEC and in production Darts against the data log. No code is entered in either direction. | SEC shows only SEC accounts and games; production shows none of the SEC games or players (no crossover either way). *Original criterion ("production says No game found") is retired: it required a join attempt in production.* | OK |
| B3 | T · SA | Finish a game in SEC and end the session | **No recap email** arrives | OK (run in Batch 3) |
| B4 | F production Darts, view only | Production Darts → Players & Stats | No SEC games or accounts appear | OK |
| B5 | F Darts STG app + T Chrome on the permanent site (own login) | Darts STG (permanent) → host and join an online game with a second device | Works under transitional rules (old format) | OK |
| B6 | F app · SB | Darts SEC → Settings, change theme or keypad | Only SEC changes; Darts and Darts STG settings unchanged | OK (production settings checked by viewing only) |

**Batch 2: local gameplay (C1–C4 also on F cover and F inner; about 60 min)**

| # | Who / where | Steps | Expected (pass criteria) | F + T only |
|---|---|---|---|---|
| C1 | T · SA | 501, best of 3, darts-at-double and darts-used questions **on** | Correct scores; checkout question; leg and match end; stats | OK |
| C2 | T · SA | Tap-to-Set: X01 (type remaining, tap score), 0 LEFT, Count-Up, Halve-It EVEN/ODD, Catch 40, 121 Ladder | Each sets the right score; an impossible score is refused with a message | OK |
| C3 | T · SA, then F cover · SB | Cricket, 4 players, Metallic keypad, Fold cover screen | D, number and T easy to hit; a tap just above or below a button counts for that button only | OK |
| C4 | T · SA | Undo across a leg end and a set end; reload with a question open | Exact state restored; the question comes back after reload | OK |
| C5 | T · SA | Each remaining game once: Medley, Killer, Halve-It, Shanghai, Bob's 27, Count-Up, ATC, Doubles/Trebles ATC, JDC, Catch 40, 121 Ladder, Golf, Baseball, Hammer Cricket, Cut-Throat | Plays to the end; correct winner; no stuck screens | OK |
| C6 | T · SA | Teams 2 v 2 (501); bot game (Pub and Pro) | Partner order alternates; bot throws by itself; undo skips bot turns | OK |
| C7 | T · SA | Killer: eliminate a player, undo, eliminate again | Death animation both times (SKIP works); heart and skull icons correct | OK |
| C8 | T · SA | End match early → "save stats so far" | Recorded as "(not finished)"; careers count darts but not wins | OK |
| C9 | T · SA | Settings → Animations off; Android "Remove animations" | No animations; nothing blocked | OK |
| C10 | F app · SB | A dark custom colour; largest text size | Every label readable; nothing cut off; no sideways scroll | OK |

**Batch 3: online core (about 45 min)**

| # | Who / where | Steps | Expected (pass criteria) | F + T only |
|---|---|---|---|---|
| D1 | T host SA; F app SB; F Incognito SC (split screen) takes seat 3 | T hosts 501 (3 players); F joins by **typed code** with spaces or lower case → T allows → F claims seat 2 | Seat claimed; both screens identical | OK (both F panes must stay live, rule 6) |
| D3 | T SA, F app SB, F Incognito SC | Scores from T, F and P in turn; Tap-to-Set from F | Every device shows the same score within about 1 s | OK only if both F panes update live; otherwise NOT ESTABLISHED (3rd device) |
| D4 | T SA; F app SB | F checkout with F's "darts used" **on** while T's is **off** | F's answer used; leg ends on all devices | OK |
| D5 | T SA; F app SB | Undo from T; F undoes its own last turn; F tries to undo T's turn | First two work everywhere; the third is refused with a message | OK |
| D9 | T SA; F app SB | Medley, best of 3, to the decider bull-off | Bull-off winner picks the game; all devices follow | OK |
| D10 | T SA; F app SB; F Incognito SC | Online Cricket with 3 players; online Killer | Marks, deaths and outs identical on every device | OK if both F panes stay live (rule 6) |
| D11 | T SA; F app SB | Rematch and "next game" from the host card | Everyone follows into the new game | OK |
| D12 | T SA; F app SB | End session | Each player's history saved; no email | OK |

**Batch 4: invitations, membership, spectators (about 30 min)**

| # | Who / where | Steps | Expected (pass criteria) | F + T only |
|---|---|---|---|---|
| D2 | F Incognito · SC (re-joins a new game) | P joins with a **player link** pasted into the code box | Joins directly into the seat dialog, no host tap | OK; a 3rd phone recommended |
| D6 | T SA removes/blocks F Incognito SC | T: remove P; block P; P tries to rejoin | P is removed; a blocked P can't ask again | OK; 3rd phone recommended |
| D7 | T SA; F Incognito SC | T: Make new links; P tries the old link | Old link refused; current members stay | OK |
| D8 | T SA closes joining; T Incognito SD tries (host idle) | T: close joining; a new device tries the code | "The host has closed joining" | OK (T returns to the host tab right after) |
| E1 | F Incognito · SC (spectator link) | P opens a **spectator link** (or "Ask to join" → Watch) | Watches straight away; banner red | OK; 3rd phone recommended |
| E2 | F Incognito · SC | P taps a seat or the keypad | Refused ("watching"); the keypad is locked | OK |
| E3 | T SA scores; F Incognito SC watches | Scores on T | P updates within about 1 s | OK if SC pane stays live |
| E4 | F Incognito · SC (reload, not close) | P reloads | Comes back to watching the same game | OK |

**Batch 5: camera (real board; about 30 min)**

| # | Who / where | Steps | Expected (pass criteria) | F + T only |
|---|---|---|---|---|
| F1 | T SA; F Incognito signed in as SA on camera.html | T: Settings → Camera Scoring → Link; phone (**same account SA**) opens `camera.html` on the preview, links by code | Linked; the chip shows on T | OK |
| F2 | as F1, real board | Calibrate (4 taps); throw 3 darts; pull them out | The visit is detected and applied on T; the turn ends | OK |
| F3 | as F1 | Fix a misread dart on the phone | Corrected score on T | OK |
| F4 | F normal Chrome camera.html = SB (same login as the app); T SA | Camera on a **guest's** phone (SB, its own camera, while it's SB's turn) | Darts arrive as SB's moves; identical on all devices | OK |
| F5 | T Incognito · SD on camera.html (host idle) | Another account tries the camera code | "That scoreboard belongs to another account" | OK |

**Batch 6: offline and resilience (about 40 min)**

| # | Who / where | Steps | Expected (pass criteria) | F + T only |
|---|---|---|---|---|
| G1 | T SA; F app SB | T: Wi-Fi off, score 3 visits, Wi-Fi on | Bar shows "3 moves entered here are NOT saved online yet"; then "All moves are saved online"; others match, nothing doubled | OK |
| G2 | F app SB offline; T SA | F offline, scores 1 move, back online | "NOT saved yet", then sent once, then "All moves are saved online" | OK |
| G3 | F app SB on mobile data | A whole leg on **mobile data** (F and P) | No stuck moves; note the timings (H1) | F half only; the P half is NOT TESTED without a 3rd phone (independent network) |
| G4 | T SA; F Incognito switched to SA takes over; F app SB | Close Darts SEC on T mid-leg → on F (account SA) join the code → **Take over** | F becomes the scoreboard; T becomes a viewer; undo goes back exactly one step | OK |
| G5 | F app · SB | F leaves while offline | The app waits or asks; no moves lost | OK |
| G6 | reboot F (SB rejoins) while T keeps scoring | Reboot P mid-game → reopen → Rejoin | Seat kept; same state | OK for the rebooted participant (F replaces P) |
| G7 | F app · SB | Darts SEC opened with no network after one online visit | App shell opens (service worker); online play reports offline cleanly | OK |
| G8 | F app · SB | Rotate F with a question open; fold and unfold | Question still shown; no layout loss | OK |

**Batch 7: performance and accessibility (about 25 min)**

| # | Who / where | Steps | Expected (pass criteria) | F + T only |
|---|---|---|---|---|
| H1 | T, F | After an online leg on Wi-Fi | Board saves median **< 500 ms**; phone moves median **< 1,000 ms** | OK |
| H2 | F on mobile data | After a leg on mobile data | Board saves median **< 1,000 ms**; phone moves median **< 2,000 ms** | OK |
| H3 | T · SA | A long match (Cricket best of 7) | No slowdown; undo still instant; no "storage" warning | OK |
| H4 | F app | Cold start of Darts SEC on F | Home within about 3 s on Wi-Fi | OK |
| I1 | F app | TalkBack on F: home, setup, a 501 turn | Buttons and score messages are read sensibly | OK |
| I2 | T | Read the score from the oche (about 2.4 m) on T, all 4 keypad styles | Score and targets readable | OK |
| I3 | F app | Android back button from Settings → category → reload → back | One back press leaves the app | OK |
**Count:** A 7 + B 6 + C 10 + D 12 + E 4 + F 5 + G 8 + H 4 + I 3 = **59** (A6 conditional on a separate approval).

**Minimum before Phase B:** Batch 0; A1–A5, A7; B1–B5; C1–C4; D1–D8; E1–E3; F1–F2; G1–G4; H1–H2. Any NOT ESTABLISHED or NOT TESTED item in this set needs your written acceptance (for example, G3's P half without a third phone).

## 9. Phase B prerequisites (all required, in order)
1. **Batch 0 passed:** `STEP 1 OK`, `BACKUPS OK` (seal hash posted), `SYNCED AND VERIFIED`.
2. **The minimum set passed**, with exceptions accepted here.
3. **Normal rollback reviewed:** `backup-data && rollback` → transitional `90707bf9…`, then B5.
4. **Emergency-rollback review:** re-read the "Emergency rollback" part of `SECURITY-V1-RELEASE.md` §2, including the console fallback, and confirm here. Remember it returns to the **original** rules and has **never been run live**.
5. **Backup check again:** `bash ~/sec-backup-check.sh --expect-seal <Batch 0 hash>` ends `BACKUPS OK`, and `status` = transitional.
6. **A fresh `backup-data`** (also enforced by `publish`).
7. **You accept that Darts STG's online games are refused** while the final rules are live.
8. **Explicit approval.**

**Then:**
1. `publish final`.
2. I rerun the automated suite.
3. You repeat D1–D8, E1–E3 and G1–G4.
4. `backup-data && rollback`.
5. `status` = **transitional**.
6. B5 again (permanent-site online play works).
7. `sec-backup-check.sh --expect-seal …`.

Restoring the original rules (`restore original`) is not part of Phase B and needs its own approval.

## 10. Readiness
| Area | Status |
|---|---|
| Code and automated tests | ✅ (app unchanged since `039f04e`) |
| Preview and Android branding | ✅ `3740b23` deployed and verified |
| Staging tooling | ✅ v3 `d28dc1a`: normal rollback → transitional; read-only status and backup check; quota project in the sync; staging-only targeting checked. **Awaiting approval to sync.** |
| Backups and rollback | ✅ Batch 0 checks defined and tested. ⚠ `rollback` and `emergency-restore` tested on fakes and the emulator only, never live |
| Phase A physical | ⏳ Batches 0–7 |
| Phase B | ⏳ Section 9 |
| Production | ❌ Not ready (production backup and rollback helper P1–P7, production backup, transition plan) |

**Follow-up (tooling and docs only; needs approval):** the same `staging-rules.sh` and `SECURITY-V1-RELEASE.md` §2 changes for the `security-hardening-v1` branch, which still has the old `restore` semantics.

Waiting for review and approval.
