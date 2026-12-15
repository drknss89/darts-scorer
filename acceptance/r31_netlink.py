"""Strict, stdlib-only rtnetlink client for the r3.1 hosted probe (design rev 3, §3.1 and §8.3).

Record-only discovery: this module reads and writes the namespace's network configuration with strict framing checks,
and returns every attribute it sees (type and raw bytes) so the probe can RECORD the kernel's tables. It does not
certify isolation by itself; that is the probe's provisional checks plus a later reviewed allowlist (§8.1).

Strictness (every request):
  * one socket, bound with nl_pid 0 (kernel-assigned); our port id is read back with getsockname();
  * every datagram comes from the kernel: recvmsg() address tuple (nl_pid, nl_groups) must be (0, 0);
  * recvmsg() msg_flags must not contain MSG_TRUNC (a datagram larger than the buffer would be cut);
  * each header: nlmsg_len >= 16 and within the datagram; nlmsg_seq == request seq; nlmsg_pid == our port id;
  * acked requests: exactly one NLMSG_ERROR whose embedded header matches the request's type/seq/pid; error 0 = ACK;
  * dumps: NLM_F_MULTI parts, ending in NLMSG_DONE whose int status is present: 0 = done, negative = the kernel's\n    errno for the dump (raised as OSError), positive = framing error; NLM_F_DUMP_INTR fails;
    only the expected reply type (or NLMSG_ERROR/DONE) may appear;
  * bounds: 64 KiB per datagram, at most 256 datagrams and 1 MiB per request, 5 s total deadline per request;
  * every attribute length is checked before use; nested attributes are parsed with the same checks.
Any violation raises NLError (callers fail closed).
"""
import errno, os, socket, struct, time

NLMSG_ERROR, NLMSG_DONE = 2, 3
RTM_NEWLINK, RTM_GETLINK, RTM_NEWADDR, RTM_GETADDR = 16, 18, 20, 22
RTM_NEWROUTE, RTM_GETROUTE, RTM_NEWRULE, RTM_GETRULE = 24, 26, 32, 34
RTM_NEWNEXTHOP, RTM_GETNEXTHOP = 104, 106
F_REQUEST, F_MULTI, F_ACK, F_DUMP_INTR = 0x1, 0x2, 0x4, 0x10
F_DUMP, F_EXCL, F_CREATE = 0x300, 0x200, 0x400
F_CAPPED, F_ACK_TLVS = 0x100, 0x200          # flags on NLMSG_ERROR replies
NLA_F_NESTED, NLA_TYPE_MASK = 0x8000, 0x3FFF
HDR = struct.Struct("=IHHII")
BUF, MAX_DGRAMS, MAX_BYTES, DEADLINE = 65536, 256, 1 << 20, 5.0
IFF_UP = 0x1
IFLA_IFNAME, IFLA_LINKINFO, IFLA_INFO_KIND = 3, 18, 1
IFA_ADDRESS, IFA_LOCAL = 1, 2
RTA_DST, RTA_OIF = 1, 4


class NLError(Exception):
    pass


def _align(n): return (n + 3) & ~3


def attrs(buf, start=0):
    """-> list of (type, nested_flag, payload bytes); strict lengths."""
    out, i = [], start
    while i < len(buf):
        if len(buf) - i < 4: raise NLError("attribute header truncated")
        ln, ty = struct.unpack_from("=HH", buf, i)
        if ln < 4 or i + ln > len(buf): raise NLError("attribute length out of bounds")
        out.append((ty & NLA_TYPE_MASK, bool(ty & NLA_F_NESTED), bytes(buf[i + 4:i + ln])))
        i += _align(ln)
    return out


def attr(ty, payload, nested=False):
    ln = 4 + len(payload)
    return struct.pack("=HH", ln, ty | (NLA_F_NESTED if nested else 0)) + payload + b"\0" * (_align(ln) - ln)


class Netlink:
    def __init__(self):
        self.s = socket.socket(socket.AF_NETLINK, socket.SOCK_RAW | socket.SOCK_CLOEXEC, socket.NETLINK_ROUTE)
        self.s.bind((0, 0))
        pid, groups = self.s.getsockname()
        if groups != 0 or pid == 0: raise NLError("unexpected local netlink address")
        self.port = pid
        self.seq = int.from_bytes(os.urandom(2), "little") + 1

    def close(self): self.s.close()

    def _recv(self, deadline, state):
        left = deadline - time.monotonic()
        if left <= 0: raise NLError("deadline")
        self.s.settimeout(left)
        try: data, anc, flags, addr = self.s.recvmsg(BUF)
        except socket.timeout: raise NLError("deadline")
        if flags & socket.MSG_TRUNC: raise NLError("datagram truncated")
        if anc: raise NLError("unexpected ancillary data")
        if not (isinstance(addr, tuple) and len(addr) == 2 and addr == (0, 0)): raise NLError("sender is not the kernel")
        state["n"] += 1; state["bytes"] += len(data)
        if state["n"] > MAX_DGRAMS or state["bytes"] > MAX_BYTES: raise NLError("reply too large")
        msgs, i = [], 0
        while i < len(data):
            if len(data) - i < HDR.size: raise NLError("header truncated")
            ln, ty, fl, seq, pid = HDR.unpack_from(data, i)
            if ln < HDR.size or i + ln > len(data): raise NLError("message length out of bounds")
            if seq != state["seq"] or pid != self.port: raise NLError("sequence or port mismatch")
            msgs.append((ty, fl, data[i + HDR.size:i + ln]))
            i += _align(ln)
        return msgs

    def _send(self, ty, flags, body):
        self.seq = (self.seq % 0xFFFFFFF0) + 1
        msg = HDR.pack(HDR.size + len(body), ty, flags, self.seq, self.port) + body
        self.s.sendto(msg, (0, 0))
        return self.seq

    def _check_error(self, payload, ty, seq, eflags=0):
        """NLMSG_ERROR payload: int error, the original request (whole, or only its header when NLM_F_CAPPED), then
        extended-ACK attributes only when NLM_F_ACK_TLVS; every length bounded, nothing else allowed."""
        if len(payload) < 4 + HDR.size: raise NLError("NLMSG_ERROR truncated")
        err = struct.unpack_from("=i", payload, 0)[0]
        oln, oty, ofl, oseq, opid = HDR.unpack_from(payload, 4)
        if oty != ty or oseq != seq or opid != self.port: raise NLError("ack does not match the request")
        if oln < HDR.size: raise NLError("embedded request length invalid")
        orig = HDR.size if eflags & F_CAPPED else oln
        if 4 + orig > len(payload): raise NLError("embedded request out of bounds")
        rest = payload[min(4 + _align(orig), len(payload)):]
        if eflags & F_ACK_TLVS: attrs(rest)                       # bounds-checked; recorded nowhere, never trusted
        elif rest.strip(b"\0"): raise NLError("unexpected bytes after the embedded request")
        return err
    def request(self, ty, body, flags=0):
        """Acked request -> None on ACK; raises OSError(errno) on a kernel error, NLError on framing problems."""
        seq = self._send(ty, F_REQUEST | F_ACK | flags, body)
        state = {"seq": seq, "n": 0, "bytes": 0}; deadline = time.monotonic() + DEADLINE
        msgs = self._recv(deadline, state)
        if len(msgs) != 1 or msgs[0][0] != NLMSG_ERROR: raise NLError("expected exactly one acknowledgement")
        err = self._check_error(msgs[0][2], ty, seq, msgs[0][1])
        if err != 0: raise OSError(-err, os.strerror(-err))

    def get(self, ty, body, reply_ty):
        """Single-reply GET (e.g. RTM_GETROUTE lookup) -> payload, or raises OSError(errno) for a kernel error."""
        seq = self._send(ty, F_REQUEST, body)
        state = {"seq": seq, "n": 0, "bytes": 0}; deadline = time.monotonic() + DEADLINE
        msgs = self._recv(deadline, state)
        if len(msgs) != 1: raise NLError("expected exactly one reply")
        mty, fl, payload = msgs[0]
        if mty == NLMSG_ERROR:
            err = self._check_error(payload, ty, seq, fl)
            if err == 0: raise NLError("acknowledgement where a reply was expected")
            raise OSError(-err, os.strerror(-err))
        if mty != reply_ty or fl & F_MULTI: raise NLError("unexpected reply type")
        return payload

    def dump(self, ty, body, reply_ty):
        seq = self._send(ty, F_REQUEST | F_DUMP, body)
        state = {"seq": seq, "n": 0, "bytes": 0}; deadline = time.monotonic() + DEADLINE
        out = []
        while True:
            msgs = self._recv(deadline, state)
            for k, (mty, fl, payload) in enumerate(msgs):
                if fl & F_DUMP_INTR: raise NLError("dump interrupted (table changed)")
                if mty in (NLMSG_DONE, NLMSG_ERROR) and k != len(msgs) - 1: raise NLError("messages after the end of the dump")
                if mty == NLMSG_DONE:
                    if len(payload) < 4: raise NLError("NLMSG_DONE without status")
                    st = struct.unpack_from("=i", payload, 0)[0]
                    if st < 0: raise OSError(-st, os.strerror(-st))        # the dump itself failed (kernel errno)
                    if st != 0: raise NLError("bad NLMSG_DONE status")
                    return out
                if mty == NLMSG_ERROR:
                    err = self._check_error(payload, ty, seq, fl)
                    raise OSError(-err, os.strerror(-err)) if err else NLError("acknowledgement inside a dump")
                if mty != reply_ty or not fl & F_MULTI: raise NLError("unexpected message in dump")
                out.append(payload)


IFINFO = struct.Struct("=BxHiII"); IFADDR = struct.Struct("=BBBBI"); RTMSG = struct.Struct("=BBBBBBBBI")
NHMSG = struct.Struct("=BBBBI")


def _rec(fixed_names, fixed, payload, hdr):
    d = dict(zip(fixed_names, fixed))
    d["attrs"] = [[t, n, v.hex()] for t, n, v in attrs(payload, hdr)]
    return d


def links(nl):
    out = []
    for p in nl.dump(RTM_GETLINK, IFINFO.pack(socket.AF_UNSPEC, 0, 0, 0, 0), RTM_NEWLINK):
        if len(p) < IFINFO.size: raise NLError("ifinfomsg truncated")
        out.append(_rec(("family", "type", "index", "flags", "change"), IFINFO.unpack_from(p), p, IFINFO.size))
    return out


def addrs(nl, family):
    out = []
    for p in nl.dump(RTM_GETADDR, IFADDR.pack(family, 0, 0, 0, 0), RTM_NEWADDR):
        if len(p) < IFADDR.size: raise NLError("ifaddrmsg truncated")
        out.append(_rec(("family", "prefixlen", "flags", "scope", "index"), IFADDR.unpack_from(p), p, IFADDR.size))
    return out


RT_FIELDS = ("family", "dst_len", "src_len", "tos", "table", "protocol", "scope", "type", "flags")


def routes(nl, family):
    out = []
    for p in nl.dump(RTM_GETROUTE, RTMSG.pack(family, 0, 0, 0, 0, 0, 0, 0, 0), RTM_NEWROUTE):
        if len(p) < RTMSG.size: raise NLError("rtmsg truncated")
        out.append(_rec(RT_FIELDS, RTMSG.unpack_from(p), p, RTMSG.size))
    return out


def rules(nl, family):
    """-> list, or "unsupported" when the kernel has no policy routing for this family (EAFNOSUPPORT/EOPNOTSUPP)."""
    out = []
    try: ps = nl.dump(RTM_GETRULE, RTMSG.pack(family, 0, 0, 0, 0, 0, 0, 0, 0), RTM_NEWRULE)
    except OSError as e:
        if e.errno in (errno.EAFNOSUPPORT, errno.EOPNOTSUPP): return "unsupported"
        raise
    for p in ps:
        if len(p) < RTMSG.size: raise NLError("fib_rule_hdr truncated")
        out.append(_rec(("family", "dst_len", "src_len", "tos", "table", "res1", "res2", "action", "flags"),
                        RTMSG.unpack_from(p), p, RTMSG.size))
    return out


def nexthops(nl):
    """-> list, or the string "unsupported" when the kernel has no nexthop objects (EOPNOTSUPP only; design rev 3 §8.1)."""
    try: ps = nl.dump(RTM_GETNEXTHOP, NHMSG.pack(socket.AF_UNSPEC, 0, 0, 0, 0), RTM_NEWNEXTHOP)
    except OSError as e:
        if e.errno == errno.EOPNOTSUPP: return "unsupported"
        raise
    return [_rec(("family", "scope", "protocol", "resvd", "flags"), NHMSG.unpack_from(p), p, NHMSG.size) for p in ps]


def route_get(nl, family, dst):
    """Route lookup for one destination -> ("route", record) or ("error", errno name)."""
    raw = socket.inet_pton(family, dst)
    body = RTMSG.pack(family, len(raw) * 8, 0, 0, 0, 0, 0, 0, 0) + attr(RTA_DST, raw)
    try: p = nl.get(RTM_GETROUTE, body, RTM_NEWROUTE)
    except OSError as e: return "error", errno.errorcode.get(e.errno, str(e.errno))
    if len(p) < RTMSG.size: raise NLError("rtmsg truncated")
    return "route", _rec(RT_FIELDS, RTMSG.unpack_from(p), p, RTMSG.size)


def link_index(nl, name):
    for l in links(nl):
        for t, n, v in l["attrs"]:
            if t == IFLA_IFNAME and bytes.fromhex(v).rstrip(b"\0").decode("ascii", "replace") == name: return l["index"]
    raise NLError("no link named %s" % name)


def set_up(nl, index):
    nl.request(RTM_NEWLINK, IFINFO.pack(socket.AF_UNSPEC, 0, index, IFF_UP, IFF_UP))


def create_dummy(nl, name):
    body = IFINFO.pack(socket.AF_UNSPEC, 0, 0, 0, 0) + attr(IFLA_IFNAME, name.encode() + b"\0") + \
        attr(IFLA_LINKINFO, attr(IFLA_INFO_KIND, b"dummy"), nested=True)
    nl.request(RTM_NEWLINK, body, F_CREATE | F_EXCL)


def add_addr4(nl, index, addr, plen):
    raw = socket.inet_aton(addr)
    body = IFADDR.pack(socket.AF_INET, plen, 0, 0, index) + attr(IFA_LOCAL, raw) + attr(IFA_ADDRESS, raw)
    nl.request(RTM_NEWADDR, body, F_CREATE | F_EXCL)


def snapshot(nl):
    return {"links": links(nl), "addrs4": addrs(nl, socket.AF_INET), "addrs6": addrs(nl, socket.AF_INET6),
            "routes4": routes(nl, socket.AF_INET), "routes6": routes(nl, socket.AF_INET6),
            "rules4": rules(nl, socket.AF_INET), "rules6": rules(nl, socket.AF_INET6), "nexthops": nexthops(nl)}
