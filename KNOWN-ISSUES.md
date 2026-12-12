# Known Issues

## Confirmed — Animation lifecycle

Evidence: Step 9D.2J.5B.

- Maximum animation survives undo.
- Maximum animation survives a new match.
- Winner animation survives undo.
- Game Shot animation survives the next leg.
- Active and queued effects survive a new match.

All five reproduced in the representative 320x568,
three-player Classic configuration.

Normal scoring and layout remained functional afterward.
Natural engine cleanup eventually completed.

## Visual findings — Correction or investigation pending

- Incomplete multiplayer scoreboard rows are left aligned.
- Crowded portrait history may show a partially clipped row.
- Classic compact statistics labeling needs review.
- WINNER title clipping on narrow portrait screens.
- Introductory animation text contrast needs review.
- Long inactive player names may truncate.

## Evidence limitations

Some screenshots were captured while effects were active.
Clean screenshot regeneration is required.

Earlier animation checks established candidate dispatch and
promise completion, not complete visual playback correctness.

Abandonment, settings changes, asynchronous race conditions
and peak animation title containment require further testing.

No R5 correction is marked complete.

## R5.06-F verification update

The five previously reproduced stale achievement animation
defects now pass targeted cancellation tests.

Status: corrected in representative browser testing.
Full acceptance remains pending.

Additional verification:
- Abandonment and preference changes.
- Asynchronous loading races.
- Online match replacement and remote undo.
- Halve-It score visibility and input cleanup.
- Killer Reaper compatibility.
- Independent settings previews and sound cancellation.
- Full regression and visual acceptance.

## R5.06-G.2 verification update

The five original stale achievement animation
defects now pass all 48 tested configurations.

Status: corrected across the tested local
multiplayer small-screen matrix.

Broader lifecycle and animation compatibility
acceptance remains pending.

## R5.06-G.3B — Individual animation cancellation

Status: confirmed, correction approved.

Disabling an individual active animation does not
immediately stop playback.

Reproduced with Maximum in two configurations.
Future disabled effects remain suppressed.

Correction requirements:
- Cancel matching active effect.
- Remove matching queued effects.
- Preserve unrelated active and queued effects.
- Prevent obsolete delayed requests after disable/re-enable.
- Preserve global cancellation behavior.

Mixed queues and delayed individual preference
changes require additional verification.

Halve-It cancellation remains a separate G.5 task.

## R5.06-G.3C.4 — Individual cancellation correction

Status: correction verified in original diagnostic cases.

Independent engine: 102/102.
Application regression: 96/96.

Both original individual active Maximum cancellation
failures now pass.

Expanded application preference-race and mixed-queue
verification remains pending before final acceptance.

Halve-It cancellation, Killer compatibility, online
lifecycle and preview isolation remain separate tasks.

## R5.06-G.3C.5 selective cancellation verification

No new defects identified in the 178-assertion suite.

Original individual Maximum cancellation failures
remain corrected in both representative configurations.

Expanded 48-configuration verification pending.
Online lifecycle, Halve-It, Killer, preview isolation,
sound and full regression remain separate tasks.

## R5.06-G.3D expanded verification

Selective cancellation correction passed all 4272
assertions across 48 small-screen configurations.

No new functional failures identified in this suite.

Larger-display compatibility is not established by
these results.

Outstanding acceptance:
- Online multiplayer lifecycle.
- Halve-It cancellation.
- Killer compatibility.
- Preview isolation and sound.
- Full functional regression.
- All-display compatibility.
- Physical-device testing.
- Visual acceptance.

Permissive local emulator rules are not security
acceptance. Security remains a separate workstream.

## R5.06-G.3 closure

Local animation lifecycle and selective preference
cancellation corrections accepted for tested scope.

The two historical individual Maximum cancellation
failures are corrected and remain documented.

Pending release acceptance:
- G.4 online multiplayer lifecycle.
- G.5 Halve-It cancellation.
- G.6 Killer compatibility.
- G.7 preview isolation and sound.
- G.8 full functional regression.
- G.9 all-display compatibility.
- G.10 physical-device acceptance.
- Outstanding visual inspection.
- Independent security acceptance.

G.3 closure does not authorize deployment.

## G.4 online lifecycle audit observations

The following are unconfirmed potential issues:

- G4-01: Older remote revisions may be accepted.
- G4-02: Concurrent client writes may conflict.
- G4-03: Reconnection may replay missed achievements.
- G4-04: Session termination may delay cancellation.

Reproduce through controlled runtime diagnostics before
implementing corrections.

Coordinate any synchronization protocol or security
changes with the security workstream.

Do not assume that rejecting older revisions alone
resolves concurrent writes.


### G.4B.2 harness blockers

- H-G4-01: Configuration declaration parsing. Corrected in R1.
- H-G4-02: Host initialization timeout. Root cause unresolved.
- H-G4-03: Incorrect relative rules path. R2.1 uses repository root.

These are harness blockers, not confirmed application defects.

### H-G4-04 — Test protocol incompatibility

The legacy small-screen candidate is being exercised against
the newer hardened database rules. Source-level incompatibility
is established, but the exact runtime failure remains unverified.

Do not weaken deployed rules or modify the security branch.

## Online test protocol incompatibility — confirmed

The legacy graphical candidate cannot establish an online
match using the tested final security rules. Runtime evidence
confirms database connectivity and a denied game-code lookup.

The application displays a generic connection notification
for this authorization failure.

This is a confirmed test-environment incompatibility.
It is not evidence of a new graphical regression.

Legacy functional testing will use the committed historical
staging rules in a disposable local emulator namespace.
Integrated security and functional acceptance remains required.

## Multiplayer test harness initialization

R3 initialization failure: resolved in R3.1.

The correction affected only the isolated test harness.
No new application defect was established by this failure.

Previously identified online lifecycle concerns remain
subject to targeted runtime testing.

## R5.06-G.4B.3 — Remaining verification

The tested normal scoring, turn ownership, spectator
scoring restrictions and authorized undo behavior passed.

Online animation lifecycle behavior remains unverified
because animations were disabled for this functional run.

Remote undo cancellation, reconnect behavior, stale
animation suppression, match transitions and session
termination remain scheduled for diagnostic testing.

Screenshot integrity has been established; visual
acceptance remains pending.

No new application defect was established by this run.

## 2026-12-11 — Added by Claude's independent synchronization review (read-only)
Details and evidence are in SYNCHRONIZATION-AUDIT.md, "Independent review — Claude".

**High:**
- **CR-05 (existing):** production database access-control exposure, previously recorded in #9/#10. It persists until SEC-05 production rollout. Details intentionally not repeated in this public file.
- **CR-02:** SECURITY (`70d54a2`) lacks Scoreboard Alignment and Automatic Scrolling, which LIVE has. A SECURITY→LIVE release without a port would regress LIVE.
- **CR-03:** a textual merge of the graphical branch into SECURITY silently brings in the staging Firebase config and disables email. Never merge wholesale.
- **CR-04:** the legacy-protocol online lifecycle concerns G4-01/G4-02 concern code that SECURITY replaces. Re-verify them on the hardened protocol rather than correcting the legacy paths.

**Medium:**
- **CR-08:** STAGING database rules state is undocumented; the last recorded state is transitional (2026-12-03).
- **CR-11:** the SECURITY Phase 2 suite's stale-revision assertions report "`stateDoc is not defined`" (four known false positives), so that check is not exercised. Also: the installed SECURITY app uses the production name and icons.
- **CR-11:** PR #24 tablet keypad clipping (B1) and the baseline 360×640 keypad clipping on SECURITY.

**Low:**
- STAGING root `/` served with `max-age=3600` (finding F7) is still live on 2026-12-11; SECURITY's configuration fixes it.
- After a wrong password, the email field is cleared (F8, pre-existing in production).

## 2026-12-11 — Owner decisions CR-01 and CR-04 (18:26 Eastern)
Owner explicitly reaffirmed Option S, security-first release, and approved pausing new legacy-protocol diagnostics, preserving evidence and re-verifying on the hardened protocol. This resolves the decision holds in the Claude review and ChatGPT response (CR-01/04); it does not authorize production deployment or application changes by itself. Preserve existing production feature parity, original P1–P6 rollout, minimum 48-hour transition subject to adoption verification, and approved rollback order. G.4C.5-D deferred on legacy protocol; G4-01/02 remain open for hardened verification. Preserve all R5 evidence and recovery checkpoints; coordinate non-deploying publication with owner when laptop available. Protocol-independent work may resume within existing approved scope after dependency/checkpoint review. Controlled integration and security release require their separate acceptance and authorization gates. Claude leads security closeout; ChatGPT coordinates graphical work and R5 preservation. No application, rules, configuration, workflow or deployment changes made by this documentation entry.

## 2026-12-11 — Owner approval of single PR28 route and SECURITY-only exception
Owner directly stated in ChatGPT: “I approve the single PR #28 route and explicitly accept the expanded small-phone clipping limitation for SECURITY only. Clear the candidate subject to acceptance preflight. Preserve the permanent UI-02/V1.12 correction. No production deployment or infrastructure activation authorized.” Exact time of owner message not exposed; date recorded, no fabricated timestamp. PR28 head a48d65475bc558e6e3f5d91cd2704ea1756bcead and base 70d54a20bc8ba0267253432f80b3b42462078dbf independently rechecked, open, ready, mergeable. Prior clipping hold resolved for SECURITY only (320x568 three-player 501, 20 vs 15 clipped buttons); permanent UI-02/V1.12 fix retained, no production exception. Conditional source clearance, owner merge only after acceptance preflight and no concurrent operations confirmation. Fresh served verification and physical acceptance after SECURITY deployment; production P1–P6 and >=48h adoption unchanged. No application changes, merge, deployment or activation by ChatGPT.
