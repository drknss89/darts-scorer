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

## 2. Staging (owner approved staging-only preview testing on 2026-12-03; run only the commit named on issue #10)
Staging is the separate project **darts-scorer-staging**. Nothing from production is used or touched.
Two things share that project: the **permanent staging site** https://darts-scorer-staging.web.app (the graphical
build, an older client) and this **preview channel**. Hosting is separate (the preview never replaces the permanent
site), but the **database and its rules are shared**: while the new rules are published, the permanent site's online
play may be refused (final rules refuse every pre-v2 game; transitional rules keep them working but retire `players`).
Its local play is unaffected (its unused `players` career code is never called). Step 8 (the normal Phase B rollback)
puts the **transitional** rules back, which is the intended state after Phase B; returning to the original rules is a
separate end-of-programme step (step 9) that needs its own approval.

All commands run in Cloud Shell from the staging branch. `scripts/staging-rules.sh` (a tested copy of
`tools/staging-rules.sh`):
- has the project **darts-scorer-staging** and the database instance **darts-scorer-staging-default-rtdb** fixed, and
  names both on every Firebase command;
- sets `GOOGLE_CLOUD_QUOTA_PROJECT=darts-scorer-staging` itself (Cloud Shell's default credentials have no quota
  project, which caused HTTP 403), and stops if that variable is already set to anything else;
- checks every Firebase CLI exit code, downloads into a hidden temporary file, validates the JSON, and only then
  renames it into place (a failure or Ctrl-C leaves no file that looks like a backup);
- keeps backups in `~/stg-backup` (folder 700, files 600, refused inside any git repository) and never prints their
  contents: only size, SHA-256 hashes, top-level key names and child counts;
- for rules: takes the rules backup itself (no copy-paste); the first one is kept as `staging-rules-original.json`,
  **sealed** (`.sha256` of its exact bytes) and never overwritten;
- **publish** requires, in this order: the sealed original intact (a safe file: regular, yours, 600, inside
  `~/stg-backup`); the newest usable database backup **IDENTICAL to the live database right now** (failed files are
  skipped and listed); the live rules in a known state (original / transitional / final); the typed project id; then,
  straight after you type, it checks the original and the live rules **again**, deploys, reads the rules back and
  requires an exact match;
- **rollback** is the **normal Phase B rollback**: final → transitional and nothing else. Same gates as publish
  (sealed original, data backup IDENTICAL to live, typed project id, re-check after typing); it only runs while the
  final rules are live, and the read-back must equal the transitional checksum pinned in
  `release/rules-content.sha256` (`90707bf9d0094906…`). `publish transitional` while final is live is refused and
  points to `rollback`, so there is one normal path. The rules files themselves must match their pinned checksums;
- **restore original** (end of the programme, separate approval) only runs from transitional/final and puts the
  sealed original back; plain `restore` without the word `original` does nothing. It refuses UNKNOWN live rules and
  says to use **emergency-restore**, which works from any state (e.g. a failed read-back after a publish), asks for the phrase
  `RESTORE ORIGINAL darts-scorer-staging`, saves the unknown live rules first (`incident-rules-….json`, 600), puts the
  sealed original back and confirms it on read-back;
- only one write runs at a time (lock on `~/stg-backup/.lock`); `status` shows which rules are live. `status`,
  `verify-data` and `verify-rules` are read-only: they never create, change or chmod anything in `~/stg-backup`
  (their temporary downloads go to a private folder under `$TMPDIR`); a backup folder that isn't 700 is refused, not
  fixed;
- `scripts/sec-backup-check.sh` checks the backup folder without any Firebase call and without changing anything:
  folder 700 and files 600 (hidden ones such as `.lock` included), the original present, valid and **already**
  sealed with a matching seal (it never creates a seal), no leftovers, the lock not held, the two failed backups in
  quarantine and not selectable, every selectable backup valid;
- `quarantine <file>` moves a bad backup into `~/stg-backup/quarantine/` as `<name>.quarantined-<time>` (600, folder
  700). Nothing is deleted; quarantined files are never selected (wrong folder and wrong name), and nothing outside
  `~/stg-backup` or the original itself can be quarantined.

1. **Candidate and identity (read-only).**
   ```bash
   cd ~/darts-scorer && git fetch origin && git checkout staging/security-hardening-v1 && git pull --ff-only
   git log -1 --format=%H                   # must equal the staging commit on issue #10
   sha256sum scripts/staging-rules.sh       # must equal the checksum on issue #10
   bash scripts/staging-rules.sh check      # project + database instance confirmed; hosting channels ('live' noted)
   ```
2. **Quarantine the two failed backups from the first attempt (no deletion).**
   ```bash
   bash scripts/staging-rules.sh quarantine ~/stg-backup/staging-data-20261203-184302.json
   bash scripts/staging-rules.sh quarantine ~/stg-backup/staging-data-20261203-184325.json
   ls -la ~/stg-backup ~/stg-backup/quarantine   # drwx------ folders; -rw------- files; the two now end .quarantined-<time>
   ```
3. **Seal and verify (read-only apart from the seal file).**
   ```bash
   bash scripts/staging-rules.sh backup-rules        # live rules match the original -> "now sealed" (or "seal OK")
   bash scripts/staging-rules.sh verify-rules ~/stg-backup/staging-rules-original.json   # IDENTICAL
   bash scripts/staging-rules.sh status              # Live rules …: original
   bash scripts/staging-rules.sh backup-data         # fresh validated database copy
   ```
   `verify-*` print IDENTICAL or which top-level keys differ, never values. If the database changes between steps
   (someone signs in or plays), `publish` asks for a fresh `backup-data`; that is expected, not an error.
4. **Build and preview.**
   ```bash
   bash scripts/build-staging.sh            # safety checks; compare every SHA-256 with issue #10
   GOOGLE_CLOUD_QUOTA_PROJECT=darts-scorer-staging firebase hosting:channel:deploy security-v1 --project darts-scorer-staging --expires 14d
   GOOGLE_CLOUD_QUOTA_PROJECT=darts-scorer-staging firebase hosting:channel:list --project darts-scorer-staging   # 'live' unchanged
   ```
   For Google sign-in on the preview URL: Authentication → Settings → Authorized domains → add the channel domain
   (`darts-scorer-staging--security-v1-….web.app`). Email/password sign-in works without it.
   Get the exact host with `bash scripts/preview-url.sh` (never retype it: the hash is easy to misread).
5. **Accounts.** Use only disposable staging accounts (e.g. `yourname+stg1@…`, `+stg2`, `+stg3`, plus one Google
   account if testing Google sign-in). No production passwords. Accounts are left in place (no deletion).
6. **Phase A – transitional rules.**
   ```bash
   bash scripts/staging-rules.sh backup-data && bash scripts/staging-rules.sh publish transitional   # type the project id
   ```
   Then run §3 (all rows). Also on the permanent site: open it, host + join one online game (expected to still work).
7. **Phase B – final rules.**
   ```bash
   bash scripts/staging-rules.sh backup-data && bash scripts/staging-rules.sh publish final
   ```
   Then repeat §3 "Online" and "Bad connections". Expected: the preview works the same; the permanent site's online
   games are refused (by design).
8. **Phase B rollback (normal; back to transitional).**
   ```bash
   bash scripts/staging-rules.sh backup-data && bash scripts/staging-rules.sh rollback   # type the project id
   bash scripts/staging-rules.sh status             # transitional
   ```
   `rollback` prints the full transitional checksum it confirmed on read-back (`90707bf9d0094906…`). Then open the
   permanent site and host one online game with a second device (B5): it must work again.
9. **Original rules (end of the staging programme; separate approval only).**
   ```bash
   bash scripts/staging-rules.sh restore original   # original rules back, confirmed on read-back
   bash scripts/staging-rules.sh status             # original
   bash scripts/staging-rules.sh verify-rules ~/stg-backup/staging-rules-original.json   # IDENTICAL
   ```
   The preview channel expires by itself after 14 days. The data backups stay private in `~/stg-backup/`; restoring
   data is only done with a plan agreed on #10.

**Emergency rollback (confirmed procedure; emergencies only, it returns to the ORIGINAL rules, not to
transitional).** Use it if `publish`/`rollback`/`restore` reports "do NOT match" (failed
post-publication check), "deploy failed; live rules are now: unknown", or `status` says UNKNOWN:
```bash
bash scripts/staging-rules.sh status
bash scripts/staging-rules.sh emergency-restore   # type: RESTORE ORIGINAL darts-scorer-staging
bash scripts/staging-rules.sh status              # must say: original
```
If the CLI itself can't reach the database (emergency-restore stops before typing): Firebase console →
darts-scorer-staging → Realtime Database → Rules → replace everything with the text of
`~/stg-backup/staging-rules-original.json` (open it in the Cloud Shell editor; don't paste it anywhere else) →
Publish; then run `status` when the CLI works again. Post only the time and the `incident-rules-…` file name on #10.

If anything stops with `ABORT:`, nothing after that point was changed; post the message (it never contains data) on #10.

**Remaining race windows (documented, not closable from here):** the Realtime Database has no "only if unchanged"
option for rules, so a change made by someone else in the few seconds between the post-confirmation re-check and the
deploy can't be blocked; the read-back after every write detects it and points to emergency-restore. The lock only
covers this tool in this Cloud Shell; console edits or other machines are caught by the re-check and read-back.

**Live checks to record on #10 (both phases):**
- *Latency*: the banner (outside games) shows "board saves N ms · phone moves N ms" (median of the last 60). Note
  them after an online leg on Wi-Fi and after one on mobile data. Guide: saves < 500 ms, phone moves < 1,000 ms on
  Wi-Fi, < 2,000 ms on mobile data. Also note any "Saving…/NOT saved yet" bar that stays more than a few seconds.
- *Data isolation*: the banner says project **darts-scorer-staging** on every device; a production password doesn't
  sign in on staging (separate accounts); no recap email arrives; staging games and history appear only in the staging
  app. (Optional, normal app use only: a staging game code typed into the production app says "No game found".)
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
- [ ] Paste the code with spaces/lower case (e.g. " ab12 ") and paste a whole player link into the code box: both join.
- [ ] Each phone claims its side; scores from phones appear on the scoreboard within ~1 s; the turn passes correctly.
- [ ] Phone with darts-at-double on, scoreboard with it off (and the reverse): the phone's answer is used.
- [ ] Undo on the scoreboard; a phone asks to undo its own last turn.
- [ ] Remove a player; block; make new links (old link refused); close joining.
- [ ] Medley with a bull-off decider; Cricket; a team game is refused online as before.
- [ ] Catch 40 with the camera on a guest phone: a 2-dart finish scores 3 points; a bust is recorded as a bust.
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
- [ ] Cricket with 4 players on the Fold cover screen: D / number / T are easy to hit; tapping just above or below a button still counts for it, never for the row next to it.
- [ ] Settings → a category → reload (pull down) → back: one back press leaves the app (Android back / TWA).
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
   **Production backup and rollback weaknesses (for a separately approved future correction; production untouched):**
   - P1. Data backup is a console *Export JSON* download: no check that it completed, is valid JSON, or matches the
     live database; it lands on a phone/PC download folder with no permission control.
   - P2. The rules backup is a manual copy-paste: no proof it equals what was live, no seal, easy to truncate.
   - P3. Rules are published by console paste: no typed project check, no known-state check before, no read-back after.
   - P4. Rollback is "paste the saved text back": same issues, and no emergency path for an unknown live state.
   - P5. No lock or re-check: two people (or two tabs) can publish at once; nothing detects a change between check and
     publish.
   - P6. `rules/previous/production.observed.json` was observed by hand on 2026-12-03 and may be stale.
   - P7. No fresh data verification is required before a rules change.
   Proposed fix (needs approval): a production copy of `tools/staging-rules.sh` with project `darts-scorer-c9db4` /
   instance `darts-scorer-c9db4-default-rtdb` fixed, run only from Cloud Shell, same tests; first use read-only
   (`check`, `backup-data`, `backup-rules`, `verify-*`, `status`), and writes only after a separate approval.
   Until then: keep the export and the rules copy side by side, check neither is empty or cut off, and don't proceed
   if either is doubtful.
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
