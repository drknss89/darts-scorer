# Permanent Development Policy

Approved by the project owner on 2026-12-10.

Applies equally to ChatGPT, Claude and future contributors.

## Mandatory workflow

1. Establish the objective and current baseline.
2. Obtain owner approval where required.
3. Preserve recovery points before modifying application code.
4. Implement only the approved scope.
5. Test and preserve the results.
6. Record successes, failures and unexpected findings.
7. Update project documentation after every meaningful step.
8. Verify published documentation.
9. Identify the next action and outstanding blockers.

## Required development records

- Date and unique step identifier.
- Responsible contributor.
- Objective and approval status.
- Branch and baseline commit.
- Files modified and resulting commit or checksum.
- Test environment and test coverage.
- Successful and unsuccessful results.
- Root cause and corrective actions.
- Evidence references and recovery instructions.
- Deployment status and next action.

## Testing classifications

Distinguish automated tests, simulated multiplayer,
emulator testing, physical-device testing, live-service
verification and owner visual approval.

A passing test harness does not establish that a defect
was corrected when the harness was designed to reproduce it.

Never claim unperformed testing or deployment verification.

## Publication and confidentiality

The repository and its branches are public.
Review evidence before publication.

Never publish credentials, tokens, private player information,
personal identifiers, or sensitive security evidence.

Preserve restricted raw evidence locally or in an approved
private location. Publish sanitized summaries and references.

## Change control

Never deploy to Live, Staging or Security without the
applicable owner approval.

Never force-push shared branches or overwrite another
contributor's work without explicit authorization.

Fetch and reconcile current documentation before editing.
Preserve historical entries; append corrections when necessary.

Documentation updates do not authorize application changes.

## Assistant coordination

Read CURRENT-STATUS.md and HANDOFF.md before taking over work.
Review the relevant GitHub issue and latest evidence.
Record the handoff before switching contributors.
Do not duplicate work or independently alter another
contributor's active development scope.


## DOC-01.10 — Usage optimization (owner approved 2026-12-20)
Follow [USAGE-OPTIMIZATION-POLICY.md](USAGE-OPTIMIZATION-POLICY.md) (UO-01–10). Start from verified checkpoints; reconcile relevant changes and unresolved dependencies, check identities before retrieving unchanged records, reuse valid evidence only when permitted, and retain all applicable approval, testing, security and release controls. Evidence reuse does not replace required independent execution, exact-candidate/environment validation, regression, freshness, owner acceptance or release gates. Maintain full durable evidence at meaningful checkpoints; no new application or deployment authorization.
