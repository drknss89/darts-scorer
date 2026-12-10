# Testing Register

## Small-screen V1.12

| Suite | Result | Status |
|---|---:|---|
| R1 initial layout | 32/48 | Failed acceptance |
| R2 initial layout | 39/48 | Failed acceptance |
| R3 initial layout | 39/48 | Failed acceptance |
| R4 initial layout | 48/48 | Passed |
| R4 extended gameplay | 2064/2064 | Passed |
| R4 targeted gameplay | 960/960 | Passed |
| R4 final animation | 576/576 | Passed |
| R4 combined successful suites | 3648/3648 | Passed |
| Lifecycle diagnostic harness | 50/50 | Executed successfully |
| Desired lifecycle behavior | 0/5 | Defects reproduced |

The lifecycle harness total is separate from the 3648
successful R4 assertions.

R4 configurations: 320x568 portrait and 640x360 landscape,
four scoreboard styles, three through eight players,
XL text setting.

Lifecycle behavior reproduction used one representative
configuration; engine availability covered all 48.

## Visual evidence

- Initial layout: 48 screenshots.
- Extended gameplay: 144 screenshots.
- Targeted gameplay: 96 screenshots.
- Final animation: 96 screenshots.
- Total: 384 screenshots.
- Contact sheets: 64.
- Inspected before pause: 96 screenshots.

## Evidence publication

Existing evidence branch:
evidence/small-screen-gameplay-v1

Published historical V1.11 evidence is preserved.
V1.12 raw evidence remains local pending confidentiality review.

Post-R5 regression and physical-device validation remain pending.
