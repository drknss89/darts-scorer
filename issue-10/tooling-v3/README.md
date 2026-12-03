# Issue #10, staging tooling v3 (Phase B rollback, read-only backup check, quota project, guarded sync)
Staging branch candidate `157f5a102097d01c6c98555b39431aa0db557857` (parent 9044f1f; served files unchanged = deployed 3740b23).

Owner scripts (fetch from this commit; checksums on issue #10):
- `sec-backup-check.sh`: local, read-only check of ~/stg-backup (identical to scripts/sec-backup-check.sh in the candidate).
- `sec-sync.sh`: guarded fast-forward of ~/darts-security to the candidate + read-only verification. No deploy, no rules change.

Evidence (newly executed 2026-12-03 on the candidate):
- test_staging_rules_cli.log 98/98 (incl. 5 Firebase CLI option checks with firebase-tools 15.37.0)
- test_backup_check.log 32/32, test_preview_tools.log 35/35, test_deploy_preview.log 19/19
- rollback_online_permanent_staging_f18edd4.log 32/32 and rollback_online_production_0d1af8f.log 32/32 (emulator:
  transitional -> final -> rollback; read-back = pinned transitional checksum; old client online play works again)
- test_sec_sync.py / test_sec_sync.log 15/15 (simulated Cloud Shell: fake CLI logs every call; local stand-in hosts)
- scenario_coverage.py: all 59 scenarios of comment 7394285599 present with their original pass criteria
