# Release History

Historical reconciliation pending.

Existing release records remain in CLAUDE.md,
GitHub pull requests, evidence branches and deployment records.

## Current development checkpoint

Small-screen V1.12 R4:
Local candidate only. Not recorded as deployed.

R5:
Not implemented.

## Required release entry

- Release date and feature version.
- Owner approval reference.
- Target environment.
- Tested commit and deployed commit.
- Source or served-file checksum verification.
- Test and physical-device results.
- Deployment verification.
- Known limitations.
- Recovery branch and rollback procedure.

A merged pull request alone does not establish that a
deployment was successful or independently verified.

## Historical release reconciliation — 2026-12-10

Detailed historical register:
[Feature milestones](history/FEATURE-MILESTONES.md).

| Feature | Production merge | Tested reference |
|---|---|---|
| Interface redesign | a7adb2e | bb0b60a |
| Killer Danger Heart V2 | 87afa92 | bd782d0 |
| Keypad V4 | 1503d49 | 416672c |
| Beta Labels V3 | cd2baab | 82bde9d |
| Tap-to-Set V4 | 6201a56 | d3ed7f1 |
| Scoreboard alignment | 49b5872 | 510f392 |
| Player Retention V4 | 70215c3 | See PR #22 |

Scoreboard alignment has historical Tab S4 acceptance
and a documented successful Pages run.

Other historical merges retain their original testing
limitations. Current deployed source verification is
not inferred from branch heads.

No formal Git release tags existed at the audit checkpoint.
User-facing release versioning remains a roadmap item.

## 2026-12-12 — SECURITY environment: security closeout combined release (PR #28)

| Field | Value |
|---|---|
| Owner approval | Owner merged PR #28 at 02:39:57 UTC after preflight P1–P5 passed (#27) |
| Merge commit | `1f2632e`; tree identical to the reviewed candidate `a48d654` |
| Contents | Scoreboard alignment parity (CR-02); Phase 2 test fix and controls; SEC-04; SECURITY banner V5 (PR #24, closed as merged) |
| Deployment | SEC hosting deploy run `48920543255`: success; in-workflow served check passed |
| Served verification | Claude 11/11 at 02:41 UTC; `index.html` `edd62afc…` |
| Rules | Unchanged (final, `f10c7e3a…`) |
| Physical acceptance | Pending |
| Rollback | Revert `1f2632e`, or Hosting release rollback |
| Unaffected | LIVE and STAGING |
