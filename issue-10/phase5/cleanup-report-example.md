# Darts Scorer cleanup report (DRY RUN: nothing was deleted)

Generated 2026-12-03T00:00:00+00:00. Policy: active/recent 14 days, ended 30 days, abandoned 60 days.
Backup provided: NO: nothing may be deleted without a verified backup.
Never touched: 3 user profiles with their history; the legacy `players` data.

| Status | Games |
|---|---|
| BLOCKED_UNVERIFIED | 4 |
| ELIGIBLE_NEEDS_BACKUP | 3 |
| PROTECTED_ACTIVE | 3 |
| PROTECTED_LEGACY | 1 |
| PROTECTED_RECENT | 1 |
| PROTECTED_RECENT_END | 1 |

| Game | Status | Last activity (days) | Ended (days) | Finished games | Blocks | Size | Reason |
|---|---|---|---|---|---|---|---|
| ABNE | ELIGIBLE_NEEDS_BACKUP | 70.0 | None | 0 | 0 | 189 B | abandoned: no activity for 70.0 days and no finished games; no verified backup of this game |
| ABNR | BLOCKED_UNVERIFIED | 70.0 | None | 1 | 0 | 347 B | never ended but holds 1 finished game(s) whose stats were never delivered: the owner should end the session first |
| ACTV | PROTECTED_ACTIVE | 80.0 | None | 0 | 0 | 240 B | a scoreboard is connected |
| ENDE | ELIGIBLE_NEEDS_BACKUP | 40.0 | 40.0 | 0 | 0 | 223 B | ended 40.0 days ago; every linked participant's history verified; no verified backup of this game |
| ENDF | BLOCKED_UNVERIFIED | 40.0 | 40.0 | 2 | 0 | 507 B | participant history not verified: u:U1: history has 1 of 2 games |
| ENDM | BLOCKED_UNVERIFIED | 40.0 | 40.0 | 1 | 0 | 369 B | participant history not verified: u:U2: no history for session ENDM-1792713600000 |
| ENDR | PROTECTED_RECENT_END | 10.0 | 10.0 | 1 | 0 | 369 B | ended 10.0 days ago (eligible after 30) |
| ENDV | ELIGIBLE_NEEDS_BACKUP | 40.0 | 40.0 | 2 | 0 | 562 B | ended 40.0 days ago; every linked participant's history verified; no verified backup of this game |
| LEGA | PROTECTED_LEGACY | 500.0 | None | 0 | 0 | 137 B | made by an older app version (no meta): kept until the migration decision |
| MIDL | PROTECTED_RECENT | 30.0 | None | 0 | 0 | 189 B | not ended, last activity 30.0 days ago (abandoned after 60) |
| OLDX | BLOCKED_UNVERIFIED | 800.0 | 800.0 | 1 | 0 | 369 B | participant history not verified: u:U3: no history for session OLDX-1727049600000 |
| RECN | PROTECTED_ACTIVE | 3.0 | None | 0 | 0 | 189 B | activity in the last 14 days |
| WAIT | PROTECTED_ACTIVE | 70.0 | None | 0 | 0 | 219 B | moves or join requests still waiting |

Would free if approved: 0 B (games marked WOULD_BE_ELIGIBLE only).
This tool has no delete function. Removal needs the owner's approval, a verified backup and a separate, reviewed step.