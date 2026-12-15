"""Offline tests for the r3.1 probe (design rev 3 §5): fake kernel replies and injected tables. No network, no root.
Run: python3 -I acceptance/test_r31.py
"""
import errno, os, socket, struct, sys, unittest
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r31_netlink as N
import r31_probe as P

PORT = 4242


def msg(ty, flags, seq, payload=b"", pid=PORT, length=None):
    ln = N.HDR.size + len(payload) if length is None else length
    raw = N.HDR.pack(ln, ty, flags, seq, pid) + payload
    return raw + b"\0" * (((len(raw) + 3) & ~3) - len(raw))


def ack(req_ty, seq, err=0, pid=PORT):
    return msg(N.NLMSG_ERROR, 0, seq, struct.pack("=i", err) + N.HDR.pack(16, req_ty, 5, seq, pid))


def done(seq, status=0, pid=PORT):
    return msg(N.NLMSG_DONE, N.F_MULTI, seq, struct.pack("=i", status), pid=pid)


class FakeSock:
    """Replays datagrams; each item is (bytes, msg_flags, address) or a callable(seq) -> such a tuple."""
    def __init__(self, script): self.script, self.sent, self.timeout = list(script), [], None
    def settimeout(self, t): self.timeout = t
    def sendto(self, data, addr): self.sent.append(data)
    def recvmsg(self, n):
        if not self.script: raise socket.timeout()
        item = self.script.pop(0)
        if callable(item): item = item(self.seq())
        data, flags, addr = item
        return data, [], flags, addr
    def seq(self): return N.HDR.unpack_from(self.sent[-1], 0)[3]
    def close(self): pass


def nl_with(script):
    nl = N.Netlink.__new__(N.Netlink)
    nl.s, nl.port, nl.seq = FakeSock(script), PORT, 100
    return nl


def ok(d): return (d, 0, (0, 0))


class NetlinkStrictness(unittest.TestCase):
    def dump(self, script):
        return N.links(nl_with(script))

    def test_good_dump(self):
        body = N.IFINFO.pack(0, 772, 1, 9, 0) + N.attr(N.IFLA_IFNAME, b"lo\0")
        r = self.dump([lambda s: ok(msg(N.RTM_NEWLINK, N.F_MULTI, s, body) + done(s))])
        self.assertEqual(r[0]["index"], 1)

    def test_wrong_sequence(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(done(s + 1))])

    def test_wrong_port(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(done(s, pid=PORT + 1))])

    def test_sender_not_kernel(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: (done(s), 0, (1234, 0))])

    def test_sender_groups(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: (done(s), 0, (0, 1))])

    def test_truncated_datagram(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: (done(s), socket.MSG_TRUNC, (0, 0))])

    def test_length_overrun(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(msg(N.NLMSG_DONE, N.F_MULTI, s, b"\0" * 4, length=64))])

    def test_short_header(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(b"\x10\x00\x00\x00\x03\x00")])

    def test_length_below_header(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(msg(N.NLMSG_DONE, N.F_MULTI, s, b"\0" * 4, length=8))])

    def test_missing_done_times_out(self):
        body = N.IFINFO.pack(0, 772, 1, 9, 0)
        old = N.DEADLINE; N.DEADLINE = 0.2
        try:
            with self.assertRaises(N.NLError): self.dump([lambda s: ok(msg(N.RTM_NEWLINK, N.F_MULTI, s, body))])
        finally: N.DEADLINE = old

    def test_dump_interrupted(self):
        body = N.IFINFO.pack(0, 772, 1, 9, 0)
        with self.assertRaises(N.NLError):
            self.dump([lambda s: ok(msg(N.RTM_NEWLINK, N.F_MULTI | N.F_DUMP_INTR, s, body) + done(s))])

    def test_done_positive_status(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(done(s, 5))])

    def test_done_without_status(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(msg(N.NLMSG_DONE, N.F_MULTI, s))])

    def test_done_negative_is_kernel_errno(self):
        with self.assertRaises(OSError) as c: self.dump([lambda s: ok(done(s, -errno.EAFNOSUPPORT))])
        self.assertEqual(c.exception.errno, errno.EAFNOSUPPORT)

    def test_rules_unsupported_family_recorded(self):
        self.assertEqual(N.rules(nl_with([lambda s: ok(done(s, -errno.EAFNOSUPPORT))]), socket.AF_INET6), "unsupported")

    def test_unexpected_type_in_dump(self):
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(msg(N.RTM_NEWROUTE, N.F_MULTI, s, b"\0" * 12) + done(s))])

    def test_reply_without_multi_in_dump(self):
        body = N.IFINFO.pack(0, 772, 1, 9, 0)
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(msg(N.RTM_NEWLINK, 0, s, body) + done(s))])

    def test_too_many_datagrams(self):
        body = N.IFINFO.pack(0, 772, 1, 9, 0)
        with self.assertRaises(N.NLError):
            self.dump([lambda s: ok(msg(N.RTM_NEWLINK, N.F_MULTI, s, body))] * (N.MAX_DGRAMS + 1))

    def test_attribute_overrun(self):
        body = N.IFINFO.pack(0, 772, 1, 9, 0) + struct.pack("=HH", 40, N.IFLA_IFNAME) + b"lo\0\0"
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(msg(N.RTM_NEWLINK, N.F_MULTI, s, body) + done(s))])

    def test_attribute_length_below_header(self):
        body = N.IFINFO.pack(0, 772, 1, 9, 0) + struct.pack("=HH", 2, N.IFLA_IFNAME)
        with self.assertRaises(N.NLError): self.dump([lambda s: ok(msg(N.RTM_NEWLINK, N.F_MULTI, s, body) + done(s))])

    def test_ack_ok(self):
        N.set_up(nl_with([lambda s: ok(ack(N.RTM_NEWLINK, s))]), 2)

    def test_ack_error_is_oserror(self):
        with self.assertRaises(OSError) as c: N.create_dummy(nl_with([lambda s: ok(ack(N.RTM_NEWLINK, s, -errno.EOPNOTSUPP))]), "qa0")
        self.assertEqual(c.exception.errno, errno.EOPNOTSUPP)

    def test_ack_for_other_request_type(self):
        with self.assertRaises(N.NLError): N.set_up(nl_with([lambda s: ok(ack(N.RTM_NEWADDR, s))]), 2)

    def test_ack_embedded_seq_mismatch(self):
        def bad(s): return ok(msg(N.NLMSG_ERROR, 0, s, struct.pack("=i", 0) + N.HDR.pack(16, N.RTM_NEWLINK, 5, s + 9, PORT)))
        with self.assertRaises(N.NLError): N.set_up(nl_with([bad]), 2)

    def test_ack_embedded_pid_mismatch(self):
        def bad(s): return ok(msg(N.NLMSG_ERROR, 0, s, struct.pack("=i", 0) + N.HDR.pack(16, N.RTM_NEWLINK, 5, s, PORT + 1)))
        with self.assertRaises(N.NLError): N.set_up(nl_with([bad]), 2)

    def test_two_messages_for_ack(self):
        with self.assertRaises(N.NLError): N.set_up(nl_with([lambda s: ok(ack(N.RTM_NEWLINK, s) + ack(N.RTM_NEWLINK, s))]), 2)

    def test_route_get_unreachable(self):
        k, v = N.route_get(nl_with([lambda s: ok(ack(N.RTM_GETROUTE, s, -errno.ENETUNREACH))]), socket.AF_INET, "1.1.1.1")
        self.assertEqual((k, v), ("error", "ENETUNREACH"))

    def test_route_get_ack_zero_is_not_a_reply(self):
        with self.assertRaises(N.NLError): N.route_get(nl_with([lambda s: ok(ack(N.RTM_GETROUTE, s, 0))]), socket.AF_INET, "1.1.1.1")

    def test_route_get_route(self):
        body = N.RTMSG.pack(2, 32, 0, 0, 254, 2, 0, 1, 0) + N.attr(N.RTA_OIF, struct.pack("=i", 2))
        k, v = N.route_get(nl_with([lambda s: ok(msg(N.RTM_NEWROUTE, 0, s, body))]), socket.AF_INET, "1.1.1.1")
        self.assertEqual((k, v["type"]), ("route", 1))


def route(fam_key, table, ty, dst_len, oif=None, dst=None, extra=()):
    a = []
    if oif is not None: a.append([N.RTA_OIF, False, struct.pack("=i", oif).hex()])
    if dst is not None: a.append([N.RTA_DST, False, dst.hex()])
    a += [[t, False, "00000000"] for t in extra]
    return {"family": 2, "dst_len": dst_len, "src_len": 0, "tos": 0, "table": table, "protocol": 2, "scope": 0,
            "type": ty, "flags": 0, "attrs": a}


QA0 = 2
GOOD_LOCAL = route("routes4", 255, P.RT_LOCAL, 32, QA0, socket.inet_aton("192.0.2.1"))
LO = [route("routes4", 255, P.RT_LOCAL, 8, 1, socket.inet_aton("127.0.0.0")),
      route("routes4", 255, 3, 32, 1, socket.inet_aton("127.255.255.255"))]


class RouteFindings(unittest.TestCase):
    def find(self, r4, r6=()):
        return P.route_findings({"routes4": list(r4), "routes6": list(r6)}, QA0)

    def test_clean(self):
        f, via, good = self.find(LO + [GOOD_LOCAL]); self.assertEqual(f, []); self.assertTrue(good)

    def test_gateway(self):
        f, _, _ = self.find(LO + [GOOD_LOCAL, route("routes4", 254, 1, 24, 1, extra=[P.RTA_GATEWAY])])
        self.assertTrue(any(x[1] == "forbidden attributes" for x in f))

    def test_each_forbidden_attribute(self):
        for t in P.BAD_RTA:
            f, _, _ = self.find(LO + [GOOD_LOCAL, route("routes4", 254, 1, 24, 1, extra=[t])])
            self.assertTrue(f, t)

    def test_default_route(self):
        f, _, _ = self.find(LO + [GOOD_LOCAL, route("routes4", 254, P.RT_UNICAST, 0, 1)])
        self.assertTrue(any(x[1] == "default route" for x in f))

    def test_route_without_oif(self):
        f, _, _ = self.find(LO + [GOOD_LOCAL, route("routes4", 254, P.RT_UNREACHABLE, 8)])
        self.assertTrue(any(x[1] == "route without an output interface" for x in f))

    def test_extra_route_via_qa0(self):
        _, _, good = self.find(LO + [GOOD_LOCAL, route("routes4", 254, P.RT_UNICAST, 24, QA0, socket.inet_aton("192.0.2.0"))])
        self.assertFalse(good)

    def test_ipv6_route_via_qa0(self):
        _, _, good = self.find(LO + [GOOD_LOCAL], [route("routes6", 254, P.RT_UNICAST, 64, QA0)])
        self.assertFalse(good)

    def test_qa0_local_route_missing(self):
        _, _, good = self.find(LO); self.assertFalse(good)

    def test_qa0_local_route_wrong_table(self):
        _, _, good = self.find(LO + [route("routes4", 254, P.RT_LOCAL, 32, QA0, socket.inet_aton("192.0.2.1"))])
        self.assertFalse(good)


if __name__ == "__main__":
    unittest.main(verbosity=1)
