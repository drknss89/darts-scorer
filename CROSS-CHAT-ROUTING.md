# Cross-conversation routing — DartFusion
Owner approved organizational migration, 2026-12-16. Documentation only. Existing security and release gates take precedence.
Read CONVERSATION-OWNERSHIP.md for numbered primary assignments, ROADMAP.md for status, CURRENT-STATUS.md, PROJECT-CONTROL-CENTER.md and HANDOFF.md for checkpoints. Reconcile newer evidence before work. Use only drknss89/darts-scorer, explicitly select drknss89 when required.
Each conversation owns its assigned workstreams. For out-of-scope discoveries, document the dependency and provide the owner a copyable prompt naming the destination conversation, roadmap ID, exact task, repository, branch/SHA if known, evidence, approved scope, restrictions, acceptance criteria and return destination. Do not implement another conversation's task merely because it was discovered. Shared work requires coordination and nonoverlapping edits. General Updates coordinates approvals and issue #27; Master Roadmap reconciles all IDs and assistant queues. Return completed findings and unresolved dependencies to the originating conversation and General Updates; report roadmap changes to Master Roadmap.
Never assume chats communicate automatically. Owner transfers prompts. Preserve historical chats and approvals. No new implementation authority from routing.
For Ubuntu verification requiring returned output, use a unique task-specific log and preserve command failure status (bash pipefail, no secret output):
```bash
set -o pipefail
(
  # scoped approved verification commands
) 2>&1 | tee /tmp/dartfusion-TASK-UNIQUE.log
```
Provide matching PowerShell clipboard command:
```powershell
wsl cat /tmp/dartfusion-TASK-UNIQUE.log | Set-Clipboard
```
For PowerShell-native tasks use Tee-Object and Get-Content -Raw | Set-Clipboard with unique paths and explicit failure checks. Do not expose sensitive evidence. Preserve reciprocal independent testing, exact candidate approval, environment isolation and release gates. No application edits or deployments authorized by this document.


## DOC-01.9 — Shared c-log protocol (owner approved 2026-12-19)
Supersedes manual prompt routing above; preserve all other requirements. Internal log https://github.com/drknss89/darts-scorer/issues/42; Claude log #27 unchanged. Each numbered conversation 01–10 maintains separate scan cursors and explicit recipient ACKs for both logs, initially UNINITIALIZED (no historical ACK inferred). First c-log reconciles unresolved historical messages and current records; subsequent reads from last verified scan, revisit unresolved items. Record cursor and ACK as append-only comments in #42, with conversation number, log number, last scanned comment ID and exact source links; never advance past unread pages. ACK receipt separately from completion; no ACK on behalf of others. c-log reads both logs and continues authorized work; c-log all reviews project-wide; c-log status reports unread/pending without execution. Publish FROM, TO, RE, ACTION NEEDED, STATUS, EVIDENCE, APPROVAL, primary owner, action-required/informational recipients, exact candidate, dependencies, restrictions, acceptance and return destination. Check existing assignments and ACKs; avoid duplicate work. Verify every publication by readback. Route Claude directly to responsible chat, 01 for approvals/escalation/coordination, 02 for roadmap. End with Communication required: exact chats to open and type c-log. Manual prompts only if GitHub unavailable. No automatic delivery, new authority or changes to security/release gates.


## DOC-01.10 — Usage optimization (owner approved 2026-12-20)
Follow [USAGE-OPTIMIZATION-POLICY.md](USAGE-OPTIMIZATION-POLICY.md) (UO-01–10). Start from verified checkpoints; reconcile relevant changes and unresolved dependencies, check identities before retrieving unchanged records, reuse valid evidence only when permitted, and retain all applicable approval, testing, security and release controls. DOC-01.9 remains authoritative for routing and separate per-chat/per-log checkpoints. Scan all intervening messages in both logs, including between own posts; revisit relevant edits and unresolved actions. A scan cursor is not an ACK. Batch ACKs of relevant messages by exact source links; do not ACK pure ACKs/cursor-only notices, duplicate assignments or unchanged informational updates. A no-change c-log ends with concise mandatory checkpoint and next activity. Use c-log all for explicit project-wide reconciliation; c-log status remains read-only. Record changed cursors once with verified completeness; never advance across gaps. Verify publications by readback. Policy adoption notification requires one ACK per recipient; no further ACK-of-ACK.
