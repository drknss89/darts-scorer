# Security Hardening V1: release, staging, device testing, backup, rollback and transition plan

Status: **candidate only.** Nothing in this document has been done on staging or production. Every step marked
🔒 needs the owner's explicit approval on issue #10 first. No live database access, deployment, rules publication,
production merge, deletion or billing change is authorised by this document.

Branches
| Branch | What | Never |
|---|---|---|
| `security-hardening-v1` | the tested release candidate (Phases 1–6) | merged without approval |
| `staging/security-hardening-v1` | the candidate + staging overlay (`tools/make_staging.py`): staging Firebase, email off, STAGING banner/icons | merged into `main` |
| `main` (`0d1af8f…` at the time of testing) | production | changed without approval |
| `qa-evidence` → `issue-10/phase6/` | test logs, results JSON, audit screenshots | — |

## 1. What changes for players
- Online games: the host's scoreboard is the only device that writes the score; phones send moves to it. Invitation links (player / spectator), join requests, remove/block, new links, close joining.
- Undo and pending questions (darts at double, darts used) survive reloads, reconnects and scoreboard takeover.
- Finished turns are sent once in blocks; long matches stay small online and on the device (IndexedDB blocks).
- A connection bar says exactly how many moves are **not saved online yet**; "All moves are saved online" when they are.
- Safe leave, missing-history recovery (from the device's own blocks), storage full / nearly full warnings.
- Contrast now meets WCAG AA in every preset and in custom colours; screen-reader names fixed.
- Local games, scoring rules, stats, history, animations, keypads and Tap-to-Set behave as before.

## 2. Staging (proposed steps, 🔒 each)
Staging is the separate project **darts-scorer-staging**. Nothing from production is used.

1. 🔒 **Rules (staging only).** Console → darts-scorer-staging → Realtime Database → Rules. Copy the current text
   into a private note (it should match `rules/previous/staging.observed.json`). Paste
   `rules/database.rules.transitional.json` → Publish.
2. 🔒 **Hosting (preview channel, so the earlier staging build stays untouched).** Cloud Shell:
   ```bash
   cd ~/darts-scorer && git fetch origin && git checkout staging/security-hardening-v1 && git pull --ff-only
   git log -1 --format=%H          # must equal the staging commit on issue #10
   bash scripts/build-staging.sh   # safety checks; compare the SHA-256 list with issue #10
   firebase hosting:channel:deploy security-v1 --project darts-scorer-staging --expires 14d
   ```
   If sign-in says the domain isn't authorised: Authentication → Settings → Authorized domains → add the channel domain.
3. Run the device checklist (§3) against the channel URL. Record results on issue #10.
4. 🔒 Optional: switch staging to `rules/database.rules.final.json` and repeat the online rows of §3 (old builds must then be refused cleanly).
5. Rollback of staging: paste the saved rules back; `firebase hosting:channel:delete security-v1 --project darts-scorer-staging`.

## 3. Physical-device checklist
Devices: Galaxy Z Fold (cover screen and unfolded), Galaxy Tab S4 (wall scoreboard), one more phone if available
(any Android/iPhone), the Android app (TWA) where noted. Tick each; write the device and anything odd.

**Install and start**
- [ ] Channel URL opens on each device; amber STAGING banner shows; play screen shows only the thin striped stripe.
- [ ] Add to home screen: installs as "Darts STG" next to (not over) the production app; opens offline after one visit.
- [ ] Sign in (email and Google) on every device. Sign out → sign in again keeps settings and history.

**Local play (Tab S4, then Fold)**
- [ ] 501 (with darts-at-double / darts-used questions on and off), Cricket, Medley, Killer, Halve-It, Shanghai, Bob's 27, Count-Up, ATC/Doubles/Trebles, JDC, Catch 40, 121 Ladder, Golf, Baseball, Hammer Cricket, Cut-Throat.
- [ ] Teams (2 v 2): partner order and per-partner stats. Bot (Pub and Pro).
- [ ] Tap-to-Set: remaining score on X01; new total on Count-Up and Halve-It EVEN/ODD; Catch 40 / 121 Ladder; 0 LEFT checkout.
- [ ] Undo across a leg and a set; reload mid-question (the question comes back).
- [ ] End match → save stats so far; history and Records show it; Killer heart/skull/deaths and Halve-It animation play.

**Online (Tab S4 hosts, Fold and third phone join)**
- [ ] Host a game; join by code (request → host accepts), by player link and by spectator link (spectator can't score).
- [ ] Each phone claims its side; scores from phones appear on the scoreboard within ~1 s; the turn passes correctly.
- [ ] Phone with darts-at-double on, scoreboard with it off (and the reverse): the phone's answer is used.
- [ ] Undo on the scoreboard; a phone asks to undo its own last turn.
- [ ] Remove a player; block; make new links (old link refused); close joining.
- [ ] Medley with a bull-off decider; Cricket; a team game is refused online as before.
- [ ] Camera scoring linked to the scoreboard; and the camera on a **phone that is a guest** (darts arrive as that phone's moves).

**Bad connections**
- [ ] Turn the scoreboard's Wi-Fi off for 1 minute while scoring 3 visits: the bar says "3 moves entered here are NOT saved online yet"; back on → "All moves are saved online", phones match.
- [ ] Same on a phone: its moves show as NOT saved yet; they arrive once when it's back; nothing doubled.
- [ ] Mobile data only (no Wi-Fi) on a phone for a whole leg.
- [ ] Close the scoreboard app mid-leg; take over on the Fold ("Take over scoreboard"); undo goes back exactly one step; the old tablet becomes a viewer.
- [ ] Leave an online game while offline: the app waits/asks instead of losing moves.
- [ ] Reboot a phone mid-game and rejoin from the home screen card.

**Screens and accessibility**
- [ ] Fold cover screen (narrow), unfolded, and rotating while a question is open: nothing cut off, no sideways scrolling.
- [ ] Text size largest; TalkBack reads the score buttons and connection messages.
- [ ] Android "Remove animations": no Killer death / Halve-It animation, nothing blocked.
- [ ] A dark custom colour (e.g. dark blue highlight on black): every label readable.
- [ ] Every preset theme × keypad style on the Tab S4 from the oche (2.4 m).

**Data**
- [ ] Recap email does **not** send on staging (email is off by design).
- [ ] After play, Records/careers include the staging games; nothing appears in production.

## 4. Production backup and migration (🔒 owner only, before any production change)
1. **Backup.** Firebase console → darts-scorer-c9db4 → Realtime Database → Data → ⋮ → *Export JSON*. Save it privately
   (it holds names, emails and history: never upload it to GitHub or a chat). Note the file size and date.
2. **Copy the current rules** text privately; compare with `rules/previous/production.observed.json`.
3. **Devices:** nothing to back up. Local games now save under `dartsScorer.v3` (settings stay in `dartsScorer.v2`);
   an older app version still opens normally and keeps its settings (tested both ways, §6).
4. **Migration of data: none needed.**
   - `users/{uid}` (name, guests, history) is unchanged and readable by the new app; careers are rebuilt from history as before.
   - Old online games (`games/{CODE}` without `meta`) keep working for old app versions under the transitional rules.
     The new app won't join them ("That game was started on an older version…"); they just finish on the old version.
   - New online games use the v2 layout and are only reachable by the new app.
5. **Order** (each 🔒):
   1. Publish `rules/database.rules.transitional.json` on production. (The current app keeps working: compat suite.)
   2. Merge `security-hardening-v1` into `main` (GitHub Pages updates the site and the Android app on next open).
   3. Transition window ≥ 48 h (§5).
   4. Publish `rules/database.rules.final.json` only when §5's exit criteria are met.

## 5. Minimum 48-hour transition and adoption check
Starts when the new app is live under the transitional rules. Day 0 = merge.

| When | Check (owner, console read-only views; no deletion) | Pass |
|---|---|---|
| +1 h | Open the site on Tab S4 and Fold; pull-to-refresh; Settings shows the new contrast; host + join one game | works, bar reads "All moves are saved online" |
| +1 h | Realtime Database → Data → `games`: new games have `meta`, `state/rev` | yes |
| +24 h | Usage tab: bandwidth and storage vs the week before | not higher |
| +24 h | `games` started in the last day **without** `meta` (old app still open somewhere) | note how many; ask players to reopen the app |
| +48 h | Two full home sessions played on the new app (at least one online, one with a phone guest) | no lost or doubled scores |
| +48 h | Dry-run cleanup report (`tools/cleanup_dryrun.py` on an export) | report only, nothing deleted |
| exit | No legacy game started in the last 24 h; every regular device has opened the new app; no open issue on #10 | → 🔒 final rules |

If any check fails: stay on transitional rules (safe), report on #10, fix forward or roll back (§6). The window may be
extended freely; it may not be shortened without approval.

## 6. Rollback
| Situation | Do (🔒) | Effect |
|---|---|---|
| Bug in the new app | Revert the merge on `main` (or reset `main` to `0d1af8f…`) | Old app back on next open. Local settings kept; a local game in progress on the new app is not shown by the old one and comes back if the new app is restored. Online v2 games can't continue on the old app. |
| Problem after final rules | Re-publish the transitional rules | Legacy games allowed again; v2 unaffected |
| Need everything as before | Paste the saved production rules, then revert `main` | Exactly today's behaviour. The new app also works under today's rules (tested), so the order is not critical. |
| Data damaged | Do **not** import over live data without a plan on #10; restore single users/games from the export | — |
Backup branches already on GitHub: `backup/pre-tap-to-set` and earlier ones stay untouched.

## 7. Deferred / not included
- Full downloadable recaps (recaps are shortened with a note when very long).
- Cleanup of old games stays a dry-run report; no deletion tool.
- Teams online, bot online: unchanged (local only).
