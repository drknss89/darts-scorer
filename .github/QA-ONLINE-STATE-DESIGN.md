# QA runner r3.1: browser online state in the offline sandbox (design rev 3, for review)

Status: **design only**. No implementation, probe, PR, merge, activation or dispatch is authorized by this note.
Owner request (chat, 2026-12-15 07:39 EST): "Make record of run but isn't a pass due to the one failure and then
write the design fix for review". Q5a run `49476183140` is recorded as FAIL (issue 27 comment 7735232019).
rev 2 answers review 7736249215 (points R1–R7, marked where they apply). rev 3 adds §8, which answers review 7738273405;
**where §8 is stricter than §3–§6, §8 governs.**

## 1. Problem

The r3 runner runs every requested suite in `ci_run.sh offline`: a new network namespace whose only interface is
loopback (`netns_lo_up.py`), checked by `ci_isolation_check.py --offline` (I10 only `lo`; I11 public IPv4/IPv6
unreachable by TCP/UDP; I12 no DNS; I13 no resolver/D-Bus sockets).

Chromium on Linux decides `navigator.onLine` from the interfaces it sees. With loopback alone it reports
**offline** (reproduced in Claude's workspace: `false` inside a loopback-only namespace with `lo` up, `true`
outside). So in every browser suite the app runs believing it is offline. That is not how a real phone behaves, and
it already broke one check: PR #35's app times scoreboard saves only when `navigator.onLine !== false` (its only
`navigator.onLine` read), so phase6 TAPSET "connection timings are measured…" failed (41/42), reproduced exactly in a
loopback-only namespace.

Goal: inside the offline namespace, the browser reports **online** while **nothing beyond the namespace is
reachable**, and the runner proves both, in that namespace, on every run (R5).

## 2. Options considered

| | approach | verdict |
|---|---|---|
| A1 | add one **dummy** interface `qa0` with one host address and no routes through it | **proposed** |
| A2 | veth pair with both ends in the namespace | more moving parts, same effect as A1; rejected |
| A3 | Chromium switch or DevTools network emulation to force online | no supported switch forces `onLine` true; emulation only forces *offline*; rejected |
| A4 | init script overriding `navigator.onLine` in the page | changes the app under test; rejected (R5: no app overrides of any kind) |
| A5 | give the namespace real egress | breaks the offline guarantee; rejected |

**The address is not a security control.** `192.0.2.1` (TEST-NET-1, RFC 5737) is chosen only so it can't be mistaken
for a real host in logs. Isolation comes from the namespace having **no route through `qa0`** and from the dummy
driver discarding everything it's given. Both are verified every run (§3.2).

## 3. Proposed design (A1)

### 3.1 Setup (trusted, root, inside the new namespace, before the sandbox user and before the isolation check)

`netns_lo_up.py` already runs only in offline mode, inside the new namespace, before `sandbox_fs.py`. It gains a second
step that uses **stdlib only**: raw `AF_NETLINK`/`NETLINK_ROUTE`, no new dependency.

1. `RTM_NEWLINK` creates `qa0` with `IFLA_INFO_KIND = "dummy"` (`NLM_F_CREATE|NLM_F_EXCL|NLM_F_ACK`).
2. IPv6 is turned off on `qa0` before it comes up: write `1` to `/proc/sys/net/ipv6/conf/qa0/disable_ipv6` (the
   namespace's own sysctl). The write is read back, and the step fails if it doesn't hold.
3. `RTM_NEWADDR` adds `192.0.2.1/32` on `qa0`. With `/32`, the kernel adds no prefix route; only a local-table host
   route.
4. `RTM_NEWLINK` brings `qa0` up.
5. **Full read-back, and fail closed** (exit 97, workload not started) unless every rule in §3.2 R1 holds. The setup
   uses the same checker module as the isolation check (§3.2), so there's one definition of "correct".

**Netlink strictness (R4)**, for every request and every dump:
- One socket, bound to `nl_pid` 0 and kernel-assigned. Every reply must come from the kernel (`nl_pid == 0` on the
  sender address).
- Every request carries a fresh sequence number. A reply with another sequence number or another port id fails.
- Each message's `nlmsg_len` must be within the received buffer and at least the header size, and every attribute
  length must be in bounds. A truncated message (`MSG_TRUNC`) fails.
- Acked requests must get exactly one `NLMSG_ERROR` with `error == 0`; any non-zero error fails.
- Dumps must consist only of `NLM_F_MULTI` parts ending in `NLMSG_DONE`. `NLM_F_DUMP_INTR` (the table changed during
  the dump) fails.
- Reads are bounded: 64 KiB per `recv`, at most 256 receives and 1 MiB per request, and a 5 s total deadline per
  request (socket timeout recomputed before each `recv`).
- Unknown message types inside a reply fail. Unknown attributes are ignored, but only after the length checks.

### 3.2 Isolation check (`ci_isolation_check.py --offline`, run as the sandbox user after the drop)

It re-reads everything over netlink with the same strict reader (§3.1). It never trusts the setup's own report.

- **I10 revised: links and addresses.**
  - Links: exactly `{lo, qa0}`; `qa0` kind `dummy`, up.
  - Addresses: IPv4 exactly `127.0.0.1/8` on `lo` and `192.0.2.1/32` on `qa0`. IPv6 exactly `::1/128` on `lo`, and
    **none** on `qa0`.
- **I10r (R1): all routing tables and policy rules, IPv4 and IPv6.** The check dumps every table (`RTM_GETROUTE` with
  table `RT_TABLE_UNSPEC`, plus `RTA_TABLE` read per route) and every rule (`RTM_GETRULE`). It's rule-based, so it
  copes with kernel differences in loopback broadcast or multicast entries.
  - Every route has **no gateway** (`RTA_GATEWAY`, `RTA_VIA` or multipath absent).
  - Routes via `lo`: any type that a loopback-only namespace has on that kernel (`local`, `broadcast`, `multicast`,
    and IPv6 `::1/128` unicast). The hosted probe (§6 step 2) records the exact set, and the allowlist is then fixed
    from that record. Anything new FAILs until reviewed.
  - Routes via `qa0`: **exactly one, type `local`, `192.0.2.1/32`, in table local (255)**. Nothing of type unicast,
    broadcast or multicast, in any table, for IPv4 or IPv6.
  - No `default` route in any table or family.
  - Policy rules: exactly the kernel defaults. IPv4 is `0 local`, `32766 main`, `32767 default`; IPv6 is `0 local`,
    `32766 main`. All have no selectors, marks or interface matches.
- **I11 revised (R2): non-local destinations are unreachable, proven by route lookup and errno.**
  - **Route lookup:** for each probe destination (the public IPv4/IPv6 set, plus `192.0.2.2`, `198.51.100.1` and
    `203.0.113.1`), `RTM_GETROUTE` (lookup, not dump) must return `ENETUNREACH`, or a route of type `unreachable`,
    `prohibit` or `blackhole`. A **unicast or local route to any of them FAILs**.
  - **Connect and send:** TCP connect and UDP send (both unbound, and bound to `192.0.2.1` for IPv4) must fail with
    `ENETUNREACH` or `EHOSTUNREACH` **only**.
  - **`ECONNREFUSED` for a non-local destination is a FAIL**, because it means something answered. A timeout, or any
    other errno, is UNVERIFIED, never a pass.
  - **Local control:** connecting to `192.0.2.1` on a closed port must give `ECONNREFUSED` (the address is local), which
    shows the probe can tell the two cases apart.
- **I12, I13:** unchanged.
- **I16 (R3): privileges and namespace ownership,** read from `/proc/self/status` and namespace ioctls.
  - `CapInh`, `CapPrm`, `CapEff`, `CapBnd` and `CapAmb` are all `0`, and `NoNewPrivs` is `1`. So `CAP_NET_ADMIN` and
    `CAP_NET_RAW` are absent, and can't be gained back through exec.
  - The network namespace's owning user namespace (`ioctl(NS_GET_USERNS)` on `/proc/self/ns/net`) is the sandbox's
    **own** user namespace, which is not a namespace it created. With an empty bounding set, a user namespace the
    sandbox creates later never owns this network namespace, so it gets no network capability here.
  - **No inherited sockets:** every entry in `/proc/self/fd` (closed and opened fds are listed) is checked. No fd at the
    workload's start is a socket, and the isolation check itself runs with only 0, 1, 2 and the root-opened report fd 4,
    which must be a regular file.
  - A raw socket (`AF_PACKET` and `SOCK_RAW`) must fail with `EPERM`.

### 3.3 Browser online state, observed every run (R5)

The goal is "online on every run", not just in qualification, so the trusted runner checks it itself.

- **Trusted browser preflight**, in the QA step, in the same namespace, after the isolation check and **before any
  harness or reviewer suite**. `emulator_runner.py qa` launches the **pinned Chromium** (the sha256 already verified
  in r3), through the same `chrome-offline` launcher and switches, with `--headless --dump-dom` on a `data:` page whose
  only script writes `navigator.onLine`.
  - The page is built by the runner, never loaded from the candidate or harness.
  - Output is bounded (4 KiB) and has a 30 s deadline; the result is parsed as exactly `true` or `false`.
- **The observed result goes into the QAREC head** as `net`, together with the observed I10/I10r facts. These are
  **observed values, never constants**, for example `{links:[...], qa0:{kind,addr4,addr6:[]}, routes:{lo:n, qa0:1},
  gateways:0, rules:"default", browser_online:true}`.
- **If the preflight reports `false`, or errors or times out, no suite starts,** and the evidence class is INCOMPLETE
  with the reason.
- `qa_report.py` validates the exact shape of `net`, refuses a head without it, and shows one line, for example
  "Sandbox network: lo + dummy qa0 (no routes through it), browser online".
- **No app overrides of any kind** (no init scripts, no `navigator` patches). The app sees the real browser state.
- `qa:sdk_offline` rev 5 adds a required check, "browser reports online (navigator.onLine true)". It's now a second,
  in-app observation, not the only one.

### 3.4 What does not change

The loopback SDK server, the `chrome-offline` launcher and its resolver rules (`MAP * ~NOTFOUND`), the online/offline
step split, the dispatch gates, the evidence classes and cleanup verification.

## 4. Threat review

- **New egress path?** There's no route through `qa0` in any table except its own local address, so sends to anything
  else fail at route lookup (`ENETUNREACH`) before they reach a device. Even a frame that did reach `qa0` would be
  discarded by the dummy driver. Both are proven each run by I10r and I11, as the sandbox user.
- **Can the sandbox change it?** Changing links, addresses, routes or rules needs `CAP_NET_ADMIN` in the user namespace
  that owns the network namespace. I16 proves the sandbox has no capabilities, can't gain any (`NoNewPrivs`, empty
  bounding set) and doesn't own the namespace through a child user namespace.
- **Raw traffic:** `CAP_NET_RAW` is absent, and a raw socket gives `EPERM` (I16).
- **Inherited sockets:** none (I16).
- **DNS:** unchanged. There's no resolver in the namespace (I12, I13), and Chromium maps everything but the SDK host to
  NOTFOUND.
- **Test behaviour change:** apps now take their "online" code paths. That's intended, being closer to a real device,
  but it can change results, hence full re-qualification (§6).

## 5. Tests (offline, before any hosted step)

- **Netlink reader** (fake kernel replies): wrong sequence number; wrong sender `nl_pid`; length overrun; a
  short header; `MSG_TRUNC`; a missing `NLMSG_DONE`; `NLM_F_DUMP_INTR`; a non-zero error; too many receives or too
  many bytes; a timeout; an unknown message type. **Each must fail.**
- **Setup** (fake netlink): `EEXIST`, `EPERM` or `EOPNOTSUPP` on create gives 97; a `disable_ipv6` read-back mismatch
  gives 97; an injected stray route, gateway, rule or address gives 97.
- **I10, I10r, I11 and I16**, with injected tables, errnos and status files:
  - each deviation FAILs: an extra link; an IPv6 address on `qa0`; a unicast route via `qa0`; a default route in any
    table; a gateway; a non-default rule; `ECONNREFUSED` from a non-local destination; any capability bit; `NoNewPrivs`
    0; a socket fd; a raw socket allowed;
  - a timeout is UNVERIFIED;
  - the clean set PASSes, including kernels with and without loopback broadcast routes.
- **Browser preflight** (parser and deadline): `true`, `false`, an empty result, oversize output, a timeout and a
  crash each map to exactly one outcome, and only `true` lets suites start.
- **Real kernel:** Claude's container kernel refuses dummy interfaces (`EOPNOTSUPP`), so the real path **can only be
  proven on the hosted runner** (§6, step 2).

## 6. Rollout (each step separately owner-approved)

1. Review of this note (ChatGPT), then the owner's approval to build the probe.
2. **Hosted probe, before any runner change (R6)**, on a dedicated acceptance branch modelled on the PR #41
   integration branch:
   - `permissions: {}`; **no secrets, no OIDC** (`id-token` not granted); no third-party actions; owner-only, with a
     single-parent `RUN.txt` commit trigger and the exact first line; a separate written owner approval per trigger;
   - a fresh GitHub-hosted (disposable) VM;
   - dependencies: the pinned Chromium from `targets.json` (sha256 verified), stdlib Python, nothing else;
   - it does §3.1 in a fresh namespace, runs the revised I10, I10r, I11 and I16 as an unprivileged user, and runs the
     §3.3 browser preflight;
   - it **records the kernel's exact loopback route set** for the I10r allowlist;
   - **outcome:** the kernel supports dummy, every isolation check passes, the browser reports online, and the
     loopback set is recorded. If dummy is refused or any check fails, r3.1 is a no-go, and this note comes back
     revised (for example A2).
3. The implementation PR (draft), with review rounds as for PR #41. It covers `netns_lo_up.py`, a shared netlink
   module, `ci_isolation_check.py`, `emulator_runner.py` (browser preflight and the `net` head), `qa_report.py`, tests,
   `integration_qa.sh` (Q-A asserts I10, I10r, I11, I16 and the preflight), and docs.
4. Isolated root integration on the hosted VM (diagnostic, then full), as for PR #41.
5. The owner's merge.
6. **Hosted re-qualification (R7):**
   - `qa:sdk_offline` rev 5 (12 checks, including online);
   - **P1, P2 and P3** regressions;
   - then a **Q5a re-run** on a new request with the **same manifest: all 10 suites and all 618 checks required**, with
     nothing relaxed.

## 7. Questions settled in rev 2

- **Fail closed** if anything in §3.1 or §3.3 fails (agreed in review). There's no fallback to loopback only.
- **`/32`** (agreed): it keeps every table free of routes through `qa0` except its own local host route.
- **One fixed environment** (agreed): "online" isn't a per-request option.

## 8. rev 3 clarifications (review 7738273405)

### 8.1 R1: every route must be explicitly classified (no learning at runtime)

- A route PASSes only if it matches **one explicit class tuple** (family, table, type, dst/len, scope, protocol, `RTA_OIF`,
  flags) in a **reviewed constant allowlist**. Anything else FAILs, whatever its type.
- **Routes with no `RTA_OIF` FAIL**, as does any route carrying `RTA_GATEWAY`, `RTA_VIA`, `RTA_MULTIPATH`, `RTA_NH_ID`,
  `RTA_ENCAP` or `RTA_ENCAP_TYPE`.
- **Nexthop objects:** an `RTM_GETNEXTHOP` dump must be empty. `EOPNOTSUPP` (no nexthop support in the kernel) is
  accepted and recorded as `nexthops: "unsupported"`. Any other error FAILs.
- **Where the allowlist comes from:** the hosted probe (§6 step 2) only **records** the kernel's routes. That record is
  then reviewed independently (ChatGPT) and approved by the owner, and only then written into the implementation as a
  constant. **The runner never trusts or learns observed routes at runtime.** A kernel that produces a route outside the
  constant FAILs until a reviewed change adds it.
- **Policy rules:** the same approach, as exact tuples for the kernel defaults, with every rule attribute classified.

### 8.2 R3: identity, file descriptors and raw sockets

- **Namespace owner:** before the drop, the trusted root setup records the `(st_dev, st_ino)` of its own
  `/proc/self/ns/user`, using `fstat` on an `O_RDONLY|O_CLOEXEC` fd. That's the host user namespace, because `ci_run.sh`
  doesn't create a user namespace. The value goes into the root-owned, read-only `isolation.json` parameters for this
  step.
  - I16 calls `ioctl(fd_of(/proc/self/ns/net), NS_GET_USERNS)`, `fstat`s the returned fd, and requires the
    `(st_dev, st_ino)` to equal that trusted value. It also requires the same for the sandbox's own `/proc/self/ns/user`.
  - **Any `ioctl` or `fstat` error FAILs.** It isn't UNVERIFIED, because I16 is required.
- **File descriptors at the real exec boundary:** `ci_run.sh` closes fd 4 and then `exec`s the workload. The **first
  trusted code of the workload** (`emulator_runner.py qa`, before it opens anything) lists `/proc/self/fd`. It requires
  exactly `{0, 1, 2}` plus the fd of the listing itself, with **no socket, pipe to an unknown peer, or unexpected file**,
  and records the result in `net.fds` (see §8.4).
- **Raw and ICMP sockets:** I16 requires `EPERM` (or `EACCES` for ICMP datagram sockets) for each of:
  - `AF_PACKET` `SOCK_RAW`;
  - `AF_INET` `SOCK_RAW` (`IPPROTO_RAW` and `IPPROTO_ICMP`);
  - `AF_INET6` `SOCK_RAW` (`IPPROTO_RAW` and `IPPROTO_ICMPV6`);
  - `AF_INET` and `AF_INET6` `SOCK_DGRAM` ICMP "ping" sockets. The namespace's `net.ipv4.ping_group_range` must exclude
    the sandbox gid, and is read back.

  Any of these that **succeeds FAILs**, and any other errno is UNVERIFIED, which counts as a failure for I16.

### 8.3 R4: netlink, precisely

- **Sender identity:**
  - the `sockaddr_nl` returned by `recvfrom` must have `nl_family == AF_NETLINK`, `nl_pid == 0` (the kernel) and
    `nl_groups == 0`;
  - each message header's `nlmsg_pid` must equal **our socket's port id**, as reported by `getsockname` after `bind`;
  - each message header's `nlmsg_seq` must equal the request's sequence number.
- **Acknowledgements:** an `NLMSG_ERROR` carries the original request header, which must match the request's
  `nlmsg_type`, `nlmsg_seq` and `nlmsg_pid`. `error == 0` is the ACK, and anything else FAILs. Extended ACK attributes,
  if present, are length-checked and recorded, and never trusted.
- **Dump end:** the `NLMSG_DONE` payload is an `int` that must be present and `0`. A non-zero value or a missing payload
  FAILs.
- **Attributes:** each message type (`RTM_NEWLINK`, `RTM_NEWADDR`, `RTM_NEWROUTE`, `RTM_NEWRULE`, `RTM_NEWNEXTHOP`) has a
  **reviewed attribute allowlist**, split into "known harmless" (for example statistics and cache info) and
  "classified" (attributes whose values the class tuples check).
  - **Any attribute type not on the list FAILs**, including nested `IFLA_LINKINFO`/`IFLA_INFO_DATA` and
    `IFLA_AF_SPEC` contents.
  - The lists are built from the hosted probe's record (§6 step 2), and reviewed like the route allowlist (§8.1).

### 8.4 Browser preflight: process cleanup and the failure evidence schema

- **Process cleanup:**
  - the preflight browser runs in a **new session** (`start_new_session=True`), with a fresh `--user-data-dir` under the
    sandbox's tmp, and no inherited fds beyond 0, 1, 2 (`close_fds`);
  - the deadline is 30 s; output is capped at 4 KiB and read through a pipe that's closed afterwards;
  - when it ends, for whatever reason: `killpg(SIGTERM)`, 5 s, `killpg(SIGKILL)`, reap, then check that **no process
    of that session remains** (`/proc/*/stat` session id); the profile directory is then removed;
  - any survivor makes it `preflight: "cleanup_failed"`, and the run stops (INCOMPLETE). The step's existing cleanup
    verification still runs afterwards as before.
- **Evidence schema (QAREC head `net`), always present in offline QA runs:**
  - `{"status": "ok", "facts": {...observed I10/I10r/I16 values and `fds`...}, "browser_online": true}`, or
  - `{"status": "failed", "stage": "setup"|"isolation"|"fds"|"preflight"|"cleanup_failed", "reason": <enum>,
    "browser_online": true|false|null}`.
- **The runner starts suites only when** `status == "ok"` and `browser_online is true`.
- **`qa_report.py`:**
  - a head **without** `net`, with an unknown shape, with `status != "ok"`, or with `browser_online !== true` can
    **never** be class PASS. At most it's INCOMPLETE, and the report shows the stage and reason;
  - a head with `status: "failed"` **and** any step record is refused as inconsistent (suites can't have run);
  - a missing or false `net` therefore **can't turn an INCOMPLETE into a PASS**, and is covered by `test_qa_tools`
    cases for each shape.
