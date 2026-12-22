"""D06-C C-1 Rev2 per-run isolation preflight (E-C1-02). Runs inside the SAME namespace and wrapper as the tests,
immediately before them, with no project code. Writes a JSON record; exit 0 only if every check holds, else 4.
usage: python3 -I -S preflight2.py <parent-netns-id> <out.json>"""
import os, sys, json, socket, errno

ALLOWED_ENV = {"PATH", "HOME", "LANG", "TMPDIR"}


def status():
    out = {}
    with open("/proc/self/status", encoding="ascii") as f:
        for line in f:
            k, _, v = line.partition(":")
            if k in ("Uid", "Gid", "Groups", "CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb", "NoNewPrivs"): out[k] = v.split()
    return out


def routes(path):
    try:
        with open(path, encoding="ascii") as f: return [l.split() for l in f.read().splitlines()]
    except OSError as e: return ["unreadable:%s" % errno.errorcode.get(e.errno, e.errno)]


def main(parent_ns, outp):
    st = status(); rec = {"status": st}
    rec["netns"] = os.readlink("/proc/self/ns/net"); rec["parent_netns"] = parent_ns
    rec["userns"] = os.readlink("/proc/self/ns/user"); rec["pidns"] = os.readlink("/proc/self/ns/pid")
    rec["ifaces"] = sorted(os.listdir("/sys/class/net"))
    r4 = routes("/proc/net/route"); r6 = routes("/proc/net/ipv6_route")
    rec["route4"] = r4; rec["route6"] = r6
    socks = []
    for fd in os.listdir("/proc/self/fd"):
        try: tgt = os.readlink("/proc/self/fd/" + fd)
        except OSError: continue
        if tgt.startswith("socket:"): socks.append([fd, tgt])
    rec["inherited_sockets"] = socks
    rec["env_keys"] = sorted(os.environ)
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try: s.connect(("192.0.2.1", 9)); rec["egress"] = "connected"
        except OSError as e: rec["egress"] = errno.errorcode.get(e.errno, str(e.errno))
        finally: s.close()
    except OSError as e: rec["egress"] = "socket:" + errno.errorcode.get(e.errno, str(e.errno))
    caps = [st.get(k, ["?"])[0] for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")]
    v6_nonlo = [x for x in r6 if isinstance(x, list) and len(x) >= 10 and x[9] != "lo"]
    checks = {
        "uid_65534": st.get("Uid") == ["65534"] * 4, "gid_65534": st.get("Gid") == ["65534"] * 4, "no_groups": st.get("Groups", []) == [],
        "caps_zero": all(c == "0000000000000000" for c in caps), "nnp": st.get("NoNewPrivs") == ["1"],
        "netns_differs_from_parent": rec["netns"] != parent_ns and rec["netns"].startswith("net:["),
        "lo_only": rec["ifaces"] == ["lo"],
        "no_ipv4_routes": isinstance(r4, list) and len(r4) <= 1 and (not r4 or r4[0][:1] == ["Iface"]),
        "no_non_lo_ipv6_routes": v6_nonlo == [] and not any(isinstance(x, str) for x in r6),
        "no_inherited_sockets": socks == [], "env_allowlist": set(os.environ) <= ALLOWED_ENV,
        "no_egress": rec["egress"] in ("ENETUNREACH", "EHOSTUNREACH")}
    rec["checks"] = checks; rec["ok"] = all(checks.values())
    with open(outp, "w", encoding="utf-8") as f: json.dump(rec, f, indent=1, sort_keys=True)
    return 0 if rec["ok"] else 4


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
