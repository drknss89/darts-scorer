# QA runner r3.1: browser online state in the offline sandbox (design, for review)

Status: **design only**. No implementation, PR, merge, activation or dispatch is authorized by this note.
Owner request (chat, 2026-12-15 07:39 EST): "Make record of run but isn't a pass due to the one failure and then
write the design fix for review". Q5a run `49476183140` is recorded as FAIL (issue 27 comment 7735232019).

## 1. Problem

The r3 runner runs every requested suite in `ci_run.sh offline`: a new network namespace whose only interface is
loopback (`netns_lo_up.py`), checked by `ci_isolation_check.py --offline` (I10 only `lo`; I11 public IPv4/IPv6
unreachable by TCP/UDP; I12 no DNS; I13 no resolver/D-Bus sockets).

Chromium on Linux decides `navigator.onLine` from the interfaces it sees. With loopback alone it reports
**offline** (reproduced: `false` inside a loopback-only namespace with `lo` up, `true` outside). So in every browser
suite the app runs believing it is offline. That is not how a real phone behaves, and it already broke one check:
PR #35's app times scoreboard saves only when `navigator.onLine !== false` (its only `navigator.onLine` read), so
phase6 TAPSET "connection timings are measured…" failed (41/42), reproduced exactly in a loopback-only namespace.

Goal: inside the offline namespace, the browser reports **online** while **nothing beyond the namespace is
reachable**, and the runner proves both in the same namespace, every run.

## 2. Options considered

| | approach | verdict |
|---|---|---|
| A1 | add one **dummy** interface `qa0` with a single non-routable address, no routes beyond itself | **proposed** |
| A2 | veth pair with both ends in the namespace | more moving parts, same effect as A1; rejected |
| A3 | Chromium switch or DevTools network emulation to force online | no supported switch forces `onLine` true; emulation only forces *offline*; rejected |
| A4 | init script overriding `navigator.onLine` in the page | changes the app under test; rejected |
| A5 | give the namespace real egress | breaks the offline guarantee; rejected |

## 3. Proposed design (A1)

### 3.1 Setup (trusted, root, before the sandbox user and before the isolation check)

Extend `netns_lo_up.py`, which already runs only in offline mode, inside the new namespace, before
`sandbox_fs.py`, with a second step using **stdlib only** (raw `AF_NETLINK`/`NETLINK_ROUTE`, no new dependency):

1. `RTM_NEWLINK` create `qa0`, `IFLA_INFO_KIND = "dummy"` (`NLM_F_CREATE|NLM_F_EXCL`, ack required).
2. IPv6 off on `qa0` before it comes up: write `1` to `/proc/sys/net/ipv6/conf/qa0/disable_ipv6`, which is the
   namespace's own sysctl. No link-local address, no `fe80::/64` route.
3. `RTM_NEWADDR` `192.0.2.1/32` on `qa0` (TEST-NET-1, RFC 5737: documentation only, never routed). `/32`, so the
   kernel adds only a **local-table** host route; the **main table stays empty**.
4. Bring `qa0` up.
5. Read back over netlink and **fail closed (exit 97, workload not started)** unless all of these hold:
   - links exactly `{lo, qa0}`, `qa0` kind `dummy`, up;
   - `qa0` IPv4 addresses exactly `{192.0.2.1/32}`; **no IPv6 address on `qa0`**;
   - **main routing table empty for IPv4 and IPv6** (no default route, no prefix route); only local-table entries
     for `127.0.0.0/8`, `::1` and `192.0.2.1`;
   - no rules beyond the kernel defaults.

Every netlink request is acked; any error, or an unexpected kernel reply, exits 97.

### 3.2 Isolation check (`ci_isolation_check.py --offline`)

- **I10 revised:** "only `lo` and the verified dummy `qa0` (192.0.2.1/32, no IPv6, empty main routes)". It re-reads
  links, addresses and routes itself, as the **sandbox user**, independently of the setup script, and FAILs on any
  other interface, address, route or interface kind.
- **I11 extended:** the existing public IPv4/IPv6 TCP+UDP probes stay. Add `192.0.2.2:443` and `198.51.100.1:443`
  (other TEST-NET hosts that would be "next door" to `qa0`) and a UDP probe *from* `192.0.2.1` (bind) to a public
  address: all must give unreachable or no route. Expected error set unchanged: refused / no route / not permitted;
  a timeout is inconclusive, never a pass.
- **I12, I13:** unchanged.
- **New I16:** link-layer sends on `qa0` go nowhere. `AF_PACKET` needs `CAP_NET_RAW`, which the sandbox user lacks,
  so the check only records that `CAP_NET_RAW` is absent for the sandbox user (PASS/FAIL).

### 3.3 Evidence

- QAREC head gains `net: {links: ["lo","qa0"], qa0: "dummy 192.0.2.1/32", ipv6_qa0: false, main_routes: 0}`, recorded
  by the trusted runner before any harness runs. `qa_report.py` checks the exact shape and shows one line.
- The reviewer suite `qa:sdk_offline` (rev 5) adds one required check, first in order:
  "browser reports online (navigator.onLine true) in the offline sandbox". Its egress negatives stay; their names
  are unchanged.

### 3.4 What does not change

Loopback-only SDK server, `chrome-offline` launcher and its resolver rules (`MAP * ~NOTFOUND`), online/offline step
split, dispatch gates, evidence classes, cleanup verification.

## 4. Threat review

- **New egress path?** The dummy driver drops every transmitted frame, and the main table has no route, so packets to
  anything but `192.0.2.1` fail with `ENETUNREACH` before reaching `qa0`. I11 (extended) proves it each run, as the
  sandbox user.
- **Can the sandbox change it?** Changing links, addresses or routes needs `CAP_NET_ADMIN` in the namespace's owning
  user namespace (the host's). The sandbox user has no capabilities. A new user namespace created by the sandbox
  doesn't own this network namespace, so it gets nothing here.
- **DNS:** unchanged. There's no resolver in the namespace, and Chromium's resolver rules map everything but the SDK
  host to NOTFOUND.
- **Behaviour change in tests:** apps now take their "online" code paths. That's intended (closer to a real device),
  but it can change results. Hence full re-qualification (§6).

## 5. Tests (offline, run in Claude's and the owner's workspaces before any hosted step)

Unit tests (stdlib netlink encoder and decoder, fake kernel replies): link created and acked; EEXIST, EPERM or
EOPNOTSUPP → 97; a route present in the main table → 97; an IPv6 address on `qa0` → 97; an extra link → 97; a
truncated or garbled reply → 97.

I10/I11/I16 with injected link, address and route tables: each deviation FAILs, timeouts are UNVERIFIED, the clean
table PASSes.

Note: Claude's container kernel refuses dummy interfaces (`EOPNOTSUPP`), so the real kernel path **can only be proven
on the hosted runner** (§6, step 2).

## 6. Rollout (each step separately owner-approved)

1. Review of this note (ChatGPT), then owner approval to implement.
2. **Hosted probe before any runner change:** a credential-free acceptance branch, like the PR #41 integration branch
   (owner-only `RUN.txt` trigger), that in a fresh namespace on the hosted VM creates `qa0` as in §3.1, runs the
   revised I10/I11/I16, and launches the pinned Chromium to read `navigator.onLine`. Outcome: the kernel supports
   dummy, the browser reports online, and isolation holds. If the kernel refuses dummy, r3.1 is a no-go, and this note
   returns with an alternative (e.g. A2).
3. Implementation PR (draft): `netns_lo_up.py`, `ci_isolation_check.py`, `emulator_runner.py`/`qa_report.py` (head
   `net`), tests, `integration_qa.sh` (Q-A asserts I10 revised + I16), docs. Review rounds as for PR #41.
4. Isolated root integration on the hosted VM (diagnostic, then full), as for PR #41.
5. Owner merge.
6. Hosted re-qualification: `qa:sdk_offline` rev 5 (12 checks, including online), P2/P3 regressions, then **Q5a
   re-run** (`r3-q5a` equivalent on a new request).

## 7. Open questions for review

- Fail closed if dummy creation fails (proposed), or fall back to loopback-only and record `online: false`? The
  proposal fails closed, so the browser state is always the same and recorded.
- `192.0.2.1/32` vs a `/31`: `/32` keeps the main table empty. Is there any reason Chromium needs a prefix route?
  (To be answered by §6 step 2.)
- Should the online flag be a request option (some future suite might want the offline browser)? Proposed: no; one
  fixed environment.
