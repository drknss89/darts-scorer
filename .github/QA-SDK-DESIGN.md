# QA runner r3: browser suites offline (design rev 2 for review; NOT implemented)

Status: design only. Nothing here is built or merged. Implementation starts only after ChatGPT's review and the
owner's explicit approval; the merge, the activation and every run keep their separate owner gates.

- rev 1: `f572eea`.
- rev 2: answers review 7682555047, items (1) to (7). Each answer is marked **[Rn]**.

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

## 4. SDK server [R1]
- **Bytes:** served from memory, loaded once at start from the verified files (section 6) and re-hashed against the
  pins at that moment. Requests cause no file system access at all.
- **Accepted:** exactly `GET` or `HEAD` with:
  - a request target that byte-for-byte equals one of the three paths (no query, no fragment, no percent-encoding,
    no `..`, no `//`, case-sensitive);
  - exactly one `Host` header equal to `www.gstatic.com` or `www.gstatic.com:443`.
- **Everything else is refused:** other methods (405), other targets (404), missing, duplicate or other Host (400),
  absolute-form or CONNECT targets (400), `Transfer-Encoding` or a request body (400). Every refusal is counted.
- **Bounds:**
  - request line ≤ 4096 bytes, ≤ 32 headers, header block ≤ 16 KiB;
  - socket timeout 10 s; at most 16 concurrent connections (a semaphore; extra connections are closed);
  - TLS 1.2+ only.
- **Bind:** `127.0.0.1` only, on an ephemeral port.
- **Evidence:** the served and refused counts are added to the runner record and the summary. They are diagnostic
  only; the verdict still comes from the suites and manifests.

## 5. Browser wrapper [R2]
- `/usr/lib/darts-ci/chrome-offline` is installed with the other trusted tools and covered by `trusted_path.py` and
  the root execution closure. `CHROME` points to it.
- It execs **one fixed absolute path**: the pinned Chromium already installed by the `binaries` step, which checks
  the Chromium sha256 pins in `targets.json`.
- **It refuses to start (exit 64, with a message) if:**
  - any harness argument begins with one of `--proxy`, `--no-proxy-server`, `--host-resolver-rules`, `--host-rules`,
    `--ignore-certificate-errors`, `--ignore-ssl-errors`, `--allow-insecure-localhost`, `--disable-web-security`,
    `--user-agent` or `--remote-debugging-port`, or is `--load-extension` / `--disable-extensions-except`;
  - `QA_SDK_PORT` is not a canonical decimal 1024-65535 (no sign, no leading zero);
  - `QA_SDK_SPKI` is not exactly 44 characters of standard base64 that decode to 32 bytes.
- **Environment:** it removes `http_proxy`, `https_proxy`, `all_proxy`, `no_proxy` (any case), `SSLKEYLOGFILE` and
  `CHROME_*`/`GOOGLE_*` variables.
- It then adds exactly:
  - `--no-proxy-server`
  - `--host-resolver-rules=MAP www.gstatic.com 127.0.0.1:<port>, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost`
  - `--ignore-certificate-errors-spki-list=<SPKI>`
- **Caveat:** the SPKI exception is **key-based, not hostname-based**: Chromium accepts this one key for any host.
  It is contained because:
  - the key exists only for this run, in the non-dumpable runner's memory;
  - the only names that resolve are `www.gstatic.com` (to the runner's server) and loopback;
  - no other loopback service presents that key.
  - Qualification proves both directions: the wrong key at the mapped host is refused, and the right key on another
    loopback port is reachable only through a name we don't map.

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
- Only the three exact member names are extracted, from the verified tarball, with a member-type check (regular
  files only, no links). Each one's size and sha256 are verified.
- The files are then written atomically (`os.replace`) into the step's output directory, with mode 0444.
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
  - Before closing the disclosure, ChatGPT asked for the interpreter version actually used on the hosted runner; it
    will be added to the runner record in r3 (item 9.4).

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
