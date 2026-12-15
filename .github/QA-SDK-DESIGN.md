# QA runner r3: browser suites offline (design rev 3; implementation in this PR)

Status: design cleared (review 7683522384); implementation approved by the owner (issue 27 comment 7683614564) and
contained in this PR. The merge, the activation and every run keep their separate owner gates.

- rev 1: `f572eea`.
- rev 2: answers review 7682555047, items (1) to (7). Each answer is marked **[Rn]**.
- rev 3: answers review 7682680293. Each answer is marked **[C]**.

## 1. Problem (evidence)
Q5a run `49172837148` (main `a4772e9`, request `31c7514`): `rules` 54/54 PASS, all nine browser suites FAIL.
- The app loads the Firebase JS SDK from the internet at runtime: `index.html` 1204-1206 and `camera.html` 676-678
  load `https://www.gstatic.com/firebasejs/10.12.2/firebase-{app,database,auth}-compat.js`. The harness's old-app
  version (`COMPAT_BASE` `0d1af8f`) uses the same three URLs.
- The QA step is offline by design (I10-I12), so the app never leaves "Loading".
- Reproduced locally: with Chromium blocked from every non-loopback host, `sec04` gives the hosted failures
  (`TOTAL 1/6`, `Page.click: Timeout 30000ms`); with the network it passes 26/26.
- Two further gaps:
  - `AXE_JS` is unset, so it defaults to `/tmp/fbt/...`.
  - `phase6` needs `rules/previous/production.observed.json`, which the runner doesn't copy.

## 2. Goal and non-goals
- **Goal:** the existing browser suites run unchanged in the offline sandbox and load byte-identical SDK files.
- **Non-goals:**
  - no change to the app, the harness or the candidate;
  - no network in the QA step;
  - no general certificate bypass;
  - no candidate influence on what is served or how the browser starts.

## 3. Trust and process model (what runs where) [R1]
- Every sandbox step already runs through `ci_run.sh` as root, which drops to the single sandbox user `darts-test`:
  `setpriv`, no new privileges, all capabilities dropped, empty environment, a new mount namespace with a read-only
  system view and a private `/tmp`, and for offline steps also a new network namespace with loopback only.
- **Nothing in this design runs as root after that drop. No root process parses HTTP.**
- The SDK server is a thread **inside the trusted runner process** (`emulator_runner.py qa`), running as
  `darts-test` in the offline QA namespace.
  - That process is already non-dumpable (`prctl PR_SET_DUMPABLE 0`), so a same-user process can't read its memory
    or file descriptors (proven by integration test Q-H).
  - Its lifetime is the QA step. It starts after the tree is assembled and before the first suite, and stops after
    the last suite.
  - `ci_run.sh` kills every sandbox process on every exit path (time limit, signals, errors), and the namespace,
    with its private `/tmp`, disappears with it. That is already fail-closed and verified by `cleanup_verify.py`.
- **Key handling:**
  1. The runner creates a 0700 directory in its private `/tmp`.
  2. It runs the system `/usr/bin/openssl` (part of the verified root execution closure) to create an ECDSA P-256 key
     and a self-signed certificate (`CN` = `SAN` = `www.gstatic.com`, valid 1 day).
  3. It loads both into an `ssl.SSLContext`, computes the SPKI sha256, then **unlinks the key and cert files before
     any suite or harness process starts**.
  - From then on the key exists only in the non-dumpable runner's memory.
  - The runner records "key files removed" as a step in the runner record. If removal fails, the run stops
    (INCOMPLETE).
- **What the harness gets** (the harness is trusted as reviewed, as today): only the port number and the SPKI hash,
  through two environment variables that the wrapper validates (section 5). The candidate never runs code outside
  the browser, so it can't influence either.

## 4. SDK server [R1] [C]
- **Bytes:** served from a trusted **in-memory snapshot** (section 6): loaded once at start and re-hashed against the
  pins **before any harness process starts**. Requests cause no file system access at all.
- **No generic HTTP library parses the request:**
  - The accept loop acquires a semaphore of 16 **before** the TLS handshake; a 17th connection is closed at once and
    counted.
  - Each connection gets **one total deadline of 10 s from accept**, covering the TLS handshake (done explicitly with
    `do_handshake_on_connect=False`) and the whole request head. Remaining time is re-checked before every read.
- **The raw request head is read first**, before any normalization:
  - It is at most 16 KiB up to the first `CRLFCRLF`, and the request line is at most 4096 bytes.
  - It is split on `CRLF` only (a bare `LF` or `CR` gives `malformed`), with at most 32 header lines.
- **The checks then work on those raw bytes:**
  - The request line must be exactly `METHOD SP TARGET SP HTTP/1.1`, with `METHOD` one of `GET` or `HEAD`.
  - `TARGET` must byte-for-byte equal one of the three paths. Nothing is decoded or normalized, so `//`, `%2e`, `..`,
    `?`, `#`, case differences and absolute form all fail the exact match.
  - Exactly one `Host:` header, after case-insensitive name matching and ASCII whitespace trimming of the value, must be
    `www.gstatic.com` or `www.gstatic.com:443`.
  - There must be no `Content-Length` other than `0`, no `Transfer-Encoding`, and no `Expect`.
- **Responses:** fixed headers only, and the connection is closed after one response (no keep-alive or pipelining).
- **Counters, all diagnostic and never part of the verdict:**
  - `served`;
  - `refused`, by reason: `method`, `target`, `host`, `framing` (body, TE or Expect), `oversize`, `timeout`,
    `tls_failed`, `malformed` (bad line endings, a bad request line, too many headers, a non-ASCII head) and
    `over_capacity`.
- **Bind:** `127.0.0.1` only, on an ephemeral port; TLS 1.2+.

## 5. Browser wrapper [R2] [C]
- `/usr/lib/darts-ci/chrome-offline` is installed with the other trusted tools and covered by `trusted_path.py` and
  the root execution closure. `CHROME` points to it.
- It execs **one fixed absolute path**: the pinned Chromium already installed and sha256-checked by the `binaries`
  step.
- **Argument check:**
  - Every argument is examined. Chromium on POSIX accepts the switch prefixes `--` and `-`, and a value only as
    `name=value`. So each argument that starts with `-` is normalized by removing one or two leading `-` and cutting at
    the first `=`.
  - The wrapper refuses (exit 64) if the normalized name is one of `proxy-server`, `proxy-pac-url`,
    `proxy-auto-detect`, `proxy-bypass-list`, `no-proxy-server`, `host-resolver-rules`, `host-rules`,
    `ignore-certificate-errors`, `ignore-certificate-errors-spki-list`, `ignore-ssl-errors`, `allow-insecure-localhost`,
    `disable-web-security`, `user-agent`, `remote-debugging-port`, `remote-debugging-address`, `load-extension` or
    `disable-extensions-except`, with or without a value (so a split form is refused by its name).
  - It also refuses a bare `--` (end-of-switches marker) and any argument containing a newline or NUL.
- **Allowed:** everything else Playwright passes. Recorded locally with Playwright 1.63, these are the `--disable-*`
  and `--enable-features=…` sets, `--headless`, `--no-sandbox`, `--user-data-dir=…`, `--remote-debugging-pipe` and
  `--no-startup-window`. The hosted run records the **actual argument list** it received (pinned Playwright 1.59) in
  the runner record, so the reviewer sees exactly what Chromium got.
- **Strict values:**
  - `QA_SDK_PORT` must match `^[1-9][0-9]{3,4}$` and be ≤ 65535.
  - `QA_SDK_SPKI` must be exactly 44 characters and must **round-trip canonically**:
    `base64.b64encode(base64.b64decode(v, validate=True)) == v`, with 32 decoded bytes.
- **Environment:** it removes `http_proxy`, `https_proxy`, `all_proxy`, `no_proxy` (any case), `SSLKEYLOGFILE` and
  every `CHROME_*`/`GOOGLE_*` variable.
- **It adds exactly:** `--no-proxy-server`,
  `--host-resolver-rules=MAP www.gstatic.com 127.0.0.1:<port>, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost`
  and `--ignore-certificate-errors-spki-list=<SPKI>`.
- **What the certificate exception does and doesn't guarantee:**
  - The SPKI exception is **key-based**: Chromium accepts this one key for any host, including an IP literal (IP
    literals bypass the resolver rules). For example, `https://127.0.0.1:<port>/` reaches the server, which then
    refuses it on `Host`.
  - **Containment rests on two things only:** the key stays secret (per run, only in non-dumpable memory) and the
    namespace is offline.
  - The resolver rules are defence in depth for names. They are **not** a security boundary against IP literals.
- **Qualification tests both:**
  - the wrong key at the mapped host is refused;
  - a direct loopback connection `https://127.0.0.1:<port>/…` is refused by the server (`host`), and the counter shows
    it.

## 6. Pinned SDK bytes and how to obtain them reproducibly [R3]
**Two independent sources, identical bytes (2026-12-13):**
- the npm registry tarball `firebase@10.12.2`: `dist.integrity`
  `sha512-ZxEdtSvP1I9su1yf32D8TIdgxtPgxwr6z3jYAR1TXS/t+fVfpoPc/N1/N2bxOco9mNjUoc+od34v5Fn4GeKs6Q==`, tarball sha256
  `8ca6d960d276884c4fc9c0efc7847ed164fa78fd7f83ebfdccb895d1c3a74ba8`, files at `package/firebase-*-compat.js`;
- the production URLs on `www.gstatic.com` (fetched twice).

| file | bytes | sha256 (npm = gstatic) |
|---|---|---|
| `firebase-app-compat.js` | 31,444 | `24a1fd90a9424647636669f59013201ba385eff82a58f88c76a7d400d4d71139` |
| `firebase-database-compat.js` | 166,145 | `274e3b01a7b86dc52441f9d0980ba765b7df6e5eff6e2d05a5ae62980140eca8` |
| `firebase-auth-compat.js` | 139,582 | `277f6ef70525168247921e7a51fe995ecc66f9c3cf56c97f0d2bc262f74b5906` |

**Reproduce:**
```
npm view firebase@10.12.2 dist.integrity dist.tarball
npm pack firebase@10.12.2 && sha256sum firebase-10.12.2.tgz && tar xzf firebase-10.12.2.tgz
sha256sum package/firebase-{app,database,auth}-compat.js; wc -c package/firebase-{app,database,auth}-compat.js
for f in app database auth; do curl -sS --proto =https --max-redirs 0 -o g-$f.js \
  https://www.gstatic.com/firebasejs/10.12.2/firebase-$f-compat.js; done; sha256sum g-*.js
```

**The runner fetches from the npm registry only.** It is already the allowed source for the dependency steps, and it
protects the tarball with sha512 integrity:
- The exact tarball URL `https://registry.npmjs.org/firebase/-/firebase-10.12.2.tgz` goes in `targets.json`, with
  the integrity value and the tarball sha256.
- The fetch is done by `fetch_binaries.py` in the existing online `binaries` step:
  - https only; **redirects refused**; ≤ 32 MiB; 120 s; written to a temp file;
  - then the sha512 integrity, the sha256 and the size are verified.
- **[C] Tarball handling:**
  - The tarball has about 2,466 legitimate members (about 24.6 MB unpacked). It is read as a stream through a reader
    that **stops at 64 MiB of decompressed data**.
  - Every member is examined, but **only** the three exact names `package/firebase-{app,database,auth}-compat.js` are
    read.
  - Each must occur **exactly once** (a duplicate gives INCOMPLETE). It must be a regular file (`REGTYPE`) of at most
    1 MiB, with size and sha256 equal to the pins.
  - All other members are skipped without extraction. No path from the tarball is ever used as a file system path.
- The three files are then written atomically (`os.replace`) into the step's output directory, with mode 0444.
- **[C] Immutability:** mode 0444 doesn't stop the owning user from changing a file, and `darts-test` owns that
  directory. So the files on disk are **not trusted** after the fetch. The QA runner reads them once, checks
  size and sha256 again, and keeps the bytes **in memory**. That snapshot is what gets served. It is taken before
  any harness process exists (`ci_run.sh` also refuses to start while any sandbox process is alive).
- Any mismatch stops the run (INCOMPLETE). The runner re-hashes them again when loading them into memory (section 4).
- **No candidate input:** URLs, pins and names all come from main's `targets.json`.

## 7. Exact extra inputs [R4]
**Historical rules data:**
- Exactly `rules/previous/production.observed.json` and `rules/previous/staging.observed.json`.
- `rules` and `rules/previous` must be real directories (every path component is checked with `lstat`; a symlinked
  parent is refused), and each file a regular file of at most 256 KiB that parses as a JSON object.
- They are copied as data and included in the candidate digest. Nothing else from `rules/previous` is copied.

**`AXE_JS`:**
- Set to `<qa-tree>/tests/node_modules/axe-core/axe.min.js`.
- Before the suites start, the runner checks that `node_modules/axe-core/package.json` has `version` `4.11.0` (the
  `R0_PINNED` version installed from the reviewed lockfile). It also checks that the path and its parents are not
  symlinks and that it is a regular file.
- Its sha256 is recorded in the runner record.

## 8. Reviewer-tree hygiene [R6]
- `qa_request.py` will refuse a request whose reviewer tree at `request_sha` contains anything under `qa-tests/` other
  than `*.py` files and `*.json` fixtures, in particular `__pycache__/` or `*.pyc`.
- **Prior disclosure:** the stray `qa-tests/__pycache__/helper_check.cpython-313.pyc` (commits `b8264da` through
  `6f21caa`, removed in `1420085`) had no effect on any run. The reasons:
  - The runner executes reviewer suites as scripts: `python3 -I <rv>/qa-tests/<name>.py` inside
    `firebase emulators:exec` (`emulator_runner.py` line 630). Python never loads a script's own code from
    `__pycache__`.
  - No requested suite imports `helper_check`. Only the local self-test does, and the runner never runs it.
  - The file is tagged `cpython-313`, so a 3.12 interpreter could never load it even through an import.
  - **[C] Interpreter evidence from the actual runs:**
    - The QA venv is created by `emulator_runner.py deps` with `sys.executable -m venv` (line 306). That step is
      launched as `/usr/bin/python3 -I -S …` (job log of run `49172837148`, line 1027; P2 used the same workflow
      commit `a4772e9`).
    - The runner image was `ubuntu-24.04` 20261129.29.1 / Ubuntu 24.04.5, whose `/usr/bin/python3` is 3.12.
    - The venv then installs, with `--require-hashes --only-binary=:all:`, wheels pinned for **CPython 3.12**
      (`requirements.txt`, generated with `--python-version 3.12`; its only greenlet hash `45fcea7b…` is `greenlet-3.2.5-cp312-cp312-manylinux…whl`, a CPython 3.12-only wheel). That install
      succeeded in every run, which a 3.13 interpreter couldn't do.
    - r3 also writes the version into the runner record (item 9.4).

## 9. Qualification [R5]
**9.1 Unit tests (offline, in CI):**
- server: each accepted form, and each refused form listed in section 4, including query, `%2e%2e`, `//`, a
  duplicate Host, an absolute-form target, an oversize line or headers, a slow-loris timeout, and the concurrency
  cap;
- wrapper: every refused flag and variable, and bad port and SPKI encodings;
- fetch: a redirect is refused, plus a wrong integrity, a wrong member type, an extra or missing member, and an
  oversize download;
- the two-file rules allowlist, including symlinked parents and invalid JSON;
- the axe version and type check;
- the reviewer-tree hygiene check.

**9.2 Local integration** (my workspace, then repeated by the reviewer):
- tampered SDK bytes → INCOMPLETE;
- a missing SDK file → INCOMPLETE;
- a stale key file → INCOMPLETE.

**9.3 Hosted qualification run** (a new reviewer suite `qa:sdk_offline`, owner-approved):
- *Real app:* using the harness's own `build_site` on the candidate's real `index.html` and `camera.html`, both
  initialize Firebase through the served SDK. A user signs up and signs in against the auth emulator and reads their
  profile.
- *No other route:* in the browser, `fonts.gstatic.com`, `example.com`, `www.google.com` and an IP literal fail.
  From Python in the same sandbox, public names don't resolve and public addresses don't connect (I10-I12).
- *Negatives:*
  - an unknown path and a query on `www.gstatic.com` fail;
  - a second loopback server with a **different** key, mapped by a test-only wrapper copy, is refused;
  - calling the real wrapper with each conflicting flag gives exit 64.
- *Inputs:* axe is present at `AXE_JS` with the recorded sha256; both observed-rules files are in the tree.

**9.4 Regression:**
- repeat P1 (refusal), P2 (helper) and P3 (baseline);
- run the existing isolation, judge and integration checks (`integration_qa.sh`, 9/9);
- record the hosted Python version in the runner record.

**9.5** Then re-run Q5a and Q5b, as new clean requests from a clean reviewer tree.

## 10. Threat model
| Threat | Control |
|---|---|
| Candidate app reaches other hosts | Offline namespace (I10-I12); the browser resolves only `www.gstatic.com` (→ the runner) and loopback. |
| Candidate abuses the SDK server | Exact method, target and Host; in-memory bytes; bounded requests; refusals counted. |
| Changed or tampered SDK | npm sha512 integrity, plus sha256 and size per file, at fetch and again at load. Independent gstatic cross-check. Mismatch → INCOMPLETE. |
| The certificate exception used elsewhere | One per-run key held in non-dumpable memory; only the mapped name resolves; wrong-key and other-host negatives. |
| Key theft | Key files deleted before any harness process starts; no root involvement; the namespace is destroyed at the end. |
| Harness or wrapper flags weaken the browser | Fixed Chromium path; conflicting flags and variables refused (exit 64); strict port and SPKI validation. |
| Root parsing hostile input | None: the server runs as `darts-test` inside the sandbox. |
| False PASS | Judging unchanged; the counters are diagnostics only; manifests decide. |

## 11. Rollback [R7]
1. **First**, the owner turns off the QA runner variable `DARTS_QA_RUNNER` (any value but `enabled`). No QA run can
   start after that.
   **[C]** The gate stops new runs, not ones already running. The owner cancels any QA job still running (Actions →
   the run → Cancel). Cancelling ends the job's processes, and its `ci_run.sh` cleanup and `cleanup_verify.py` result
   are checked in that job's log; a job without a verified cleanup marker uploads nothing.
2. Then a reviewed revert PR, merged by the owner only.
3. After the revert merge, check that the Pages deployment it triggers serves the same app. This change touches no
   app files (only `.github/`), so `index.html`, `camera.html` and the other app files must keep identical blob
   hashes across the merge and the revert. The same check is made at the r3 merge itself.

No Firebase project, secret, rules deployment or production data is involved.

## 12. Local prototype (rev 1, not evidence)
- With a stdlib HTTPS server and per-run cert, plus a wrapper with the section 5 flags, the SDK loaded.
- An unknown path, `fonts.gstatic.com` and `example.com` errored, and a server with a different cert was refused.
- `sec04` 26/26 and `phase6` 42/42 passed with the browser otherwise fully offline.
- The prototype didn't yet implement the bounds and refusals of rev 2.

## 13. Implementation notes (review 7683522384 acceptance conditions)
- **Port:** the launcher requires a canonical decimal **and** a numeric range check (1024 to 65535); `1023`, `0999`,
  `01024`, `+2000` and `65536` are refused (`test_qa_r3.Launcher.test_port`).
- **Direct-IP negative:** it uses a valid SDK target, so the refusal is the `host` check alone
  (`Server.test_direct_ip_with_valid_target_refused_on_host`; also `sdk_probe.py` in `integration_qa.sh`).
- **Write deadline and header syntax:** the response is written under the same per-connection deadline as the
  handshake and head. Header names must be RFC 9110 tokens and values printable; obs-fold, a space before `:`, bare
  CR/LF, non-ASCII, more than 32 headers, a duplicate or non-zero `Content-Length`, `Transfer-Encoding`, `Expect` and
  bytes after the head are all refused.
- **Launcher log:** it records switch names only, never values (`Launcher.test_log_has_names_never_values`). The
  denylist is defence in depth, not the boundary.
- **Section 9 extra members:** legitimate unrelated tarball members (files, directories, links, even a `../` path) are
  skipped without extraction. A duplicate, a non-regular or a changed target member is refused
  (`NpmMembers.test_ok_with_unrelated_members_ignored`, `test_duplicate_target`, `test_target_is_symlink`).
- **Cancellation:** a run cancelled or stopped before the record's `end` line is never a PASS (`qa_report.judge`,
  complete=False). Without a verified cleanup marker, `cleanup_verify.py` refuses and nothing is uploaded, so the result
  stays unverified.
- **Full sha512 and size at preflight:** `targets.json` holds the full `integrity` value, and the tarball sha256 and
  size measured in this workspace. `fetch_binaries.py` checks all three before reading any member.

## 14. PR #41 review 7684607135 (implementation findings)
- **Chromium:** the launcher no longer discovers "any sole chromium-N". It uses the exact `dest` of the reviewed
  `chromium` entry in the root-owned `targets.json`. Every component is checked with lstat (no symlinked parent), and
  the binary must be a regular executable file. The trusted runner hashes it **before any harness process exists**
  and passes `QA_CHROME_SHA256`; the launcher re-hashes it before every exec and refuses on a mismatch.
  Residual, stated: a same-user process could swap the file between the launcher's hash and `execve`. The harness is
  trusted as reviewed and the candidate runs no code outside the browser. The value is in the runner record (`chrome_sha256`).
- **Launcher log:** only `<real directory owned by the sandbox user>/qa-wrapper.jsonl` is written, opened
  `O_APPEND|O_NOFOLLOW|O_NONBLOCK`, and only if it is a regular file. The runner reads it the same way (no link
  followed, a FIFO never blocks, at most 1 MiB). The report labels it **untrusted**; it is never part of a verdict.
- **Historical rules:** the length actually read is checked too (not only the lstat size), with fstat regular on the
  opened descriptor and no blocking. Presence is optional by design (a baseline may lack them). The names actually
  copied are recorded as `previous_rules` in the runner record, and phase6 fails visibly on its own if it needs one
  that is absent.
- **axe-core:** `tests/`, `node_modules/` and `axe-core/` must be real directories. `package.json` (≤ 64 KiB) and
  `axe.min.js` (≤ 8 MiB) must be regular files, read bounded and without blocking.
- **One request per connection:** bytes that arrive in the same read as the head refuse the request (`framing`).
  Bytes sent later are **never read**: the server answers once and closes, so a delayed body can never become a second
  request (`Server.test_split_body_never_read`).
- **Counters:** `stop()` joins the accept thread **and every worker** (each ends within its own deadline) before the
  counters are read. The number still alive is recorded as `workers_alive` (0 expected). The counters stay
  diagnostics only.

## 15. PR #41 review 7685061425 (round 2)
- **Chromium hash:** the binary is opened `O_NONBLOCK|O_NOFOLLOW`, must `fstat` regular, and is read at most 1 GiB, so a
  FIFO swapped in after the lstat can't hang the runner or the launcher (`test_hash_never_blocks_and_is_bounded`).
- **Launcher record:** a line whose `switches` is not a list (or isn't JSON, or isn't an object) is skipped. It is
  never an exception, so an untrusted diagnostic can't abort a verdict (`test_runner_reader_skips_malformed_lines`).
- **Launcher log scope:** the log must be a normalized absolute path named `qa-wrapper.jsonl` **inside the sandbox
  user's own home**, with every directory from the home down a real directory owned by that user. The worst a
  misdirected path can do is append one names-only line to a file the sandbox user already owns (tests: outside the
  home, a non-normalized path, a symlinked ancestor).
- **Tar members:** each target must be exactly `REGTYPE`; `AREGTYPE`, `CONTTYPE` and GNU sparse are refused
  (`test_target_not_plain_regtype`). The real `firebase@10.12.2` tarball still installs.
- **Download bound:** 120 s total for the tarball, checked between reads, with each connect or read limited to 30 s.
  The worst case is therefore 150 s, inside the 900 s limit of the `binaries` step (`test_download_deadline`).
- **Historical rules:** optional presence is accepted on the reviewer's condition that a phase6 failure is never
  waived.

## 16. ChatGPT checkpoint 7720702159 (round 3)
- **Download deadline:** the 120 s total is also checked **after the last read** (EOF), so a transfer whose end
  arrives late is refused. Each read is still bounded by the 30 s socket timeout, so the stated wall-clock bound
  stays 120 s + one read (`test_download_deadline_after_last_read`).
- **Launcher record parsing:** lines longer than 16 KiB are skipped. `RecursionError` from deeply nested JSON is
  caught like `ValueError`, so the line is skipped (`test_runner_reader_deep_nesting_and_long_lines`, run under Python
  3.12.3 and 3.13).
- **Launcher log ownership and races:** the path is walked with directory file descriptors (`openat` with
  `O_DIRECTORY|O_NOFOLLOW`), so a directory swapped between checks is never followed. The home, every directory below
  it and the file itself are checked with **fstat on the opened descriptors** to be owned by the launcher's user, and
  the file must be regular. Tests cover a foreign-owned file, a foreign-owned directory (both not appended, checked as
  root) and a directory in the file's place.

## 17. Round 4 review 7720855914: a genuine wall-clock bound for the download
- The reviewer showed that a per-socket timeout doesn't bound one `read(n)`: a server trickling bytes faster than the
  timeout keeps that single read alive. **The earlier "120 s + one 30 s read" statement was wrong, and is withdrawn.**
- `download_once` now arms a real-time interval timer (`setitimer(ITIMER_REAL, NPM_DEADLINE)`, `SIGALRM`) for the
  **whole request**: connect, TLS, headers and body. When it fires, it raises inside whatever call is blocking. The
  temp file is removed, the timer is cleared and the previous handler restored. It runs in the main thread only (a
  different thread gets `Bad`, so there is no silent fallback). The checks between reads and after the last read
  remain as extra checks.
- **Bound:** about 120 s wall clock for the tarball download.
  `NpmMembers.test_genuine_wall_clock_deadline_real_socket` uses a real loopback socket: the server trickles 5
  bytes every 0.12 s against a 0.2 s socket timeout and a 0.6 s deadline. The result is refused after about 0.6 s, with
  the timer cleared afterwards. The real `firebase@10.12.2` install from npm still succeeds under Python 3.12.3.
- **Outer layer:** the whole `binaries` step is also limited by `ci_run.sh` (line 89: `timeout --signal=TERM
  --kill-after=20 900`, with INT/TERM/HUP traps). Afterwards `cleanup_verify.py --steps deps,binaries,qa` refuses the
  upload unless every started step left a verified-cleanup marker. That is a separate, coarser layer; the 120 s bound
  doesn't depend on it.

## 18. Round 5 checkpoint 7720989475
- **Existing timer:** `fetch_binaries.py install` owns the process's real-time timer. If one is already armed,
  `download_once` refuses (`Bad(2)`) **before** touching it. Nothing is overwritten or restored
  (`test_existing_timer_refused_not_overwritten`: a 30 s timer is still above 25 s afterwards).
- **Async-exception windows:**
  - (a) The deadline can fire between `mkstemp` and the protected block. The temp file is created **inside the stage
    directory**, which `install_npm_members` removes on any exception, so nothing is left
    (`test_deadline_mid_stream_leaves_no_temp_file`).
  - (b) It can also fire after the requester returns but before `r` is stored. The response then has no other
    reference, so CPython frees it at once and its socket is closed. The run stops (INCOMPLETE) either way.
- **Comment fixed:** `NPM_READ_TIMEOUT` is documented as **not** a wall-clock bound; `NPM_DEADLINE` is the bound.

## 19. Round 6 checkpoint 7721104195: what the outer cleanup does and does not cover
- **`cleanup_verify.py` verifies processes, not files.** Its markers (`<step>.started` → `<step>.clean`, plus "no
  `darts-test` process") prove that every sandbox step's processes are gone. They **don't** prove that a stage
  directory was removed, and nothing in the outer teardown deletes files in the sandbox home.
- **So a stage-cleanup failure has this effect.** If `_remove_stage` itself fails after a failed download, as in the
  reviewer's injected `OSError`, a `.darts-stage-*` directory can remain under `/home/darts-test/.cache/darts-sdk/`.
  The original error still propagates: `fetch_binaries.py` exits non-zero and the `binaries` step fails. The
  requested-suites step has no `if:`, so after a failed step it **does not run**. With no runner record, the report is
  INCOMPLETE (no evidence, never a PASS).
- **The leftover can't reach a later run.** No later step in that job reads the stage, and `qa_sdk.load_snapshot`
  only ever reads the exact `dest`. The GitHub-hosted `ubuntu-24.04` VM is discarded at the end of the job, so nothing
  carries over to another run.
- **Limitation, stated:** residual files are bounded by the job's lifetime on an ephemeral VM, not by a file-level
  verification. The same holds for the `zip`/`file` kinds, which existed before r3.
- **HTTPS response acquisition:** as in §18 (b), a response object returned in the window before it is stored has no
  other reference, so CPython frees it at once and closes its socket. The run has already failed by then.

## 20. Round 7, review 7721445059: closing the request socket and test hygiene
- **Production fix:** `fetch_binaries._open()` sends the request and reads the response head. If anything interrupts
  it (an error, or the r3 deadline firing during connect, TLS or the head), it **closes the connection before the
  exception continues**. Before this, such a socket was only released when the garbage collector ran. On success the
  returned `_Resp` owns the connection and its `close()` closes it. `https_request` uses `_open`.
- **The socket warning the reviewer saw** came from the test's own requester. It returned a bare `HTTPResponse`, whose
  `close()` doesn't close the connection's socket. The test now uses the production `_open`. A new test,
  `test_deadline_during_response_head_closes_the_socket`, fires the deadline while the server hasn't sent a status
  line and asserts that no ResourceWarning occurs and that the connection's socket is `None`.
- **Fixture warnings:** the tests now write and read their fixture files through `_put`/`_get` (context managers).
  `test_qa_r3.py` and `test_qa_tools.py` produce **0** ResourceWarnings under `-W always::ResourceWarning`.
