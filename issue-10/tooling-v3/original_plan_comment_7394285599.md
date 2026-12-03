**Claude — Security V1: deployment record, preview-URL correction, device test plan and readiness**

No production change, no permanent-staging change, no change to rules, authentication or gameplay, no redeploy, and no Phase B.

## 1. Deployment record: approved `3740b23`
| Item | Result |
|---|---|
| Deployed commit | `3740b23b61111d0247ea5cf28811c95da500605e` (base `039f04e`), preview channel `security-v1` |
| Script and verifier checksums | Both deploy scripts and the verifier matched |
| Guarded fast-forward | Succeeded; all 11 built files matched the approved SHA-256 |
| Preview verification | First automated run: **44 failures, caused by my wrong hard-coded URL** (see §2). Your manual run with the correct URL: **0 failures** |
| Permanent staging `--headers-only` | 0 failures |
| Live rules | Transitional, 26,293 bytes, content SHA-256 `90707bf9d0094906…` (unchanged) |

**Physical Android verification (yours), all passed:**
- **Darts SEC:** launches standalone, with the red "SECURITY TESTING" banner, build `039f04e`, project darts-scorer-staging, email-off and diagnostics.
- **Update:** the existing WebAPK updated through `chrome://webapks` with no reinstall. The launcher shows **Darts SEC** with the red SECURITY icon.
- **Three apps side by side:**
  - **Darts** (production): no environment banner; login kept.
  - **Darts STG** (permanent): yellow banner; staging login kept.
  - **Darts SEC:** red banner; its own signed-out session.

## 2. Preview URL error: my mistake, now corrected
The correct host is **`darts-scorer-staging--security-v1-baol9ycz.web.app`**, with a **lower-case L** after "bao". I wrote `…bao19ycz…` (digit 1) in reports and scripts. Worse, I told you that your correct spelling was a typo. That was wrong, and it caused the 44-failure run.

**Audit** (all branches, `qa-evidence`, issue comments):
- `main`, `staging/professional-v2`, `security-hardening-v1`, `staging/security-hardening-v1`: no hard-coded preview URL.
- `qa-evidence`: 3 files:
  - `preview-verify/verify-preview.sh` (wrong **default URL**): replaced;
  - `preview-verify/README.md`: corrected;
  - `branding-final/sec-deploy.sh` line 34: **kept unchanged** as the record of what was run, and marked superseded.
  - All of this is recorded in `issue-10/URL-CORRECTION.md`.
- **Issue #10:** 6 comments (7391907745, 7392187773, 7392517720, 7393032119, 7393393278, 7393689517) were corrected in place, each with a visible correction note. In 7393689517 the note also says that the inline `sec-deploy.sh` now shows the corrected host, so it no longer matches its listed checksum; the executed file is preserved in `14dcd02`.

**Permanent fix** on the `staging/security-hardening-v1` branch, commit **`cc19e5e538d31ddb4e75d2820cd959fb253606ca`**. Tooling only: the served files are **byte-identical to the deployed `3740b23`** (build output compared), so **no redeploy**.
- **`scripts/preview-url.sh`** (new, read-only). It runs `firebase hosting:channel:list --project darts-scorer-staging --site darts-scorer-staging --json` with the staging quota project. It accepts the result only if:
  - there is exactly one channel with that id;
  - the channel name points to site `darts-scorer-staging` in project `darts-scorer-staging` (or its number);
  - the URL is `https://darts-scorer-staging--<channel>-<lower-case hash>.web.app`;
  - the channel has not expired.

  It prints only that URL; any failure exits 1 with a reason and prints nothing on stdout. It never "corrects" or guesses: it passes through exactly what Firebase reports.
- **`scripts/verify-preview.sh`** (moved here from `qa-evidence`, all existing checks kept):
  - **No default URL.** Use `--resolve [channel]` (calls `preview-url.sh`) or an explicit URL.
  - Explicit URLs must be the permanent site or a darts-scorer-staging preview URL; anything else exits 2 before any check.
  - **Preflight:** `/` must answer 200. A mistyped, expired or blocked host now stops with "Wrong, mistyped or expired preview URL? … --resolve" (exit 2) instead of 44 failures.
- **Tests:** `tests/staging/test_preview_tools.py`, **33/33**:
  - the resolver returns Firebase's exact URL and calls the right project, site, JSON and quota project;
  - it fails safely on 16 bad inputs: CLI error, non-JSON, error status, missing channel, duplicate channel, other site, other project, other-site host, other channel, http, extra host or path, upper-case hash, expired, invalid channel id, `live`, wrong quota project;
  - the verifier: usage error with no URL; 5 refused URLs; a mistyped host answering 404 stops with **0 FAIL lines**; `--resolve` success (all checks, 0 failures); `--resolve` failure; the test override is ignored outside tests; strict live-channel checks unchanged;
  - **a lint check that no preview-channel URL is hard-coded** anywhere in scripts, documentation or served files.
- **Also re-run:** staging helper 70/70 (including the CLI option checks); live permanent site `--headers-only` 0 failures. From my session the preview host is network-blocked, and the preflight now correctly stops with a clear message.
- **Checksums:** `preview-url.sh` `22b1b2c36fb6ff47…5c58`, `verify-preview.sh` `549cca1cb62d8807…f9b`, tests `b38b57f943cf611d…ed02`. Evidence: `qa-evidence` `6a175f11339c268b8dcbaff27fe299a30762c1c3`.

**Confirm in Cloud Shell (read-only; updates only your local checkout to the tooling commit; no deploy):**
```bash
cd ~/darts-security
test -z "$(git status --porcelain)" || { echo "STOP: working tree not clean"; false; } &&
[ "$(git rev-parse --abbrev-ref HEAD)" = staging/security-hardening-v1 ] || { echo "STOP: wrong branch"; false; } &&
git fetch origin staging/security-hardening-v1 &&
[ "$(git rev-parse FETCH_HEAD)" = cc19e5e538d31ddb4e75d2820cd959fb253606ca ] || { echo "STOP: unexpected commit"; false; } &&
git merge --ff-only cc19e5e538d31ddb4e75d2820cd959fb253606ca &&
bash scripts/preview-url.sh &&                                   # must print …security-v1-baol9ycz.web.app
bash scripts/verify-preview.sh --resolve &&                      # expect RESULT: 0 failure(s) + 4 NOTE
bash scripts/verify-preview.sh https://darts-scorer-staging.web.app --headers-only &&   # 0 failures + 1 NOTE
python3 tests/staging/test_preview_tools.py | tail -1            # TOTAL 33/33 PASS
```
The old `sec-prepare.sh` and `sec-deploy.sh` are pinned to `3740b23`, so they will now stop (HEAD differs). That is intended: future deploy scripts will use `preview-url.sh`.

## 3. Physical-device test plan (Phase A, transitional rules, preview only)
**Devices:**
- **T** = Tab S4 (scoreboard);
- **F** = Fold (Darts SEC app; cover and inner screens);
- **P** = a third phone (Chrome tab on the preview).

**Staging-only accounts:**
- **SA** (host), **SB** (guest), **SC** (spectator), **SD** (outsider), using `you+sec-a@…` style addresses;
- **PROD** = your production login, **used only for the isolation checks and never signed in to staging**.

Pass = every expected result holds. Note the device, time and anything odd. Any FAIL means stop and post it before continuing.

### A. Authentication and session
| # | Devices / accounts | Steps | Expected (pass criteria) |
|---|---|---|---|
| A1 | F · SA | Create an account in Darts SEC | Home screen; banner shows `darts-scorer-staging`; no errors |
| A2 | F · SA | Sign out, then sign in again | Signed in; name and settings kept |
| A3 | F · SA | Sign in with a wrong password | Refused with a message; stays on the sign-in form |
| A4 | F · SA | Close Darts SEC fully, reopen | Still signed in, with no sign-in prompt |
| A5 | T, P · SB, SC | Create accounts in Chrome at the resolved URL | Both reach home; banner red, build `039f04e` |
| A6 | P · Google | Optional: Google sign-in (channel domain must be in Authorized domains first) | Signs in; if the domain isn't authorised, the error is expected; record it |
| A7 | F · PROD | Try PROD's email and password in Darts SEC | **Refused** (separate account system); PROD is not created on staging |

### B. Environment isolation
| # | Devices | Steps | Expected |
|---|---|---|---|
| B1 | F | Open Darts, Darts STG, Darts SEC in turn | Production has no banner; STG yellow; SEC red. Each keeps its own login. |
| B2 | F | Darts SEC → host a game, note the code; in **production** Darts → Join with that code | Production says "No game found" (separate databases) |
| B3 | T | Finish a game in SEC and end the session | **No recap email** arrives |
| B4 | F | Production Darts → Players & Stats | No SEC games or accounts appear |
| B5 | F | Darts STG (permanent) → host and join an online game with a second device | Works under transitional rules (old format) |
| B6 | F | Darts SEC → Settings, change theme or keypad | Only SEC changes; Darts and Darts STG settings unchanged |

### C. Local gameplay (single device; repeat C1–C4 on F cover, F inner and T)
| # | Devices | Steps | Expected |
|---|---|---|---|
| C1 | T | 501, best of 3, darts-at-double and darts-used questions **on** | Correct scores; checkout question; leg and match end; stats |
| C2 | T | Tap-to-Set: X01 (type remaining, tap score), 0 LEFT, Count-Up, Halve-It EVEN/ODD, Catch 40, 121 Ladder | Each sets the right score; an impossible score is refused with a message |
| C3 | T | Cricket, 4 players, Metallic keypad, Fold cover screen | D, number and T easy to hit; a tap just above or below a button counts for that button only |
| C4 | T | Undo across a leg end and a set end; reload with a question open | Exact state restored; the question comes back after reload |
| C5 | T | Each remaining game once: Medley, Killer, Halve-It, Shanghai, Bob's 27, Count-Up, ATC, Doubles/Trebles ATC, JDC, Catch 40, 121 Ladder, Golf, Baseball, Hammer Cricket, Cut-Throat | Plays to the end; correct winner; no stuck screens |
| C6 | T | Teams 2 v 2 (501); bot game (Pub and Pro) | Partner order alternates; bot throws by itself; undo skips bot turns |
| C7 | T | Killer: eliminate a player, undo, eliminate again | Death animation both times (SKIP works); heart and skull icons correct |
| C8 | T | End match early → "save stats so far" | Recorded as "(not finished)"; careers count darts but not wins |
| C9 | T | Settings → Animations off; Android "Remove animations" | No animations; nothing blocked |
| C10 | F | A dark custom colour; largest text size | Every label readable; nothing cut off; no sideways scroll |

### D. Online gameplay (multiple devices: T scoreboard SA, F guest SB, P third)
| # | Steps | Expected |
|---|---|---|
| D1 | T hosts 501 (3 players); F joins by **typed code** with spaces or lower case → T allows → F claims seat 2 | Seat claimed; both screens identical |
| D2 | P joins with a **player link** pasted into the code box | Joins directly into the seat dialog, no host tap |
| D3 | Scores from T, F and P in turn; Tap-to-Set from F | Every device shows the same score within about 1 s |
| D4 | F checkout with F's "darts used" **on** while T's is **off** | F's answer used; leg ends on all devices |
| D5 | Undo from T; F undoes its own last turn; F tries to undo T's turn | First two work everywhere; the third is refused with a message |
| D6 | T: remove P; block P; P tries to rejoin | P is removed; a blocked P can't ask again |
| D7 | T: Make new links; P tries the old link | Old link refused; current members stay |
| D8 | T: close joining; a new device tries the code | "The host has closed joining" |
| D9 | Medley, best of 3, to the decider bull-off | Bull-off winner picks the game; all devices follow |
| D10 | Online Cricket with 3 players; online Killer | Marks, deaths and outs identical on every device |
| D11 | Rematch and "next game" from the host card | Everyone follows into the new game |
| D12 | End session | Each player's history saved; no email |

### E. Spectator
| # | Steps | Expected |
|---|---|---|
| E1 | P opens a **spectator link** (or "Ask to join" → Watch) | Watches straight away; banner red |
| E2 | P taps a seat or the keypad | Refused ("watching"); the keypad is locked |
| E3 | Scores on T | P updates within about 1 s |
| E4 | P reloads | Comes back to watching the same game |

### F. Camera (T scoreboard, a phone on a stand at a real board)
| # | Steps | Expected |
|---|---|---|
| F1 | T: Settings → Camera Scoring → Link; phone (**same account SA**) opens `camera.html` on the preview, links by code | Linked; the chip shows on T |
| F2 | Calibrate (4 taps); throw 3 darts; pull them out | The visit is detected and applied on T; the turn ends |
| F3 | Fix a misread dart on the phone | Corrected score on T |
| F4 | Camera on a **guest's** phone (SB, its own camera, while it's SB's turn) | Darts arrive as SB's moves; identical on all devices |
| F5 | Another account tries the camera code | "That scoreboard belongs to another account" |

### G. Offline and resilience
| # | Steps | Expected |
|---|---|---|
| G1 | T: Wi-Fi off, score 3 visits, Wi-Fi on | Bar shows "3 moves entered here are NOT saved online yet"; then "All moves are saved online"; others match, nothing doubled |
| G2 | F offline, scores 1 move, back online | "NOT saved yet", then sent once, then "All moves are saved online" |
| G3 | A whole leg on **mobile data** (F and P) | No stuck moves; note the timings (H1) |
| G4 | Close Darts SEC on T mid-leg → on F (account SA) join the code → **Take over** | F becomes the scoreboard; T becomes a viewer; undo goes back exactly one step |
| G5 | F leaves while offline | The app waits or asks; no moves lost |
| G6 | Reboot P mid-game → reopen → Rejoin | Seat kept; same state |
| G7 | Darts SEC opened with no network after one online visit | App shell opens (service worker); online play reports offline cleanly |
| G8 | Rotate F with a question open; fold and unfold | Question still shown; no layout loss |

### H. Performance (read the banner outside a game)
| # | Steps | Pass threshold |
|---|---|---|
| H1 | After an online leg on Wi-Fi | Board saves median **< 500 ms**; phone moves median **< 1,000 ms** |
| H2 | After a leg on mobile data | Board saves median **< 1,000 ms**; phone moves median **< 2,000 ms** |
| H3 | A long match (Cricket best of 7) | No slowdown; undo still instant; no "storage" warning |
| H4 | Cold start of Darts SEC on F | Home within about 3 s on Wi-Fi |

### I. Accessibility and UI
| # | Steps | Expected |
|---|---|---|
| I1 | TalkBack on F: home, setup, a 501 turn | Buttons and score messages are read sensibly |
| I2 | Read the score from the oche (about 2.4 m) on T, all 4 keypad styles | Score and targets readable |
| I3 | Android back button from Settings → category → reload → back | One back press leaves the app |

**Minimum set before Phase B:** A1–A5, A7, B1–B5, C1–C4, D1–D8, E1–E3, F1–F2, G1–G4, H1–H2. The rest can follow during Phase B.

## 4. Phase B prerequisites (all required, in order)
1. Section 3 minimum set passed (or failures accepted in writing here).
2. `bash scripts/staging-rules.sh status` prints **transitional**; the seal is OK.
3. `ls -la ~/stg-backup ~/stg-backup/quarantine` shows the two failed backups quarantined (not yet confirmed in this thread).
4. **Fresh** `bash scripts/staging-rules.sh backup-data` (the database changed during testing). `publish final` enforces this.
5. The emergency-restore procedure (`SECURITY-V1-RELEASE.md` §2) re-read; the console fallback is understood.
6. Accept that while the final rules are live, **Darts STG's online games are refused** (shared staging database) until `restore`.
7. **Explicit approval** here. Then: `publish final` → I rerun the automated suite (the LEGACY rows are expected to fail by design) → you repeat D1–D8, E1–E3 and G1–G4 → `restore` → check B5 again.

## 5. Release readiness
| Area | Status |
|---|---|
| Code and automated tests | ✅ All suites green; app unchanged since `039f04e` |
| Staging preview | ✅ `3740b23` deployed and verified (0 failures with the correct URL); branding verified on device |
| Deployment tooling | ✅ URL resolution and early-stop fixed (`cc19e5e`, 33/33); guarded fast-forward scripts proven |
| Phase A automated (transitional) | ✅ 92 passed, 0 failed |
| Phase A physical gameplay and security | ⏳ **Pending:** section 3 |
| Phase B (final rules) | ⏳ Not started; prerequisites in section 4 |
| Backups and rollback | ✅ Sealed original rules, guarded restore. ⚠ `emergency-restore` never run live (tested with a fake CLI). ⚠ Quarantine not yet confirmed |
| Production prerequisites | ❌ Production backup and rollback helper (weaknesses P1–P7) not built; production backup, the transitional → merge → 48 h → final plan, and a production-device smoke test are all still to come |
| **Overall** | **Not ready for production.** Ready to continue Phase A physical testing, then Phase B after approval. |

Waiting for review.


---
_Generated by [Claude Code](https://claude.ai/code)_
