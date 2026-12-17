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
