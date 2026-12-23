"""D06-C C-1 Rev2 attempt-2 per-run isolation preflight (E-C1-02; #27 7935195281 as amended by #27 7935147015,
#42 7935305725 and #27 7935419183). Runs inside the same namespace and wrapper as the tests, before them, with no
project code. Fail closed: anything missing, unreadable, malformed or unknown fails. Sends no packets, makes no DNS
lookup and changes no host configuration. Exit 0 only if every check holds, else 4.
usage: python3 -I -S preflight3.py <parent-netns-id> <scratch-dir> <out.json>"""
import os, sys, json, socket, errno, re

ENV = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "LANG": "C.UTF-8"}
NS_RE = re.compile(r"^net:\[[0-9]+\]$")
ZERO = "0000000000000000"
DEV_H1 = ["Inter-|", "Receive", "|", "Transmit"]
DEV_H2 = [["face"], ["bytes", "packets", "errs", "drop", "fifo", "frame", "compressed", "multicast"],
          ["bytes", "packets", "errs", "drop", "fifo", "colls", "carrier", "compressed"]]
ROUTE_H = ["Iface", "Destination", "Gateway", "Flags", "RefCnt", "Use", "Metric", "Mask", "MTU", "Window", "IRTT"]
HEX = re.compile(r"^[0-9a-fA-F]+$")


def ename(e): return errno.errorcode.get(e, str(e))


def read(path):
    """-> ("ok", text) | ("ENOENT", None) | ("error", errno name)."""
    try:
        with open(path, encoding="ascii") as f: return "ok", f.read()
    except OSError as e: return ("ENOENT", None) if e.errno == errno.ENOENT else ("error", ename(e.errno))
    except UnicodeDecodeError: return "error", "decode"


def status_check(rec):
    st, text = read("/proc/self/status")
    if st != "ok": rec["status_read"] = st; return False
    want = ("Uid", "Gid", "Groups", "CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb", "NoNewPrivs")
    seen = {}
    for line in text.splitlines():
        k, sep, v = line.partition(":")
        if sep and k in want:
            if k in seen: return False                        # duplicate field
            seen[k] = v.split()
    rec["status"] = seen
    if set(seen) != set(want): return False                    # a missing field never defaults
    return (seen["Uid"] == ["65534"] * 4 and seen["Gid"] == ["65534"] * 4 and seen["Groups"] == []
            and all(seen[c] == [ZERO] for c in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")) and seen["NoNewPrivs"] == ["1"])


def dev_names(text):
    """Strict /proc/self/net/dev parse -> list of interface names, or None if malformed."""
    lines = text.split("\n")
    if lines and lines[-1] == "": lines = lines[:-1]
    if len(lines) < 2 or lines[0].split() != DEV_H1: return None
    parts = lines[1].split("|")
    if [p.split() for p in parts] != DEV_H2: return None
    names = []
    for row in lines[2:]:
        name, sep, rest = row.partition(":")
        name = name.strip(); f = rest.split()
        if not sep or not name or len(f) != 16 or not all(x.isdigit() for x in f): return None
        names.append(name)
    return names if len(names) == len(set(names)) else None


def route4_ok(text):
    """Genuinely empty, or exactly the header line with the exact tokens and no records."""
    if text == "": return True, "empty"
    lines = text.split("\n")
    if lines[-1] == "": lines = lines[:-1]
    if len(lines) == 1 and lines[0].split() == ROUTE_H: return True, "header_only"
    return False, "records_or_malformed"


def v6_rows(text, n, iface_at):
    rows = []
    for line in text.split("\n"):
        if line == "": continue
        f = line.split()
        if len(f) != n or not all(HEX.match(x) for x in f[:iface_at]): return None
        rows.append(f[iface_at])
    return rows


def local_connect(fam, addr):
    """No-send UDP connect (route lookup only). -> errno name, or 'connected'."""
    s = socket.socket(fam, socket.SOCK_DGRAM)
    try:
        s.connect(addr); return "connected"
    except OSError as e: return ename(e.errno)
    finally: s.close()


def fd_check(rec):
    """Enumerate /proc/self/fd through our OWN directory fd (identified, skipped); every other readlink must succeed."""
    try: dfd = os.open("/proc/self/fd", os.O_RDONLY | os.O_DIRECTORY)
    except OSError as e: rec["fd_error"] = ename(e.errno); return False
    try:
        kinds, ok = {}, True
        with os.scandir(dfd) as it:                            # links read WHILE the iterator (and its fd copy) is live
            for entry in it:
                name = entry.name
                if name == str(dfd): continue                  # the enumeration's own descriptor
                try: tgt = os.readlink(name, dir_fd=dfd)
                except OSError as e: rec["fd_error"] = ename(e.errno); ok = False; continue
                k = tgt.split(":", 1)[0] if ":" in tgt else ("path" if tgt.startswith("/") else "other")
                kinds[k] = kinds.get(k, 0) + 1
        rec["fd_kinds"] = kinds
        return ok and "socket" not in kinds
    finally: os.close(dfd)


def main(parent_ns, scratch, outp):
    rec, c = {}, {}
    c["status"] = status_check(rec)
    try: own = os.readlink("/proc/self/ns/net")
    except OSError as e: own = "error:" + ename(e.errno)
    rec["netns"], rec["parent_netns"] = own, parent_ns
    c["netns_distinct"] = bool(NS_RE.match(own) and NS_RE.match(parent_ns) and own != parent_ns)
    st, text = read("/proc/self/net/dev"); names = dev_names(text) if st == "ok" else None
    rec["dev_read"], rec["ifaces"] = st if st != "error" else "error:" + text, names
    c["lo_only"] = names == ["lo"]
    st, text = read("/proc/self/net/route"); ok4, how = route4_ok(text) if st == "ok" else (False, st)
    rec["route4"] = how; c["no_ipv4_routes"] = ok4
    s1, t1 = read("/proc/self/net/if_inet6"); s2, t2 = read("/proc/self/net/ipv6_route")
    rec["if_inet6_read"], rec["ipv6_route_read"] = s1 if s1 != "error" else "error:" + t1, s2 if s2 != "error" else "error:" + t2
    prereq = c["netns_distinct"] and c["lo_only"] and c["no_ipv4_routes"]
    if s1 == "ok" and s2 == "ok":
        i6 = v6_rows(t1, 6, 5); r6 = v6_rows(t2, 10, 9)
        rec["ipv6"] = {"mode": "present", "if_inet6": i6, "route_ifaces": sorted(set(r6)) if r6 is not None else None}
        lo6 = i6 is not None and r6 is not None and all(x == "lo" for x in i6) and all(x == "lo" for x in r6)
        if lo6 and prereq:
            try: rec["ipv6"]["connect"] = local_connect(socket.AF_INET6, ("2001:db8::1", 9, 0, 0))
            except OSError as e: rec["ipv6"]["connect"] = "socket:" + ename(e.errno)
        c["ipv6"] = lo6 and prereq and rec["ipv6"].get("connect") in ("ENETUNREACH", "EHOSTUNREACH")
    elif s1 == "ENOENT" and s2 == "ENOENT":
        try:
            s = socket.socket(socket.AF_INET6, socket.SOCK_DGRAM); s.close(); proof = "socket_created"
        except OSError as e: proof = ename(e.errno)
        rec["ipv6"] = {"mode": "files_absent", "af_inet6_socket": proof}
        c["ipv6"] = proof in ("EAFNOSUPPORT", "EPROTONOSUPPORT")
    else:
        rec["ipv6"] = {"mode": "inconsistent"}; c["ipv6"] = False
    if prereq:
        try: rec["egress4"] = local_connect(socket.AF_INET, ("192.0.2.1", 9))
        except OSError as e: rec["egress4"] = "socket:" + ename(e.errno)
    else: rec["egress4"] = "not_probed (prerequisites unverified)"
    c["no_egress4"] = rec["egress4"] in ("ENETUNREACH", "EHOSTUNREACH")
    c["no_inherited_sockets"] = fd_check(rec)
    env = dict(os.environ); rec["env_keys"] = sorted(env)
    c["env_exact"] = (set(env) == set(ENV) | {"TMPDIR"} and all(env[k] == v for k, v in ENV.items())
                      and env["TMPDIR"] == scratch and os.path.isdir(scratch))
    rec["checks"] = c; rec["ok"] = set(c) == {"status", "netns_distinct", "lo_only", "no_ipv4_routes", "ipv6", "no_egress4", "no_inherited_sockets", "env_exact"} and all(v is True for v in c.values())
    with open(outp, "w", encoding="utf-8") as f: json.dump(rec, f, indent=1, sort_keys=True)
    return 0 if rec["ok"] else 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2], sys.argv[3]))
