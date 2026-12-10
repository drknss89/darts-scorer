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
