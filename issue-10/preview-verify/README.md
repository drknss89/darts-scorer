# Issue #10, direct preview verification (2026-12-03)
The preview host darts-scorer-staging--security-v1-<hash>.web.app (resolve with scripts/preview-url.sh) is NOT reachable from Claude's session (egress proxy: 403, host not
on this session's allowlist; WebFetch also refused). verify-preview.sh is a read-only script for the owner's Cloud Shell: checksums of all
11 served files vs f040bb6, hosting headers, service worker cache name, manifest/icons, staging project, no production/email endpoints,
non-allowlisted paths not published. Self-tested: all content checks pass against the f040bb6 dist served locally (header checks need
Firebase Hosting), and it correctly fails against the permanent staging site (a different build).
permanent-*.txt: headers of https://darts-scorer-staging.web.app (all 11 files byte-identical to f18edd4; last-modified 2026-12-02 23:36:34 GMT).
