# Historical feature milestones

Reconciled: 2026-12-10.
Source: DOC-03B.1 repository history audit.

Commit references establish repository history.
Merge status does not independently establish deployment.
Historical testing limitations are retained.

## November 5-10: Project foundation

- edc2b25: Initial repository commit, November 5.
- Initial application uploads continued through November 10.
- 25a9346: Application architecture notes.
- 14d58b9: Live-video plan parked.

## November 11: Gameplay and settings

- 3fea3b1: First-throw selection.
- a31f25c: Rematch and online next-game starter selection.
- 2de862f: Responsive tablet gameplay.
- c55c4ce: Current-target banners.
- c980f57: Cricket marks and explicit end-turn controls.
- 30734bb: Closed Cricket target presentation.
- 7b43dad: Calculator keypad.
- eb79c0d: Galaxy Tab S4 layout polish.
- 99b2206: Preset and custom color schemes.
- 4450831: Expanded gameplay settings.
- 3f7f7e8: Caller voice options.
- 963a52c: Narrow multiplayer Cricket layout.
- 4c147b1: Team gameplay and statistics.
- 1844e2d: Unfinished-match handling.
- 4a4092e: Three-page match setup.

These commits are present in main history.
Individual deployment verification is not established here.

## November 12: Practice and camera beta

- b2e8200: 121 Ladder and Catch 40.
- 7599336: Ladder progression and ending rules.
- 19a1ac2: Shared multiplayer ladder.
- 21e1e44: Shared ladder retained on rematch.
- 79a95ca: Camera auto-scoring beta.
- 251561a: Camera test evidence export.

Camera scoring remains a beta feature.

## November 14: Killer and service worker

- 2b3891b: Reaper animation test page.
- 7c84725: Reaper release commit.
- d3c2ae3 and b0695bc: Service worker corrections.
- 959c531: Phone toast sizing and winner timing.

## November 29: Gameplay expansion

- 0dc93dd: Halve-It V3 animation.
- fffb134: Checkout darts prompt preference.
- 569d294: Leg starter selection rules.
- 741a3da: Game-specific Medley averages.
- 6e5995d: Four-row scoring keypad.
- ccab134: Animated Killer skull.
- bac8504: Updated Killer death animations.
- 521d47c: Records, leaderboards and additional games.
- c88bc07: Local X01 and Cricket bot opponent.

## November 30: Animation Engine V1

Main commit: b49028b.
Achievement effects, animation preferences and previews,
and Halve-It engine integration.

Animation Engine V2 remains a separate draft:
fc7f226 on animation-v2.
The draft commit explicitly identifies it as not deployed.

## November 30: Interface redesign

Tested: bb0b60a.
Merged: a7adb2e.
Release documentation: bf13200.
Rollback reference: backup/pre-ui-redesign, 0bcfa8c.

Simulated multiplayer and UI regression passed.
Historical release notes retained outstanding real-device,
live Firebase, email, camera and Android back testing.

## November 30: Killer Danger Heart V2

PR #2.
Tested: bd782d0.
Merged: 87afa92.
Release documentation: c2800bd.
Rollback reference: backup/pre-danger-heart, bf13200.

Trigger, undo, seven layout sizes, eight themes,
scoring parity and simulated online checks passed.
Database operation counts matched.
Historical real-device and live Firebase checks pending.

## November 30: Keypad Customization V4

PR #3.
Tested: 416672c.
Merged: 1503d49.
Release documentation: 7cbda59.
Rollback reference: backup/pre-keypad-redesign, c2800bd.

Reported validation:
- 10/10 acceptance checks.
- 4164 button comparisons.
- 21 games.
- 25/25 preference checks.
- 38/38 simulated multiplayer checks.
- Matching database operation counts.

Historical physical-device and live Firebase checks pending.
Pages deployment not independently verified in release notes.

## November 30: Beta Labels and Settings Polish V3

PR #4.
Tested: 82bde9d.
Merged: cd2baab.
Release documentation: 7cc4a4c.
Rollback reference: backup/pre-beta-labels-polish, 7cbda59.

Reported validation:
- 7/7 acceptance checks.
- 60/60 preview configurations.
- 5080 gameplay buttons unchanged.
- Settings 47/47.
- Home 30/31, with one known expected miss.

Historical real-device and live Firebase checks pending.

## December 2: Tap-to-Set Score V4

PR #5.
Tested: d3ed7f1.
Merged: 6201a56.
Release documentation: 0d1af8f.
Rollback reference: backup/pre-tap-to-set, 7cc4a4c.

Reported validation:
- 120/120 checkout stability checks.
- 260/260 text scaling checks.
- 10/10 scoring equivalence checks.
- 49/49 validation and permission checks.
- 20/20 tap-driven scoring checks.
- No keypad movement.
- Matching database operation counts.

Earlier two-device Medley testing passed before this feature.
Feature-specific physical testing remained pending in
the historical release notes.

## December 2: Professional Gameplay V1 and V2

V1: 6e86664.
V2: 16e8f75.

Professional V2 introduced distinct scoreboard styles,
compact cards, history highlighting and turn effects.

Present in staging history.
Full production integration is not established.

## December 2: Permanent Firebase staging

Tracking issue: #9.
Staging build: 60843e0.
Approved Precision V3 staging icons: f18edd4.

Evidence references:
- c7b44ee: Icon evidence.
- 83ce2b6: Local and simulated staging audit.
- 637b2c6: Redacted live staging audit evidence.

Environment identification and isolated staging hosting
established. Historical deployment instructions are not
republished here because infrastructure has evolved.

## December 5: Scoreboard alignment and scrolling

Tracking issue: #11.
Staging tested baseline: bc8be69.
Approved feature: 1309899.
Production port: 510f392.
PR #12 merge: 49b5872.
Release documentation: 7cd1445.
Rollback reference: backup/pre-scoreboard-alignment, 0d1af8f.

Owner approved production integration after Tab S4 testing.
Historical release documentation records a successful
GitHub Pages run and matching tested source.

Production retained Classic card structure.
Professional V2-specific surfaces remained on staging.

## December 8-9: Player lineup retention

Staging PR #21: e92f02a.
Production PR #22: 70215c3.
Security PR #23: 70d54a2.

Regression coverage includes player identity, untracked
players, rematch, duplicate names, team assignments,
stale profiles and compatible preferences.

All three application branch merges verified.
Current served-build verification remains separate.

## December 9: Small-screen development

Tracking issue: #25.
PR #26.

- 210c221: V1.7 recovery checkpoint.
- 264b106: V1.9 compact targets, scoreboard and dock.
- a237906: V1.10 experimental round scrolling.
- 3185ee1: V1.11 Halve-It history visibility.

Evidence commits:
- ca3d136: Earlier small-screen evidence.
- 1649042: V1.10 and V1.11 evidence.

V1.12 is documented separately in SMALL-SCREEN-V1.12.md.
Intermediate local-only revisions require separate
evidence reconciliation if more detail is needed.

## December 10: Documentation audit checkpoint

Branch heads:
- main: 70215c3
- staging/scoreboard-alignment: e92f02a
- security-hardening-v1: 70d54a2
- development: 17943c7
- feature/small-screen-gameplay-v1: 3185ee1

No Git release tags found during DOC-03B.1.

Security history will be reconciled separately.
Spectator redesign and other conceptual features belong
in the roadmap until implementation evidence exists.

This record does not authorize application changes,
merges, deployments or rollback operations.
