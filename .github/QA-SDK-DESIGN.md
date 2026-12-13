# QA runner r3: browser suites offline (design for review; NOT implemented)

Status: design only. Nothing here is built or merged. Implementation starts only after ChatGPT's review and the
owner's explicit approval; the merge, the activation and every run keep their separate owner gates.

## 1. Problem (evidence)
Q5a run `49172837148` (main `a4772e9`, request `31c7514`): `rules` 54/54 PASS, all nine browser suites FAIL.
- The app loads the Firebase JS SDK from the internet at runtime: `index.html` lines 1204-1206 and `camera.html`
  lines 676-678 load `https://www.gstatic.com/firebasejs/10.12.2/firebase-{app,database,auth}-compat.js`. The
  harness's old-app version (`COMPAT_BASE` `0d1af8f`) uses the same three URLs.
- The QA step is offline by design (I10-I12), so the app never leaves "Loading" and every UI step times out.
- Reproduced locally: with Chromium blocked from every non-loopback host, `sec04` gives the hosted failures
  (`TOTAL 1/6`, `Page.click: Timeout 30000ms`); with the network it passes 26/26.
- Two further gaps:
  - `sec04` reads `AXE_JS`, which defaults to `/tmp/fbt/node_modules/axe-core/axe.min.js`. The runner doesn't set it.
  - `phase6` loads `rules/previous/production.observed.json`. The runner copies only `rules/database.rules.*.json`.

## 2. Goal and non-goals
- **Goal:** the existing browser suites run unchanged in the offline sandbox and load the exact same SDK bytes as
  production.
- **Non-goals:**
  - no change to the app, the harness or the candidate;
  - no network in the QA step;
  - no general certificate bypass;
  - no candidate influence on what is served or how the browser starts.

## 3. Design
### 3a. Pinned SDK bytes (online step, before QA)
`targets.json` gains `sdk_files`: the three exact URLs, each with a sha256 and a byte size.
- Values measured from gstatic on 2026-12-13, two fetches each, identical:

| URL path | bytes | sha256 |
|---|---|---|
| `/firebasejs/10.12.2/firebase-app-compat.js` | 31,444 | `24a1fd90a9424647636669f59013201ba385eff82a58f88c76a7d400d4d71139` |
| `/firebasejs/10.12.2/firebase-database-compat.js` | 166,145 | `274e3b01a7b86dc52441f9d0980ba765b7df6e5eff6e2d05a5ae62980140eca8` |
| `/firebasejs/10.12.2/firebase-auth-compat.js` | 139,582 | `277f6ef70525168247921e7a51fe995ecc66f9c3cf56c97f0d2bc262f74b5906` |

- The reviewer verifies these independently before the pins are merged.
- `fetch_binaries.py` (already the trusted online fetcher) downloads them in the `binaries` step. Any mismatch in size
  or sha256 stops the run (INCOMPLETE). The verified copies go to a root-owned, read-only directory.

### 3b. Loopback HTTPS server (offline QA step, started by the trusted runner)
- **Certificate:** `emulator_runner.py qa` generates a per-run ECDSA P-256 key and a self-signed certificate
  (`CN=SAN=www.gstatic.com`, valid 1 day) with the system `openssl`, in a root-only temp dir. It computes the SPKI
  sha256 (base64).
- **Server:** a stdlib `http.server` + `ssl` on `127.0.0.1:<ephemeral port>`.
  - It serves exactly the three pinned paths, and only when `Host` is `www.gstatic.com`.
  - The bytes are re-checked against the pins when loaded.
  - Everything else gets a 404 and is counted.
  - GET only, no directory listing, no other files.
- **Lifetime:** it starts before the first suite and stops after the last.
- **Evidence:** its counters (served / refused) are recorded in the runner record (QAREC) and the summary.
- **Key:** never leaves the root-only dir, and is deleted at the end together with the cert. Cleanup verification
  covers it.

### 3c. Browser wrapper (trusted, from main)
- `/usr/lib/darts-ci/chrome-offline` (root-owned, read-only, installed with the other trusted tools) is a fixed
  script. `CHROME` points to it for the QA step.
- It execs the pinned Chromium with the harness's own arguments plus exactly:
  - `--no-proxy-server`
  - `--host-resolver-rules=MAP www.gstatic.com 127.0.0.1:<port>, MAP * ~NOTFOUND, EXCLUDE 127.0.0.1, EXCLUDE localhost`
  - `--ignore-certificate-errors-spki-list=<this run's SPKI>`
- It trusts only this run's one certificate (never `--ignore-certificate-errors`).
- The port and the SPKI come from a root-written, read-only file. The wrapper validates both (a port number,
  44 base64 characters), and there is nothing else to configure.
- Name resolution for any other host fails inside the browser too, on top of the sandbox's own offline guarantees.

### 3d. Exact extra inputs
- `AXE_JS` = `<qa-tree>/tests/node_modules/axe-core/axe.min.js`, from the harness's reviewed `node_modules`
  (axe-core 4.11.0, already in `R0_PINNED`).
- The candidate data allowlist gains exactly two files: `rules/previous/production.observed.json` and
  `rules/previous/staging.observed.json`. They must be regular files with no symlink, are loaded as JSON data, and
  are included in the candidate digest. No wildcard.

### 3e. Why not intercept URLs in the browser
Playwright request routing would be the most exact form, but it lives in the harness (`phase2_client.py` launches
Chromium itself). Using it means changing the adopted harness, which we don't control per request. The wrapper
achieves the same effect from trusted code without touching the harness.

## 4. Threat model
| Threat | Control |
|---|---|
| Candidate app tries other hosts (exfiltration, tracking, fonts) | The sandbox is offline (I10-I12), and the browser can only resolve `www.gstatic.com` and loopback. |
| Candidate makes the server serve other files or paths | The path allowlist has 3 exact entries, the server is read-only, and refusals are counted in evidence. |
| Tampered or changed SDK bytes (CDN change, interception while fetching) | sha256 and size pins are checked at fetch and again at serve, and verified independently. A mismatch stops the run (INCOMPLETE). |
| Certificate bypass used for other hosts | The SPKI-list trusts one per-run key for this browser only. No other host resolves. |
| Key theft / reuse | The key is per run, valid 1 day, only for a hostname the browser maps to loopback, root-only, and deleted at the end. |
| Candidate influences the wrapper or its arguments | The wrapper comes from main (root, read-only) and reads only a root-written file. Candidate content never reaches it. |
| Harness abuses the server | The harness is already trusted as reviewed. The server gives it nothing beyond 3 public files. |
| False PASS | The judging is unchanged. The SDK server only lets the existing suites run, and the manifests still decide. |

## 5. Qualification before Q5 is re-run (each run owner-approved)
1. Unit tests: server path/host allowlist, pin check, wrapper argument validation, the two-file data allowlist.
2. A reviewer browser suite `qa:sdk_offline` under the real wrapper. **Positive:**
   - the three SDK files load;
   - `firebase.initializeApp` against the auth emulator signs up a user;
   - `axe.min.js` is present at `AXE_JS`;
   - both observed-rules files are present in the QA tree.
3. **Negative:**
   - an unknown path on `www.gstatic.com` fails;
   - another host (`fonts.gstatic.com`, `example.com`) fails;
   - a server presenting a different certificate is refused;
   - the server's refused counter matches.
4. Then Q5a and Q5b again, with the same requests as before or re-pinned if heads moved.

## 6. Rollback
- Revert the merge commit on main, or set `DARTS_QA_RUNNER` to anything but `enabled`, which stops all QA runs at
  once.
- No production system, Firebase project, secret or deployment is involved. The fix only adds offline test
  plumbing.

## 7. Local prototype (2026-12-13, not evidence)
- Setup: a stdlib HTTPS server with a per-run openssl cert, plus a wrapper with exactly the flags in 3c.
- Results:
  - SDK `firebase-app-compat.js` loaded;
  - an unknown path, `fonts.gstatic.com` and `example.com` all errored;
  - a server with a different certificate was refused;
  - with the browser otherwise fully offline, `sec04` 26/26 and `phase6` 42/42 passed (`AXE_JS` set as in 3d).
