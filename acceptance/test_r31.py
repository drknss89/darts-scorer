"""Offline tests for the r3.1 probe (design rev 3 §5): fake kernel replies and injected tables. No network, no root.
Run: python3 -I acceptance/test_r31.py
"""
import errno, os, socket, struct, subprocess, sys, unittest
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


def lo_snapshot():
    """A valid loopback-only snapshot (shape of hosted run 49704976996): lo up, 127.0.0.1/8 and ::1/128, local routes
    via lo in table 255, default rules, no nexthops."""
    lo = {"index": 1, "flags": 1, "attrs": [[N.IFLA_IFNAME, False, b"lo\0".hex()]]}
    a4 = {"index": 1, "prefixlen": 8, "attrs": [[N.IFA_LOCAL, False, socket.inet_aton("127.0.0.1").hex()]]}
    a6 = {"index": 1, "prefixlen": 128, "attrs": [[N.IFA_ADDRESS, False, socket.inet_pton(socket.AF_INET6, "::1").hex()]]}
    r4 = [route("routes4", 255, P.RT_LOCAL, 8, 1, socket.inet_aton("127.0.0.0")),
          route("routes4", 255, P.RT_LOCAL, 32, 1, socket.inet_aton("127.0.0.1")),
          route("routes4", 255, 3, 32, 1, socket.inet_aton("127.255.255.255"))]
    r6 = [route("routes6", 255, P.RT_LOCAL, 128, 1, socket.inet_pton(socket.AF_INET6, "::1"))]
    return {"links": [lo], "addrs4": [a4], "addrs6": [a6], "routes4": r4, "routes6": r6, "rules4": [], "rules6": [], "nexthops": []}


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


class Review7740831596(unittest.TestCase):
    """Regression tests for ChatGPT's review 7740831596."""
    def test_browser_requires_exit_zero(self):
        self.assertFalse(P.browser_pass({"outcome": "parsed", "value": True, "exit": 1, "survivors": 0}, True))
        self.assertFalse(P.browser_pass({"outcome": "parsed", "value": True, "exit": None, "survivors": 0}, True))

    def test_browser_requires_no_survivors(self):
        self.assertFalse(P.browser_pass({"outcome": "parsed", "value": True, "exit": 0, "survivors": 1}, True))

    def test_browser_pass(self):
        ok_b = {"outcome": "parsed", "value": False, "exit": 0, "survivors": 0, "profile_removed": True, "main_exited": True,
                "eof": True, "cleanup_errors": [], "teardown_seconds": 0.1, "cleanup_seconds": 0.2}
        self.assertTrue(P.browser_pass(ok_b, False))
        self.assertFalse(P.browser_pass(dict(ok_b, value=0), False))
        self.assertFalse(P.browser_pass(dict(ok_b, main_exited=False), False))
        self.assertFalse(P.browser_pass(dict(ok_b, eof=False), False))
        self.assertFalse(P.browser_pass(dict(ok_b, cleanup_errors=["sweep: RuntimeError"]), False))
        b2 = dict(ok_b); del b2["cleanup_errors"]; self.assertFalse(P.browser_pass(b2, False))

    def test_fds_exact_set(self):
        good = {0: ("chr", "/dev/null rdev=1:3"), 1: ("fifo", "pipe:[11]"), 2: ("fifo", "pipe:[12]")}
        self.assertTrue(P.fds_ok(good))
        self.assertFalse(P.fds_ok({0: ("chr", "/dev/null rdev=1:3"), 1: ("fifo", "pipe:[11]")}))   # missing fd 2
        self.assertFalse(P.fds_ok({**good, 3: ("reg", "/x")}))                            # extra fd
        self.assertFalse(P.fds_ok({**good, 0: ("chr", "/dev/tty")}))                      # wrong stdin
        self.assertFalse(P.fds_ok({**good, 1: ("socket", "socket")}))                     # socket stdout
        self.assertFalse(P.fds_ok({}))

    MATRIX = {"AF_PACKET SOCK_RAW": "EPERM", "AF_INET SOCK_RAW IPPROTO_RAW": "EPERM", "AF_INET SOCK_RAW IPPROTO_ICMP": "EPERM",
              "AF_INET6 SOCK_RAW IPPROTO_RAW": "EPERM", "AF_INET6 SOCK_RAW IPPROTO_ICMPV6": "EPERM",
              "AF_INET SOCK_DGRAM ICMP": "EACCES", "AF_INET6 SOCK_DGRAM ICMPV6": "EACCES"}

    def test_raw_ok(self):
        self.assertIs(P.raw_ok(self.MATRIX, ["1", "0"], 65534), True)

    def test_raw_gid_in_ping_range_fails(self):
        self.assertIs(P.raw_ok(self.MATRIX, ["0", "2147483647"], 65534), False)

    def test_raw_errno_kinds_distinguished(self):
        self.assertIsNone(P.raw_ok(dict(self.MATRIX, **{"AF_INET SOCK_RAW IPPROTO_RAW": "EACCES"}), ["1", "0"], 65534))
        self.assertIsNone(P.raw_ok(dict(self.MATRIX, **{"AF_INET SOCK_DGRAM ICMP": "EPERM"}), ["1", "0"], 65534))

    def test_raw_opened_fails(self):
        self.assertIs(P.raw_ok(dict(self.MATRIX, **{"AF_PACKET SOCK_RAW": "OPENED"}), ["1", "0"], 65534), False)

    def test_raw_unreadable_range_unverified(self):
        self.assertIsNone(P.raw_ok(self.MATRIX, "EACCES", 65534))

    def test_nexthops_einval_is_not_unsupported(self):
        with self.assertRaises(OSError): N.nexthops(nl_with([lambda s: ok(ack(N.RTM_GETNEXTHOP, s, -errno.EINVAL))]))

    def test_nexthops_eopnotsupp_unsupported(self):
        self.assertEqual(N.nexthops(nl_with([lambda s: ok(ack(N.RTM_GETNEXTHOP, s, -errno.EOPNOTSUPP))])), "unsupported")

    def test_message_after_done_fails(self):
        with self.assertRaises(N.NLError): N.links(nl_with([lambda s: ok(done(s) + done(s))]))

    def test_ack_capped_ok(self):
        def capped(s): return ok(msg(N.NLMSG_ERROR, N.F_CAPPED, s, struct.pack("=i", 0) + N.HDR.pack(40, N.RTM_NEWLINK, 5, s, PORT)))
        N.set_up(nl_with([capped]), 2)

    def test_ack_full_request_echo_ok(self):
        def full(s):
            orig = N.HDR.pack(24, N.RTM_NEWLINK, 5, s, PORT) + b"\1" * 8
            return ok(msg(N.NLMSG_ERROR, 0, s, struct.pack("=i", 0) + orig))
        N.set_up(nl_with([full]), 2)

    def test_ack_embedded_length_out_of_bounds(self):
        def bad(s): return ok(msg(N.NLMSG_ERROR, 0, s, struct.pack("=i", 0) + N.HDR.pack(64, N.RTM_NEWLINK, 5, s, PORT)))
        with self.assertRaises(N.NLError): N.set_up(nl_with([bad]), 2)

    def test_ack_trailing_bytes_without_tlv_flag(self):
        def bad(s): return ok(msg(N.NLMSG_ERROR, 0, s, struct.pack("=i", 0) + N.HDR.pack(16, N.RTM_NEWLINK, 5, s, PORT) + b"\x08\x00\x01\x00abcd"))
        with self.assertRaises(N.NLError): N.set_up(nl_with([bad]), 2)

    def test_ack_tlvs_bounds_checked(self):
        def good(s): return ok(msg(N.NLMSG_ERROR, N.F_CAPPED | N.F_ACK_TLVS, s, struct.pack("=i", 0) + N.HDR.pack(16, N.RTM_NEWLINK, 5, s, PORT) + N.attr(1, b"msg\0")))
        N.set_up(nl_with([good]), 2)
        def bad(s): return ok(msg(N.NLMSG_ERROR, N.F_CAPPED | N.F_ACK_TLVS, s, struct.pack("=i", 0) + N.HDR.pack(16, N.RTM_NEWLINK, 5, s, PORT) + struct.pack("=HH", 40, 1)))
        with self.assertRaises(N.NLError): N.set_up(nl_with([bad]), 2)

    def results(self, phase, verdict="PASS"):
        return [[i, verdict, {}] for i in P.ids_for(phase)]

    def test_valid_check_schema(self):
        self.assertTrue(P.valid_check({"phase": "after", "results": self.results("after")}, "after"))
        self.assertFalse(P.valid_check({"phase": "before", "results": self.results("after")}, "after"))
        self.assertFalse(P.valid_check({"phase": "after", "results": self.results("after")[:-1]}, "after"))
        self.assertFalse(P.valid_check({"phase": "after", "results": self.results("after"), "x": 1}, "after"))
        self.assertFalse(P.valid_check({"phase": "after", "results": self.results("after", "OK")}, "after"))
        self.assertFalse(P.valid_check({"phase": "after", "results": list(reversed(self.results("after")))}, "after"))

    SNAP = {"links": [{"index": 1}], "addrs4": [], "addrs6": [], "routes4": [{"type": 2}], "routes6": [], "rules4": [], "rules6": "unsupported", "nexthops": []}

    def rec(self, **kw):
        r = {"kernel": "k", "trusted_userns": "4:1", "pid_ns": "pid:[4026532000]", "snapshot_lo_only": dict(self.SNAP), "snapshot_qa0": dict(self.SNAP),
             "initial": [[i, "PASS", {}] for i in P.INIT_IDS],
             "dummy": {"created": True, "ipv6_disabled": True}, "provisional": [[i, "PASS", {}] for i in P.PROV_IDS],
             "check_lo_only": {"phase": "before", "results": self.results("before")},
             "check_qa0": {"phase": "after", "results": self.results("after")}}
        r.update(kw); return r

    def test_verdict_ok(self):
        self.assertEqual(P.verdict_of(self.rec()), 0)

    def test_verdict_rejects_incomplete_record(self):
        self.assertEqual(P.verdict_of(self.rec(check_qa0=None)), 2)
        self.assertEqual(P.verdict_of(self.rec(provisional=[[i, "PASS", {}] for i in P.PROV_IDS[:-1]])), 2)
        self.assertEqual(P.verdict_of(self.rec(check_qa0={"phase": "after", "results": self.results("after")[1:]})), 2)
        self.assertEqual(P.verdict_of({"dummy": {"created": True}}), 2)
        self.assertEqual(P.verdict_of(self.rec(snapshot_qa0=None)), 2)
        self.assertEqual(P.verdict_of(self.rec(dummy={"created": False, "errno": "EOPNOTSUPP"})), 2)

    def test_verdict_fail_and_unverified(self):
        r = self.rec(); r["check_qa0"]["results"][2][1] = "FAIL"; self.assertEqual(P.verdict_of(r), 1)
        r = self.rec(); r["check_lo_only"]["results"][0][1] = "UNVERIFIED"; self.assertEqual(P.verdict_of(r), 2)
        r = self.rec(); r["check_lo_only"]["results"] = [["check process", "FAIL", "rc=1"]]; self.assertEqual(P.verdict_of(r), 1)


class Review7741303496(unittest.TestCase):
    """Regression tests for ChatGPT's review 7741303496."""
    T = Review7740831596

    def test_verdict_requires_both_snapshots(self):
        r = self.T.rec(self.T()); del r["snapshot_lo_only"]; self.assertEqual(P.verdict_of(r), 2)
        r = self.T.rec(self.T(), snapshot_qa0={"links": []}); self.assertEqual(P.verdict_of(r), 2)

    def test_verdict_exact_top_level_keys(self):
        self.assertEqual(P.verdict_of(self.T.rec(self.T(), extra=1)), 2)

    def test_verdict_checks_phase_via_valid_check(self):
        r = self.T.rec(self.T()); r["check_qa0"]["phase"] = "before"; self.assertEqual(P.verdict_of(r), 2)

    def test_verdict_requires_ipv6_disabled(self):
        self.assertEqual(P.verdict_of(self.T.rec(self.T(), dummy={"created": True, "ipv6_disabled": False})), 2)

    def test_fail_wins_over_incomplete(self):
        r = self.T.rec(self.T()); r["check_lo_only"]["results"][1][1] = "FAIL"; del r["snapshot_qa0"]
        self.assertEqual(P.verdict_of(r), 1)
        self.assertEqual(P.combine(1, 2), 1); self.assertEqual(P.combine(2, 1), 1); self.assertEqual(P.combine(0, 2), 2)
        self.assertEqual(P.combine(0, 0), 0); self.assertEqual(P.combine(0, 9), 2)

    def test_raw_empty_matrix_fails(self):
        self.assertIs(P.raw_ok({}, ["1", "0"], 65534), False)

    def test_raw_missing_or_extra_kind_fails(self):
        m = dict(self.T.MATRIX); del m["AF_PACKET SOCK_RAW"]; self.assertIs(P.raw_ok(m, ["1", "0"], 65534), False)
        self.assertIs(P.raw_ok(dict(self.T.MATRIX, extra="EPERM"), ["1", "0"], 65534), False)

    def test_ack_trailing_zero_bytes_without_tlv_flag(self):
        def bad(s): return ok(msg(N.NLMSG_ERROR, 0, s, struct.pack("=i", 0) + N.HDR.pack(16, N.RTM_NEWLINK, 5, s, PORT) + b"\0" * 4))
        with self.assertRaises(N.NLError): N.set_up(nl_with([bad]), 2)

    def test_pipe_identity_checked_by_parent(self):
        good = {0: ("chr", "/dev/null rdev=1:3"), 1: ("fifo", "pipe:[11]"), 2: ("fifo", "pipe:[12]")}
        self.assertTrue(P.fds_ok(good, ("pipe:[11]", "pipe:[12]")))
        self.assertFalse(P.fds_ok(good, ("pipe:[11]", "pipe:[99]")))
        self.assertFalse(P.fds_ok(good, ("pipe:[12]", "pipe:[11]")))

    def test_stdin_must_be_the_null_device(self):
        self.assertFalse(P.fds_ok({0: ("chr", "/dev/null rdev=1:5"), 1: ("fifo", "pipe:[11]"), 2: ("fifo", "pipe:[12]")}))

    def test_browser_requires_profile_removed(self):
        b = {"outcome": "parsed", "value": True, "exit": 0, "survivors": 0, "profile_removed": False}
        self.assertFalse(P.browser_pass(b, True)); del b["profile_removed"]; self.assertFalse(P.browser_pass(b, True))


class Review7742328618(unittest.TestCase):
    """Regression tests for ChatGPT's review 7742328618."""
    T = Review7740831596

    def test_empty_snapshot_rejected(self):
        r = self.T.rec(self.T(), snapshot_qa0=dict(self.T.SNAP, links=[])); self.assertEqual(P.verdict_of(r), 2)
        r = self.T.rec(self.T(), snapshot_lo_only=dict(self.T.SNAP, routes4=[])); self.assertEqual(P.verdict_of(r), 2)

    def test_run_bounded_normal(self):
        rc, out, err, pipes, to = P.run_bounded([sys.executable, "-c", "print('hi')"], 10)
        self.assertEqual((rc, out.strip(), to), (0, b"hi", False)); self.assertTrue(pipes[0].startswith("pipe:["))

    def test_run_bounded_timeout_kills_session(self):
        import time
        t0 = time.monotonic()
        rc, out, err, pipes, to = P.run_bounded([sys.executable, "-c", "import time; time.sleep(60)"], 1, grace=2)
        self.assertTrue(to); self.assertLess(time.monotonic() - t0, 10)

    def test_run_bounded_escaped_descendant_holding_pipes(self):
        """A grandchild that leaves the session and keeps stdout open must not make the parent hang."""
        import time
        code = ("import os,subprocess,sys,time;"
                "subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)'], start_new_session=True);"
                "time.sleep(60)")
        t0 = time.monotonic()
        rc, out, err, pipes, to = P.run_bounded([sys.executable, "-c", code], 1, grace=2)
        self.assertTrue(to); self.assertLess(time.monotonic() - t0, 12)

    def test_timeout_is_no_go_not_pass(self):
        r = self.T.rec(self.T()); r["check_qa0"] = {"phase": "after", "results": [["check process", "UNVERIFIED", "timed out"]]}
        self.assertEqual(P.verdict_of(r), 2)


class OwnerOptionA(unittest.TestCase):
    """Initial-check timeout aborts before any dummy setup or second check (review 7746521296, option A)."""
    SNAP = Review7740831596.SNAP

    def ops(self, before):
        calls = []
        snap_lo = lo_snapshot()
        snap_qa0 = {"links": [], "addrs4": [], "addrs6": [], "routes4": [], "routes6": [], "rules4": [], "rules6": "unsupported", "nexthops": []}
        lo_link = {"index": 1, "flags": 1, "attrs": [[N.IFLA_IFNAME, False, b"lo\0".hex()]]}
        qa0_link = {"index": 2, "flags": 1, "attrs": [[N.IFLA_IFNAME, False, b"qa0\0".hex()],
                                                     [N.IFLA_LINKINFO, True, N.attr(N.IFLA_INFO_KIND, b"dummy").hex()]]}
        snap_qa0["links"] = [lo_link, qa0_link]
        snap_qa0["addrs4"] = [{"index": 1, "prefixlen": 8, "attrs": [[N.IFA_LOCAL, False, socket.inet_aton("127.0.0.1").hex()]]},
                              {"index": 2, "prefixlen": 32, "attrs": [[N.IFA_LOCAL, False, socket.inet_aton("192.0.2.1").hex()]]}]
        snap_qa0["routes4"] = [route("routes4", 255, P.RT_LOCAL, 32, 2, socket.inet_aton("192.0.2.1"))]
        class Fake:
            class NL:
                def close(self): calls.append("close")
            netlink = staticmethod(lambda: Fake.NL())
            userns = staticmethod(lambda: "4:1")
            pidns = staticmethod(lambda: "pid:[4026532000]")
            set_up = staticmethod(lambda nl, i: calls.append(("set_up", i)))
            link_index = staticmethod(lambda nl, name: {"lo": 1, "qa0": 2}[name])
            snapshot = staticmethod(lambda nl: snap_qa0 if any(c == "create_dummy" for c in calls) else snap_lo)
            create_dummy = staticmethod(lambda nl, name: calls.append("create_dummy"))
            add_addr4 = staticmethod(lambda nl, i, a, l: calls.append("add_addr4"))
            disable_ipv6 = staticmethod(lambda name: calls.append("disable_ipv6") or True)
            @staticmethod
            def run_check(chrome, phase, userns):
                calls.append(("check", phase))
                if phase == "before": return before
                return {"phase": "after", "results": [[i, "PASS", {}] for i in P.ids_for("after")]}
        return Fake, calls

    TIMEOUT = {"phase": "before", "results": [["check process", "UNVERIFIED", "timed out after 180s"]]}

    def test_timeout_prevents_dummy_and_second_check(self):
        ops, calls = self.ops(self.TIMEOUT)
        rec, rc = P.inner("/chrome", ops)
        self.assertEqual(rc, 2)
        self.assertNotIn("create_dummy", calls); self.assertNotIn("add_addr4", calls); self.assertNotIn("disable_ipv6", calls)
        self.assertNotIn(("check", "after"), calls); self.assertIn("close", calls)
        self.assertEqual(rec["check_lo_only"], self.TIMEOUT)                    # structured evidence preserved
        self.assertIn("aborted", rec); self.assertNotIn("dummy", rec); self.assertNotIn("check_qa0", rec)

    def test_timeout_record_verdict_nonzero(self):
        ops, _ = self.ops(self.TIMEOUT)
        rec, rc = P.inner("/chrome", ops)
        self.assertEqual(P.verdict_of(rec), 2); self.assertEqual(P.combine(P.verdict_of(rec), rc), 2)

    def test_explicit_fail_still_wins(self):
        before = {"phase": "before", "results": [[i, "PASS", {}] for i in P.ids_for("before")]}
        before["results"][0][1] = "FAIL"
        ops, calls = self.ops(before)
        rec, rc = P.inner("/chrome", ops)
        self.assertEqual(rc, 1); self.assertEqual(P.combine(P.verdict_of(rec), rc), 1)

    def test_normal_path_still_runs_to_the_end(self):
        before = {"phase": "before", "results": [[i, "PASS", {}] for i in P.ids_for("before")]}
        ops, calls = self.ops(before)
        rec, rc = P.inner("/chrome", ops)
        self.assertIn("create_dummy", calls); self.assertIn(("check", "after"), calls)
        self.assertEqual(rec["dummy"], {"created": True, "ipv6_disabled": True})
        self.assertEqual([r[0] for r in rec["provisional"]], P.PROV_IDS)
        self.assertNotIn("aborted", rec)
        self.assertEqual(rc, 0, rec["provisional"]); self.assertEqual(P.verdict_of(rec), 0)

    def test_failed_before_check_process_is_not_treated_as_timeout(self):
        crash = {"phase": "before", "results": [["check process", "FAIL", "rc=1"]]}
        self.assertFalse(P.timed_out(crash)); self.assertTrue(P.timed_out(self.TIMEOUT))


def _read(path):
    with open(path) as f: return f.read()


class _FakeBrowser:
    """Fake browsers for browser_online: no real Chromium, no uid-wide sweep (shared helpers, no tests of its own)."""
    HTML = "<html><head></head><body>true</body></html>"

    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp(prefix="r31-fake-")
        self.old = (P.BROWSER_DEADLINE, P.DRAIN_GRACE)
        P.BROWSER_DEADLINE, P.DRAIN_GRACE = 6, 1.0

    def tearDown(self):
        import shutil
        P.BROWSER_DEADLINE, P.DRAIN_GRACE = self.old
        pidf = os.path.join(self.dir, "child.pid")
        if os.path.exists(pidf):
            try: os.kill(int(_read(pidf)), 9)
            except (ProcessLookupError, ValueError): pass
        shutil.rmtree(self.dir, ignore_errors=True)

    def fake(self, body):
        path = os.path.join(self.dir, "chrome")
        with open(path, "w") as f:
            f.write("#!%s\nimport os, subprocess, sys, time\nD = %r\nHTML = %r\n" % (sys.executable, self.dir, self.HTML))
            f.write("prof = [a for a in sys.argv if a.startswith('--user-data-dir=')][0].split('=', 1)[1]\n")
            f.write("open(os.path.join(D, 'prof'), 'w').write(prof)\n")
            f.write(body)
        os.chmod(path, 0o755)
        return path

    def child_pid(self):
        return int(_read(os.path.join(self.dir, "child.pid")))

    def alive(self, pid):
        st = P._proc_state(pid); return bool(st) and st[0] != "Z"

    def run_fake(self, body, **kw):
        kw.setdefault("sweep", lambda: 0); kw.setdefault("live_count", lambda: 0); kw.setdefault("zombie_count", lambda: 0)
        import time
        t0 = time.monotonic(); r = P.browser_online(self.fake(body), **kw); r["_secs"] = time.monotonic() - t0
        return r

    CHILD = ("c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=%s)\n"
             "open(os.path.join(D, 'child.pid'), 'w').write(str(c.pid))\n")



class BrowserRev6(_FakeBrowser, unittest.TestCase):
    """rev 6 (hosted run 49704976996)."""

    def test_inherited_pipe_main_exits(self):
        """The hosted failure: main writes the document and exits 0, a helper keeps stdout open."""
        r = self.run_fake(self.CHILD % "False" + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["exit"]), ("parsed", True, 0))
        self.assertTrue(r["main_exited"]); self.assertLess(r["_secs"], 5)
        self.assertTrue(P.browser_pass(r, True)); self.assertFalse(self.alive(self.child_pid()))   # killpg ended it

    def test_escaped_descendant_holding_pipe(self):
        """A helper in its own session keeps stdout open: main exit still ends the wait; the sweep ends the helper."""
        swept = []
        def sweep():
            pid = self.child_pid()
            if not self.alive(pid): return 0
            swept.append(pid)
            try: os.kill(pid, 9)
            except ProcessLookupError: pass
            import time; t = time.monotonic() + 3
            while time.monotonic() < t and self.alive(pid): time.sleep(0.05)
            return 1
        r = self.run_fake(self.CHILD % "True" + "sys.stdout.write(HTML); sys.stdout.flush()\n", sweep=sweep,
                          live_count=lambda: int(self.alive(self.child_pid())))
        self.assertEqual((r["outcome"], r["escaped"], r["survivors"]), ("parsed", 1, 0)); self.assertLess(r["_secs"], 9)
        self.assertTrue(P.browser_pass(r, True))

    def test_escaped_survivor_fails(self):
        """A writer that leaves the session and survives the sweep keeps the pipe open: no EOF -> FAIL, survivor counted."""
        r = self.run_fake(self.CHILD % "True" + "sys.stdout.write(HTML); sys.stdout.flush()\n",
                          live_count=lambda: int(self.alive(self.child_pid())))
        self.assertEqual((r["outcome"], r["eof"], r["survivors"]), ("no_eof", False, 1)); self.assertFalse(P.browser_pass(r, True))

    def test_delayed_output_in_pieces(self):
        r = self.run_fake("sys.stdout.write(HTML[:10]); sys.stdout.flush(); time.sleep(0.7)\n"
                          "sys.stdout.write(HTML[10:]); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"]), ("parsed", True))

    def test_output_written_just_before_exit_is_collected(self):
        r = self.run_fake("time.sleep(0.3); os.write(1, HTML.encode())\n")
        self.assertEqual(r["outcome"], "parsed")

    def test_partial_output_then_exit_rejected(self):
        r = self.run_fake("sys.stdout.write(HTML[:20]); sys.stdout.flush()\n")
        self.assertEqual(r["outcome"], "unparsed"); self.assertIsNone(r["value"]); self.assertFalse(P.browser_pass(r, True))

    def test_extra_output_rejected(self):
        r = self.run_fake("sys.stdout.write(HTML + '<p>x</p>'); sys.stdout.flush()\n")
        self.assertEqual(r["outcome"], "unparsed")

    def test_ambiguous_two_documents_rejected(self):
        r = self.run_fake("sys.stdout.write(HTML + HTML.replace('true', 'false')); sys.stdout.flush()\n")
        self.assertEqual(r["outcome"], "unparsed")

    def test_nonzero_exit_fails(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush(); sys.exit(3)\n")
        self.assertEqual((r["outcome"], r["exit"]), ("parsed", 3)); self.assertFalse(P.browser_pass(r, True))

    def test_timeout_main_never_exits(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush(); time.sleep(60)\n")
        self.assertEqual(r["outcome"], "timeout"); self.assertIsNone(r["value"]); self.assertLess(r["_secs"], 15)
        self.assertFalse(P.browser_pass(r, True))

    def test_oversize_cap(self):
        r = self.run_fake("sys.stdout.write('x' * 20000); sys.stdout.flush(); time.sleep(5)\n")
        self.assertEqual(r["outcome"], "oversize"); self.assertLessEqual(r["bytes"], P.BROWSER_CAP + 1)
        self.assertTrue(r["truncated"]); self.assertEqual(len(r["excerpt"]), P.EXCERPT)

    def test_evidence_excerpt_escaped(self):
        r = self.run_fake("os.write(1, b'\\x00\\xffnot html')\n")
        self.assertEqual(r["outcome"], "unparsed"); self.assertEqual(r["bytes"], 10); self.assertFalse(r["truncated"])
        self.assertEqual(r["excerpt"], "\\x00\\xffnot html")
        r = self.run_fake("os.write(1, b'a\\\\b\\nc')\n")
        self.assertEqual(r["excerpt"], "a\\x5cb\\x0ac")

    def test_cleanup_on_exception(self):
        """An exception while reading still ends the browser's session and removes the profile."""
        real, real_mk, made = P._drain, P.tempfile.mkdtemp, []
        def boom(fd, out): raise RuntimeError("injected")
        def mk(**kw): d = real_mk(**kw); made.append(d); return d
        P._drain, P.tempfile.mkdtemp = boom, mk
        try:
            with self.assertRaises(RuntimeError):
                P.browser_online(self.fake(self.CHILD % "False" + "time.sleep(30)\n"), sweep=lambda: 0,
                                 live_count=lambda: 0, zombie_count=lambda: 0)
        finally: P._drain, P.tempfile.mkdtemp = real, real_mk
        import time; time.sleep(0.3)
        self.assertEqual(len(made), 1); self.assertFalse(os.path.exists(made[0]))
        if os.path.exists(os.path.join(self.dir, "child.pid")): self.assertFalse(self.alive(self.child_pid()))

    def test_zombie_count_recorded(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n", zombie_count=lambda: 4)
        self.assertEqual(r["zombies"], 4); self.assertTrue(P.browser_pass(r, True))


class BrowserRev6b(_FakeBrowser, unittest.TestCase):
    """Review 7757613526: guarded setup, EOF required after ending writers, extra bytes never dropped."""
    def test_inherited_pipe_eof_after_teardown(self):
        r = self.run_fake(self.CHILD % "False" + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["main_exited"], r["eof"]), ("parsed", True, True)); self.assertTrue(P.browser_pass(r, True))

    def test_extra_bytes_from_a_helper_are_read_and_rejected(self):
        """A helper writes extra bytes after the document and before main exits: they are read, not dropped."""
        helper = ("c = subprocess.Popen([sys.executable, '-c', 'import os,time; os.write(1, b\"EXTRA\"); time.sleep(30)'])\n"
                  "open(os.path.join(D, 'child.pid'), 'w').write(str(c.pid))\n")
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n" + helper + "time.sleep(0.5)\n")
        self.assertEqual(r["outcome"], "unparsed"); self.assertTrue(r["excerpt"].endswith("EXTRA")); self.assertFalse(P.browser_pass(r, True))

    def test_launch_failure_cleans_up(self):
        made, real_mk = [], P.tempfile.mkdtemp
        def mk(**kw): d = real_mk(**kw); made.append(d); return d
        P.tempfile.mkdtemp = mk
        try: r = P.browser_online(os.path.join(self.dir, "no-such-browser"), sweep=lambda: 0, live_count=lambda: 0, zombie_count=lambda: 0)
        finally: P.tempfile.mkdtemp = real_mk
        self.assertEqual((r["outcome"], r["launch_errno"], r["exit"]), ("launch_error", "ENOENT", None))
        self.assertTrue(r["profile_removed"]); self.assertFalse(os.path.exists(made[0])); self.assertFalse(P.browser_pass(r, True))

    def setup_failure(self, attr, obj):
        made, real_mk, real = [], P.tempfile.mkdtemp, getattr(obj, attr)
        def mk(**kw): d = real_mk(**kw); made.append(d); return d
        def boom(*a, **k): raise RuntimeError("injected " + attr)
        P.tempfile.mkdtemp = mk; setattr(obj, attr, boom)
        try:
            with self.assertRaises(RuntimeError):
                P.browser_online(self.fake(self.CHILD % "False" + "time.sleep(30)\n"), sweep=lambda: 0, live_count=lambda: 0, zombie_count=lambda: 0)
        finally: P.tempfile.mkdtemp = real_mk; setattr(obj, attr, real)
        import time; time.sleep(0.3)
        self.assertFalse(os.path.exists(made[0]))
        if os.path.exists(os.path.join(self.dir, "child.pid")): self.assertFalse(self.alive(self.child_pid()))

    def test_set_blocking_failure_cleans_up(self):
        self.setup_failure("set_blocking", P.os)

    def test_selector_failure_cleans_up(self):
        self.setup_failure("DefaultSelector", P.selectors)

    def test_main_exit_after_deadline_is_timeout(self):
        P.BROWSER_DEADLINE = 1
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush(); time.sleep(2)\n")
        self.assertEqual(r["outcome"], "timeout"); self.assertFalse(P.browser_pass(r, True))

    def test_eof_before_main_exit_still_waits_for_exit(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush(); os.close(1); time.sleep(0.5)\n")
        self.assertEqual((r["outcome"], r["main_exited"], r["eof"]), ("parsed", True, True))


class Review7757760986(_FakeBrowser, unittest.TestCase):
    """Independent, bounded cleanup stages; fail closed on cleanup errors; selector register failure; outer teardown."""
    def profile_tracker(self):
        made, real_mk = [], P.tempfile.mkdtemp
        def mk(**kw): d = real_mk(**kw); made.append(d); return d
        P.tempfile.mkdtemp = mk; self.addCleanup(setattr, P.tempfile, "mkdtemp", real_mk)
        return made

    def boom(self, *a, **k): raise RuntimeError("injected")

    def test_sweep_error_does_not_skip_profile_removal(self):
        made = self.profile_tracker()
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n", sweep=self.boom)
        self.assertFalse(os.path.exists(made[0])); self.assertTrue(r["profile_removed"])
        self.assertIn("teardown: RuntimeError", r["cleanup_errors"]); self.assertIn("sweep: RuntimeError", r["cleanup_errors"])
        self.assertEqual(r["outcome"], "teardown_error"); self.assertFalse(P.browser_pass(r, True))

    def test_live_count_error_fails_closed(self):
        made = self.profile_tracker()
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n", live_count=self.boom)
        self.assertIsNone(r["survivors"]); self.assertFalse(os.path.exists(made[0])); self.assertFalse(P.browser_pass(r, True))

    def test_end_session_error_does_not_skip_later_stages(self):
        made = self.profile_tracker(); real = P._end_session
        P._end_session = self.boom; self.addCleanup(setattr, P, "_end_session", real)
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertIn("teardown: RuntimeError", r["cleanup_errors"]); self.assertEqual(r["outcome"], "teardown_error")
        self.assertTrue(any(e.startswith("end session") for e in r["cleanup_errors"]))
        self.assertFalse(os.path.exists(made[0])); self.assertFalse(P.browser_pass(r, True))

    def test_profile_removal_timeout_fails_closed(self):
        real = P._remove_profile
        def slow(prof): raise subprocess.TimeoutExpired(["rm"], P.RM_TIMEOUT)
        P._remove_profile = slow; self.addCleanup(setattr, P, "_remove_profile", real)
        made = self.profile_tracker()
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertFalse(r["profile_removed"]); self.assertIn("profile removal: TimeoutExpired", r["cleanup_errors"])
        self.assertFalse(P.browser_pass(r, True)); real(made[0])

    def test_rm_is_time_limited(self):
        import inspect
        self.assertIn("timeout=RM_TIMEOUT", inspect.getsource(P._remove_profile))

    def test_selector_register_failure_cleans_up(self):
        made = self.profile_tracker(); real = P.selectors.DefaultSelector
        class Sel:
            def __init__(self): self.closed = False
            def register(self, *a): raise RuntimeError("register failed")
            def close(self): self.closed = True
        P.selectors.DefaultSelector = Sel; self.addCleanup(setattr, P.selectors, "DefaultSelector", real)
        with self.assertRaises(RuntimeError):
            P.browser_online(self.fake(self.CHILD % "False" + "time.sleep(30)\n"), sweep=lambda: 0, live_count=lambda: 0, zombie_count=lambda: 0)
        import time; time.sleep(0.3)
        self.assertFalse(os.path.exists(made[0]))
        if os.path.exists(os.path.join(self.dir, "child.pid")): self.assertFalse(self.alive(self.child_pid()))

    def test_clean_run_has_no_cleanup_errors(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual(r["cleanup_errors"], []); self.assertTrue(P.browser_pass(r, True))

    def fake_proc(self, entries):
        import tempfile
        root = tempfile.mkdtemp(prefix="r31-proc-", dir=self.dir)
        for pid, ns in entries.items():
            os.makedirs(os.path.join(root, str(pid), "ns")); os.symlink(ns, os.path.join(root, str(pid), "ns", "pid"))
        os.makedirs(os.path.join(root, "self"))
        return root

    def test_pidns_remaining(self):
        root = self.fake_proc({1: "pid:[100]", 7: "pid:[200]", 8: "pid:[200]"})
        self.assertEqual(P.pidns_remaining("pid:[200]", root), 2)
        self.assertEqual(P.pidns_remaining("pid:[300]", root), 0)
        self.assertIsNone(P.pidns_remaining("net:[200]", root)); self.assertIsNone(P.pidns_remaining(None, root))
        self.assertIsNone(P.pidns_remaining("pid:[200]", os.path.join(self.dir, "missing")))

    def test_record_needs_pid_ns(self):
        T = Review7740831596
        r = T.rec(T()); del r["pid_ns"]; self.assertEqual(P.verdict_of(r), 2)


class _FakeProc:
    """Fake /proc trees for pidns_remaining (shared helpers, no tests of their own)."""
    def setUp(self):
        import tempfile
        self.dir = tempfile.mkdtemp(prefix="r31-proc-")

    def tearDown(self):
        import shutil; shutil.rmtree(self.dir, ignore_errors=True)

    def proc(self, entries):
        for pid, ns in entries.items():
            os.makedirs(os.path.join(self.dir, str(pid), "ns"))
            if ns: os.symlink(ns, os.path.join(self.dir, str(pid), "ns", "pid"))
        return self.dir

    def with_readlink(self, fail_for, err):
        real = P.os.readlink
        def rl(path, *a, **k):
            if ("/%s/" % fail_for) in path: raise OSError(err, os.strerror(err))
            return real(path, *a, **k)
        P.os.readlink = rl; self.addCleanup(setattr, P.os, "readlink", real)



class Review7757913387(_FakeProc, unittest.TestCase):
    """pidns_remaining must fail closed: only a genuinely vanished process may be skipped."""

    def test_permission_error_is_unverified(self):
        root = self.proc({1: "pid:[100]", 7: "pid:[200]"}); self.with_readlink(7, errno.EACCES)
        self.assertIsNone(P.pidns_remaining("pid:[200]", root))

    def test_eperm_and_eio_are_unverified(self):
        for err in (errno.EPERM, errno.EIO):
            root = self.proc({7: "pid:[200]"}) if not os.listdir(self.dir) else self.dir
            self.with_readlink(7, err)
            self.assertIsNone(P.pidns_remaining("pid:[200]", root), err)

    def test_enoent_but_entry_still_present_is_unverified(self):
        root = self.proc({7: "pid:[200]"}); self.with_readlink(7, errno.ENOENT)
        self.assertIsNone(P.pidns_remaining("pid:[200]", root))

    def test_genuinely_vanished_process_is_skipped(self):
        root = self.proc({1: "pid:[100]", 7: "pid:[200]", 9: "pid:[200]"})
        real = P.os.readlink
        def rl(path, *a, **k):
            if "/9/" in path:
                import shutil; shutil.rmtree(os.path.join(root, "9")); raise OSError(errno.ENOENT, "gone")
            return real(path, *a, **k)
        P.os.readlink = rl; self.addCleanup(setattr, P.os, "readlink", real)
        self.assertEqual(P.pidns_remaining("pid:[200]", root), 1)

    def test_esrch_vanished_is_skipped(self):
        root = self.proc({7: "pid:[200]"})
        real = P.os.readlink
        def rl(path, *a, **k):
            if "/7/" in path:
                import shutil; shutil.rmtree(os.path.join(root, "7")); raise OSError(errno.ESRCH, "gone")
            return real(path, *a, **k)
        P.os.readlink = rl; self.addCleanup(setattr, P.os, "readlink", real)
        self.assertEqual(P.pidns_remaining("pid:[200]", root), 0)

    def test_readable_control(self):
        self.assertEqual(P.pidns_remaining("pid:[200]", self.proc({1: "pid:[100]", 7: "pid:[200]"})), 1)


class Review7758044780(_FakeProc, unittest.TestCase):
    """The vanished-process recheck uses an explicit lstat: its own errors are not 'gone'."""
    def recheck_error(self, err):
        root = self.proc({7: "pid:[200]"})
        real_rl, real_ls = P.os.readlink, P.os.lstat
        def rl(path, *a, **k):
            if "/7/" in path: raise OSError(errno.ENOENT, "gone?")
            return real_rl(path, *a, **k)
        def ls(path, *a, **k):
            if path.endswith("/7"): raise OSError(err, os.strerror(err))
            return real_ls(path, *a, **k)
        P.os.readlink, P.os.lstat = rl, ls
        try: return P.pidns_remaining("pid:[200]", root)
        finally: P.os.readlink, P.os.lstat = real_rl, real_ls

    def test_recheck_permission_error_is_unverified(self):
        self.assertIsNone(self.recheck_error(errno.EACCES))

    def test_recheck_io_error_is_unverified(self):
        self.assertIsNone(self.recheck_error(errno.EIO))

    def test_recheck_eperm_is_unverified(self):
        self.assertIsNone(self.recheck_error(errno.EPERM))

    def test_recheck_enoent_gone_is_skipped(self):
        self.assertEqual(self.recheck_error(errno.ENOENT), 0)

    def test_recheck_esrch_gone_is_skipped(self):
        self.assertEqual(self.recheck_error(errno.ESRCH), 0)


class Rev6f_RV01(_FakeBrowser, unittest.TestCase):
    """R31-RV-01: profile removal is verified with an explicit lstat; only FileNotFoundError means removed."""
    def test_profile_gone_positive_control(self):
        import tempfile
        d = tempfile.mkdtemp(dir=self.dir); self.assertFalse(P._profile_gone(d))       # still present -> False
        os.rmdir(d); self.assertTrue(P._profile_gone(d))                               # gone -> True

    def lstat_error(self, err):
        real = P.os.lstat; made, real_mk = [], P.tempfile.mkdtemp
        def mk(**kw): d = real_mk(**kw); made.append(d); return d
        def ls(path, *a, **k):
            if made and path == made[0]: raise OSError(err, os.strerror(err))
            return real(path, *a, **k)
        P.tempfile.mkdtemp, P.os.lstat = mk, ls
        try: return self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        finally: P.tempfile.mkdtemp, P.os.lstat = real_mk, real

    def test_lstat_permission_error_fails_closed(self):
        r = self.lstat_error(13)
        self.assertFalse(r["profile_removed"]); self.assertTrue(any(e.startswith("profile check:") for e in r["cleanup_errors"]))
        self.assertFalse(P.browser_pass(r, True))

    def test_lstat_io_error_fails_closed(self):
        r = self.lstat_error(5); self.assertFalse(r["profile_removed"]); self.assertFalse(P.browser_pass(r, True))

    def test_lstat_eperm_fails_closed(self):
        r = self.lstat_error(1); self.assertFalse(r["profile_removed"]); self.assertFalse(P.browser_pass(r, True))

    def test_profile_still_present_fails(self):
        real = P._remove_profile
        P._remove_profile = lambda prof: None; self.addCleanup(setattr, P, "_remove_profile", real)
        made, real_mk = [], P.tempfile.mkdtemp
        def mk(**kw): d = real_mk(**kw); made.append(d); return d
        P.tempfile.mkdtemp = mk; self.addCleanup(setattr, P.tempfile, "mkdtemp", real_mk)
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertFalse(r["profile_removed"]); self.assertEqual(r["cleanup_errors"], []); self.assertFalse(P.browser_pass(r, True))
        real(made[0])

    def test_clean_run_profile_removed(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertTrue(r["profile_removed"]); self.assertTrue(P.browser_pass(r, True))


class Rev6f_RV02(_FakeBrowser, unittest.TestCase):
    """R31-RV-02: measured teardown and final-cleanup budgets; over budget is a recorded error and fails."""
    def test_seconds_recorded_on_a_clean_run(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertIsInstance(r["teardown_seconds"], float); self.assertIsInstance(r["cleanup_seconds"], float)
        self.assertLess(r["cleanup_seconds"], P.CLEANUP_BUDGET); self.assertTrue(P.browser_pass(r, True))

    def test_teardown_over_budget_fails(self):
        old = P.TEARDOWN_BUDGET; P.TEARDOWN_BUDGET = 0.2; self.addCleanup(setattr, P, "TEARDOWN_BUDGET", old)
        import time
        calls = []
        def slow():
            calls.append(1)
            if len(calls) == 1: time.sleep(0.5)                 # only the pre-final (in-loop) sweep is slow
            return 0
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n", sweep=slow)
        self.assertTrue(any(e.startswith("teardown over budget") for e in r["cleanup_errors"])); self.assertFalse(P.browser_pass(r, True))

    def test_cleanup_over_budget_fails(self):
        old = P.CLEANUP_BUDGET; P.CLEANUP_BUDGET = 0.2; self.addCleanup(setattr, P, "CLEANUP_BUDGET", old)
        import time
        real = P._remove_profile
        def slow(prof): time.sleep(0.5); real(prof)
        P._remove_profile = slow; self.addCleanup(setattr, P, "_remove_profile", real)
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertTrue(any(e.startswith("cleanup over budget") for e in r["cleanup_errors"])); self.assertFalse(P.browser_pass(r, True))


class Rev6f_RV02Constants(unittest.TestCase):
    """R31-RV-02 constants, checked outside the fake-browser fixture (which lowers the deadline for speed)."""
    def test_budgets_fit_inside_the_check_bound(self):
        self.assertEqual(P.TEARDOWN_BUDGET, 7 + 5)
        self.assertEqual(P.CLEANUP_BUDGET, 7 + 5 + 5 + P.RM_TIMEOUT + 3)
        self.assertLess(P.BROWSER_DEADLINE + P.TEARDOWN_BUDGET + P.CLEANUP_BUDGET, P.CHECK_TIMEOUT)

    def test_existing_limits_unchanged(self):
        self.assertEqual((P.BROWSER_DEADLINE, P.DRAIN_GRACE, P.RM_TIMEOUT, P.CHECK_TIMEOUT), (30, 1.0, 30, 180))


class Rev6f_RV03(unittest.TestCase):
    """R31-RV-03: the loopback-only snapshot is validated before any browser check or dummy setup."""
    def test_valid_initial_snapshot(self):
        self.assertEqual([r[1] for r in P.initial_checks(lo_snapshot())], ["PASS"] * 4)

    def bad(self, **change):
        s = lo_snapshot(); s.update(change); return [r[1] for r in P.initial_checks(s)]

    def test_extra_link_fails(self):
        s = lo_snapshot(); s["links"].append({"index": 2, "flags": 1, "attrs": [[N.IFLA_IFNAME, False, b"eth0\0".hex()]]})
        self.assertEqual(P.initial_checks(s)[0][1], "FAIL")

    def test_lo_down_fails(self):
        s = lo_snapshot(); s["links"][0]["flags"] = 0; self.assertEqual(P.initial_checks(s)[0][1], "FAIL")

    def test_extra_address_fails(self):
        s = lo_snapshot(); s["addrs4"].append({"index": 1, "prefixlen": 24, "attrs": [[N.IFA_LOCAL, False, socket.inet_aton("10.0.0.5").hex()]]})
        self.assertEqual(P.initial_checks(s)[1][1], "FAIL")

    def test_default_route_fails(self):
        s = lo_snapshot(); s["routes4"].append(route("routes4", 254, P.RT_UNICAST, 0, 1))
        self.assertEqual(P.initial_checks(s)[2][1], "FAIL")

    def test_forbidden_attribute_fails(self):
        s = lo_snapshot(); s["routes4"].append(route("routes4", 254, P.RT_UNICAST, 24, 1, extra=[P.RTA_GATEWAY]))
        self.assertEqual(P.initial_checks(s)[2][1], "FAIL")

    def test_route_via_other_interface_fails(self):
        s = lo_snapshot(); s["routes4"].append(route("routes4", 254, P.RT_UNICAST, 24, 7, socket.inet_aton("10.0.0.0")))
        self.assertEqual(P.initial_checks(s)[2][1], "FAIL")

    def test_nexthops_present_fails(self):
        self.assertEqual(P.initial_checks(dict(lo_snapshot(), nexthops=[{"id": 1}]))[3][1], "FAIL")

    def test_malformed_snapshot_fails_every_id(self):
        out = P.initial_checks({"links": "x"})
        self.assertEqual([r[0] for r in out], P.INIT_IDS); self.assertEqual({r[1] for r in out}, {"FAIL"})

    def test_invalid_initial_stops_before_browser_and_dummy(self):
        ops, calls = OwnerOptionA.ops(OwnerOptionA(), {"phase": "before", "results": []})
        s = lo_snapshot(); s["routes4"].append(route("routes4", 254, P.RT_UNICAST, 0, 1))
        ops.snapshot = staticmethod(lambda nl: s)
        rec, rc = P.inner("/chrome", ops)
        self.assertEqual(rc, 1); self.assertIn("aborted", rec)
        self.assertNotIn(("check", "before"), calls); self.assertNotIn("create_dummy", calls); self.assertIn("close", calls)
        self.assertEqual(P.verdict_of(rec), 1)

    def test_verdict_requires_initial_ids(self):
        T = Review7740831596
        r = T.rec(T()); del r["initial"]; self.assertEqual(P.verdict_of(r), 2)
        r = T.rec(T()); r["initial"] = r["initial"][:-1]; self.assertEqual(P.verdict_of(r), 2)
        r = T.rec(T()); r["initial"][0][1] = "FAIL"; self.assertEqual(P.verdict_of(r), 1)


class Rev6f_RV04(unittest.TestCase):
    """R31-RV-04: exactly one well-formed record; the check child prints exactly one JSON line."""
    REC = b'R31-RECORD {"a":1}\n'

    def test_record_ok(self):
        raw, rec, why = P.parse_record(b"noise\n" + self.REC + b"more\n")
        self.assertEqual((raw, rec, why), ('{"a":1}', {"a": 1}, None))

    def test_no_record(self):
        self.assertIn("found 0", P.parse_record(b"nothing\n")[2])

    def test_duplicate_record(self):
        self.assertIn("found 2", P.parse_record(self.REC + self.REC)[2])

    def test_stray_embedded_marker(self):
        self.assertIn("found 2", P.parse_record(b"x R31-RECORD y\n" + self.REC)[2])

    def test_marker_not_at_line_start(self):
        self.assertEqual(P.parse_record(b'x R31-RECORD {"a":1}\n')[2], "malformed R31-RECORD line")

    def test_malformed_marker_line(self):
        self.assertEqual(P.parse_record(b"R31-RECORD not-json\n")[2], "malformed R31-RECORD line")

    def test_invalid_json(self):
        self.assertEqual(P.parse_record(b'R31-RECORD {"a":}\n')[2], "record is not valid JSON")

    def test_non_object_json(self):
        self.assertEqual(P.parse_record(b"R31-RECORD {1}\n")[2], "record is not valid JSON")
        self.assertEqual(P.parse_record(b'R31-RECORD {"a":1} {"b":2}\n')[2], "record is not valid JSON")

    def test_invalid_utf8(self):
        self.assertEqual(P.parse_record(b"\xff" + self.REC)[2], "record output is not valid UTF-8")

    def test_check_output_ok(self):
        self.assertEqual(P.parse_check_output(b'{"phase": "before"}\n'), ({"phase": "before"}, None))

    def test_check_output_extra_line_before(self):
        self.assertEqual(P.parse_check_output(b'hello\n{"phase": "before"}\n')[1], "stdout is not exactly one line")

    def test_check_output_extra_line_after(self):
        self.assertEqual(P.parse_check_output(b'{"phase": "before"}\nhello\n')[1], "stdout is not exactly one line")

    def test_check_output_empty_or_unterminated(self):
        self.assertEqual(P.parse_check_output(b"")[1], "stdout is not exactly one line")
        self.assertEqual(P.parse_check_output(b'{"phase": "before"}')[1], "stdout is not exactly one line")

    def test_check_output_invalid_utf8_json_and_type(self):
        self.assertEqual(P.parse_check_output(b"\xff\n")[1], "stdout is not valid UTF-8")
        self.assertEqual(P.parse_check_output(b"{oops\n")[1], "stdout is not valid JSON")
        self.assertEqual(P.parse_check_output(b"[1, 2]\n")[1], "stdout JSON is not an object")
        self.assertEqual(P.parse_check_output(b'{"a":1}\r\n')[1], "stdout is not exactly one line")


class Rev6g_RV02A(_FakeBrowser, unittest.TestCase):
    """R31-RV02-A: timing evidence is mandatory and compared exactly (unrounded)."""
    def test_timing_ok_boundaries(self):
        B = 12.0
        self.assertTrue(P.timing_ok(0.0, B)); self.assertTrue(P.timing_ok(B, B))                  # exact budget passes
        self.assertFalse(P.timing_ok(B + 1e-9, B)); self.assertFalse(P.timing_ok(B + 0.0004, B))   # tiny overruns fail
        for bad in (float("nan"), float("inf"), -float("inf"), -0.001, None, True, "1.0", 1):
            self.assertFalse(P.timing_ok(bad, B), bad)

    OK_B = {"outcome": "parsed", "value": True, "exit": 0, "survivors": 0, "profile_removed": True, "main_exited": True,
            "eof": True, "cleanup_errors": [], "teardown_seconds": 0.1, "cleanup_seconds": 0.2}

    def test_browser_pass_requires_both_timings(self):
        self.assertTrue(P.browser_pass(dict(self.OK_B), True))
        for k in ("teardown_seconds", "cleanup_seconds"):
            b = dict(self.OK_B); del b[k]; self.assertFalse(P.browser_pass(b, True), k)
            self.assertFalse(P.browser_pass(dict(self.OK_B, **{k: float("nan")}), True), k)
            self.assertFalse(P.browser_pass(dict(self.OK_B, **{k: -1.0}), True), k)
        self.assertFalse(P.browser_pass(dict(self.OK_B, teardown_seconds=P.TEARDOWN_BUDGET + 1e-6), True))
        self.assertFalse(P.browser_pass(dict(self.OK_B, cleanup_seconds=P.CLEANUP_BUDGET + 1e-6), True))

    def test_recorded_timings_are_unrounded_floats(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        for k in ("teardown_seconds", "cleanup_seconds"):
            self.assertIsInstance(r[k], float); self.assertNotEqual(r[k], round(r[k], 3), k)   # not rounded to ms
        self.assertTrue(P.browser_pass(r, True))

    def test_any_positive_cleanup_over_zero_budget_fails(self):
        old = P.CLEANUP_BUDGET; P.CLEANUP_BUDGET = 0.0; self.addCleanup(setattr, P, "CLEANUP_BUDGET", old)
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertTrue(any(e.startswith("cleanup over budget") for e in r["cleanup_errors"])); self.assertFalse(P.browser_pass(r, True))


class Rev6g_RV02B(unittest.TestCase):
    """R31-RV02-B: after a timeout, both waits share ONE absolute grace deadline (total <= grace)."""
    def test_shared_grace_deadline_when_reaping_hangs(self):
        import time
        real = P.subprocess.Popen
        class Hanging(real):
            def wait(self, timeout=None):
                if timeout is None: return super().wait()
                time.sleep(timeout); raise P.subprocess.TimeoutExpired(self.args, timeout)   # reaping never completes
        P.subprocess.Popen = Hanging
        try:
            t0 = time.monotonic()
            rc, out, err, pipes, to = P.run_bounded([sys.executable, "-c", "import time; time.sleep(30)"], 0.5, grace=1.5)
            elapsed = time.monotonic() - t0
        finally: P.subprocess.Popen = real
        self.assertTrue(to)
        self.assertLess(elapsed, 0.5 + 1.5 + 0.6)          # old code: 0.5 + 2 x 1.5; one shared deadline: 0.5 + 1.5

    def test_normal_exit_uses_no_grace(self):
        import time
        t0 = time.monotonic(); rc, out, err, pipes, to = P.run_bounded([sys.executable, "-c", "pass"], 10, grace=5)
        self.assertFalse(to); self.assertLess(time.monotonic() - t0, 3)


class Rev6g_RV03A(unittest.TestCase):
    """R31-RV03-A: complete schema first; duplicate or missing link names are never collapsed."""
    def dup(self, name=b"lo\0"):
        s = lo_snapshot(); s["links"].append({"index": 5, "flags": 1, "attrs": [[N.IFLA_IFNAME, False, name.hex()]]}); return s

    def test_links_summary_rejects_duplicates_and_missing_names(self):
        with self.assertRaises(ValueError): P.links_summary(self.dup())
        s = lo_snapshot(); s["links"].append({"index": 6, "flags": 1, "attrs": []})
        with self.assertRaises(ValueError): P.links_summary(s)

    def test_two_lo_records_fail(self):
        self.assertEqual({r[1] for r in P.initial_checks(self.dup())}, {"FAIL"})

    def test_two_distinct_links_fail(self):
        self.assertEqual(P.initial_checks(self.dup(b"eth0\0"))[0][1], "FAIL")

    def test_schema_checked_first(self):
        for mutate in (lambda s: s.pop("addrs6"), lambda s: s.update(extra=1), lambda s: s.update(links={"lo": 1}),
                       lambda s: s.update(routes4=[]), lambda s: s.update(rules4="x")):
            s = lo_snapshot(); mutate(s)
            out = P.initial_checks(s)
            self.assertEqual([r[0] for r in out], P.INIT_IDS)
            self.assertEqual({(r[1], r[2]) for r in out}, {("FAIL", "snapshot schema invalid")})

    def test_valid_snapshot_still_passes(self):
        self.assertEqual([r[1] for r in P.initial_checks(lo_snapshot())], ["PASS"] * 4)

    def test_malformed_qa0_snapshot_fails_every_provisional_check_without_raising(self):
        ops, calls = OwnerOptionA.ops(OwnerOptionA(), {"phase": "before", "results": [[i, "PASS", {}] for i in P.ids_for("before")]})
        bad = lo_snapshot(); bad["links"].append({"index": 2, "flags": 1, "attrs": [[N.IFLA_IFNAME, False, b"lo\0".hex()]]})
        good_lo = lo_snapshot()
        ops.snapshot = staticmethod(lambda nl: bad if "create_dummy" in calls else good_lo)
        rec, rc = P.inner("/chrome", ops)
        self.assertEqual(rc, 1); self.assertEqual([r[0] for r in rec["provisional"]], P.PROV_IDS)
        self.assertEqual({r[1] for r in rec["provisional"]}, {"FAIL"}); self.assertEqual(P.verdict_of(rec), 1)


class Rev6g_RV04A(unittest.TestCase):
    """R31-RV04-A: strict JSON decoding (no duplicate keys at any depth, no NaN/Infinity)."""
    def test_strict_json_rejects(self):
        for bad in ('{"a":1,"a":2}', '{"x":{"b":1,"b":2}}', '[{"c":1,"c":1}]', '{"a":NaN}', '{"a":Infinity}', '{"a":-Infinity}'):
            with self.assertRaises(P.StrictJSONError, msg=bad): P.strict_json(bad)

    def test_strict_json_accepts_normal(self):
        self.assertEqual(P.strict_json('{"a":[1,2.5,{"b":null}],"c":"x"}'), {"a": [1, 2.5, {"b": None}], "c": "x"})

    def test_record_rejects_duplicates_and_constants(self):
        for body in (b'{"a":1,"a":2}', b'{"a":{"b":1,"b":2}}', b'{"a":NaN}', b'{"a":Infinity}', b'{"a":-Infinity}'):
            why = P.parse_record(b"R31-RECORD " + body + b"\n")[2]
            self.assertTrue(why and why.startswith("record violates strict JSON"), (body, why))

    def test_check_output_rejects_duplicates_and_constants(self):
        for body in (b'{"phase":"a","phase":"b"}', b'{"x":NaN}', b'{"x":-Infinity}'):
            why = P.parse_check_output(body + b"\n")[1]
            self.assertTrue(why and why.startswith("stdout violates strict JSON"), (body, why))

    def test_producers_refuse_nan(self):
        import inspect
        src = inspect.getsource(P)
        self.assertIn('sort_keys=True, allow_nan=False))', src)                               # check child line
        self.assertIn('separators=(",", ":"), allow_nan=False)', src)                          # inner record line


class Rev6g_RV04B(unittest.TestCase):
    """R31-RV04-B: controlled reporting: evidence first, malformed sections never traceback, FAIL keeps precedence."""
    def rec(self, **kw):
        T = Review7740831596; return T.rec(T(), **kw)

    def run_report(self, rec, inner_rc=0, teardown=lambda ns: 0):
        import contextlib, io, json as J
        buf = io.StringIO(); raw = J.dumps(rec, sort_keys=True, separators=(",", ":"))
        with contextlib.redirect_stdout(buf): rc = P.report(raw, rec, inner_rc, teardown)
        return rc, buf.getvalue(), raw

    def test_well_formed_ok(self):
        rc, out, raw = self.run_report(self.rec())
        self.assertEqual(rc, 0); self.assertIn("R31 PROBE OK", out); self.assertIn(raw, out)
        self.assertLess(out.index("BEGIN R31 RECORD"), out.index("R31 kernel"))                 # evidence printed first

    def test_malformed_sections_are_not_verified_with_evidence(self):
        for kw in ({"provisional": {"x": 1}}, {"provisional": [["a", "PASS"]]}, {"check_qa0": []},
                   {"check_lo_only": {"phase": "before"}}, {"initial": [[1, "PASS", {}]]}):
            rc, out, raw = self.run_report(self.rec(**kw))
            self.assertEqual(rc, 2, kw); self.assertIn(raw, out); self.assertIn("is malformed; not reported", out)
            self.assertIn("outer: probe PID namespace", out); self.assertIn("PROBE NOT VERIFIED", out)

    def test_fail_precedence_over_malformed(self):
        r = self.rec(provisional={"x": 1}); r["check_lo_only"]["results"][0][1] = "FAIL"
        rc, out, _ = self.run_report(r); self.assertEqual(rc, 1); self.assertIn("PROBE FAIL", out)

    def test_teardown_counter_error_is_unverified(self):
        def boom(ns): raise RuntimeError("x")
        rc, out, _ = self.run_report(self.rec(), teardown=boom); self.assertEqual(rc, 2); self.assertIn("UNVERIFIED outer", out)

    def test_teardown_survivors_fail(self):
        rc, out, _ = self.run_report(self.rec(), teardown=lambda ns: 3); self.assertEqual(rc, 1)

    def test_non_dict_values_never_traceback(self):
        rc, out, _ = self.run_report({"kernel": 1, "dummy": [], "initial": "x", "pid_ns": 5})
        self.assertEqual(rc, 2); self.assertIn("PROBE NOT VERIFIED", out)


class Rev6h_RV04A(unittest.TestCase):
    """R31-RV04-A (Rev6h): a float literal that overflows to an infinity is rejected; finite values still decode."""
    OVER = ("1e400", "-1e400", "1E999", "-2.5e309", "1.7976931348623159e308")

    def test_strict_json_rejects_overflow_top_and_nested(self):
        for lit in self.OVER:
            for doc in ('{"a":%s}', '{"x":{"y":[1,%s]}}', '[%s]'):
                with self.assertRaises(P.StrictJSONError, msg=doc % lit): P.strict_json(doc % lit)

    def test_record_rejects_overflow(self):
        for lit in self.OVER:
            for body in ('{"x":%s}', '{"a":{"b":[%s]}}'):
                rec, raw_rec, why = None, None, None
                _, rec, why = P.parse_record(("R31-RECORD " + body % lit + "\n").encode())
                self.assertIsNone(rec); self.assertTrue(why and why.startswith("record violates strict JSON"), (lit, why))

    def test_check_output_rejects_overflow(self):
        for lit in self.OVER:
            for body in ('{"phase":"before","t":%s}', '{"phase":"before","r":[{"t":%s}]}'):
                obj, why = P.parse_check_output((body % lit + "\n").encode())
                self.assertIsNone(obj); self.assertTrue(why and why.startswith("stdout violates strict JSON"), (lit, why))

    def test_finite_values_still_accepted(self):
        for lit, want in (("1.7976931348623157e308", 1.7976931348623157e308), ("-1.7976931348623157e308", -1.7976931348623157e308),
                          ("5e-324", 5e-324), ("1e-400", 0.0), ("0.0", 0.0), ("-0.0", -0.0), ("12.5", 12.5), ("1e3", 1000.0)):
            v = P.strict_json('{"a":%s}' % lit)["a"]
            self.assertIsInstance(v, float); self.assertEqual(v, want, lit)
        self.assertEqual(P.strict_json('{"a":10000000000000000000000000000000}')["a"], 10 ** 31)   # big ints are exact, not floats
        self.assertEqual(P.parse_record(b'R31-RECORD {"t":11.999}\n')[2], None)
        self.assertEqual(P.parse_check_output(b'{"phase":"before","t":0.25}\n')[1], None)

    def test_overflowed_timing_cannot_pass(self):
        v = None
        try: v = P.strict_json('{"t":1e400}')["t"]
        except P.StrictJSONError: pass
        self.assertIsNone(v)


class Rev6h_RV04B(unittest.TestCase):
    """R31-RV04-B (Rev6h): the teardown counter is validated before it is compared."""
    def run_td(self, value):
        import contextlib, io, json as J
        T = Review7740831596; rec = T.rec(T())
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf): rc = P.report(J.dumps(rec), rec, 0, lambda ns, v=value: v)
        line = [l for l in buf.getvalue().splitlines() if " outer: " in l]
        self.assertEqual(len(line), 1); return rc, line[0]

    def test_zero_passes(self):
        rc, line = self.run_td(0); self.assertEqual(rc, 0); self.assertTrue(line.startswith("R31 PASS outer"))

    def test_positive_counts_fail(self):
        for v in (1, 2, 999):
            rc, line = self.run_td(v); self.assertEqual(rc, 1, v); self.assertTrue(line.startswith("R31 FAIL outer"), v)

    def test_out_of_contract_values_are_unverified(self):
        class IntSub(int): pass
        for v in (False, True, 0.0, -0.0, 1.0, float("nan"), float("inf"), -1, -5, "0", b"0", None, [], {}, IntSub(0)):
            rc, line = self.run_td(v); self.assertEqual(rc, 2, repr(v)); self.assertTrue(line.startswith("R31 UNVERIFIED outer"), repr(v))

    def test_fail_precedence_kept_with_unverified_counter(self):
        import contextlib, io, json as J
        T = Review7740831596; rec = T.rec(T()); rec["check_lo_only"]["results"][0][1] = "FAIL"
        with contextlib.redirect_stdout(io.StringIO()): rc = P.report(J.dumps(rec), rec, 1, lambda ns: False)
        self.assertEqual(rc, 1)

    def test_production_counter_contract(self):
        import tempfile, os
        with tempfile.TemporaryDirectory() as d:
            r = P.pidns_remaining("pid:[4026532000]", proc=d)
            self.assertIs(type(r), int); self.assertEqual(r, 0)
        self.assertIsNone(P.pidns_remaining("bad", proc="/proc"))


import hashlib, json, re  # R31-D06-A: used only by the appended tests below


# =====================================================================================================================
# R31-D06-A Rev3.2 instrumentation tests: 57 definitions (TA1 13, TA2 13, TA3' 2, TA4 5, TA5 18, TA6 6).
# The original 190 tests above are unchanged. Timing logic uses fake clocks / time-advancing fake readers; real
# fake-browser runs assert outcomes and evidence consistency only, never tight wall-clock thresholds.
# =====================================================================================================================
SECRETS = ("ghp_SECRETTOKEN1234567890", "ab12", "foo/bar.txt", "Alice Example", "bob@example.com",
           "https://evil.example/x", "4111111111111111", "AKIA_CANARY_XYZ")


def _diag_ok(**over):
    """A valid, internally consistent diag (observed to EOF, complete)."""
    d = {"v": 1, "stderr": {"lines": 3, "bytes": 120, "unknown_lines": 1, "unknown_bytes": 40, "long_lines": 0,
                            "unterminated": 0, "unprocessed_bytes": 0,
                            "levels": {"INFO": 0, "WARNING": 1, "ERROR": 1, "FATAL": 0, "VERBOSE": 0, "none": 1},
                            "ids": {"S01": {"count": 2, "first_s": 0.5, "last_s": 1.25}}, "eof": True, "err": None,
                            "complete": True, "incomplete": [], "stop": "eof", "stop_s": 2.0},
         "sig": {"term": {"attempted_s": 2.0, "errno": "ESRCH"}, "kill": {"attempted_s": 2.5, "errno": "ESRCH"},
                 "rc": 0, "rc_seen_by": "loop_poll", "recorded": True}}
    for k, v in over.items():
        if k in d["stderr"]: d["stderr"][k] = v
        else: d[k] = v
    return d


def _diag_with(reasons):
    """A consistent diag for a given reason set (canonical order), or None when the set is contradictory by definition."""
    r = set(reasons)
    eof = "unread" not in r
    if "setup" in r and (eof or "unprocessed" in r): return None     # Rev3.3: setup => nothing read => no unprocessed
    d = _diag_ok()
    e = d["stderr"]; e["eof"] = eof; e["stop"] = "eof" if eof else "deadline"; e["incomplete"] = P._canon(r)
    e["complete"] = eof and not r
    e["err"] = "read" if "read" in r else "process" if "process" in r else None
    e["unprocessed_bytes"] = 7 if "unprocessed" in r else 0
    if "setup" in r:
        e.update(lines=0, bytes=0, unknown_lines=0, unknown_bytes=0, long_lines=0, unterminated=0, ids={},
                 levels=dict.fromkeys(P.DIAG_LEVELS, 0), stop="error", stop_s=None)
    return d


class _FakeReader:
    """Fake fd reader for StderrEvidence: queued chunks, then BlockingIOError, EOF or an exception. `clock`/`cost` make
    every read advance a fake clock (time-advancing reader)."""
    def __init__(self, chunks, end="block", clock=None, cost=0.0):
        self.chunks = list(chunks); self.end = end; self.calls = 0; self.clock = clock; self.cost = cost
    def __call__(self, fd, n):
        self.calls += 1
        if self.clock is not None: self.clock.t += self.cost
        if self.chunks:
            c = self.chunks.pop(0)
            if len(c) > n: self.chunks.insert(0, c[n:]); c = c[:n]
            return c
        if self.end == "eof": return b""
        if isinstance(self.end, BaseException): raise self.end
        raise BlockingIOError()


class _FakeClock:
    def __init__(self, t=0.0, step=0.0):
        self.t, self.step = t, step
    def __call__(self):
        self.t += self.step; return self.t


def _ev(chunks, end="block", clock=None, unreg=None):
    clock = clock or _FakeClock()
    return P.StderrEvidence(7, 0.0, clock, unregister=unreg or (lambda fd: None), reader=_FakeReader(chunks, end))


def _drain_all(E, stop_at=1e9, rounds=100000):
    for _ in range(rounds):
        before = E.reader.calls
        E.pump(stop_at)
        if E.mode == "closed" or E.reader.calls == before: break
    return E


def _bd(E, main_exited=True):
    return P._build_diag(E, {"t0": 0.0, "term": None, "kill": None}, {"main_exited": main_exited}, None)


# ---------------------------------------------------------------------------------------------------------------------
# Deterministic simulation (fake clock, fake Popen/selector/time, real pipes). Used by TA1(3)(10)(11)(12) and TA6(6);
# the contributor control runs the SAME function against the pinned Rev6i module for the 200-schedule comparison.
# ---------------------------------------------------------------------------------------------------------------------
PAYLOAD = {"ok": b"<html><head></head><body>true</body></html>", "bad": b"<html>nope", "none": b"", "big": b"x" * 5000}
FLOOD_LINE = b"[1:1:1219/000000.000000:ERROR:a.cc(1)] spam\n"


SCHED_EXITS = (None, 0.05, 0.3, 0.5, 1.0, 1.7, 2.0, 2.6, 3.3, 4.0, 4.5, 4.9, 5.5, 5.8, 5.95, 5.99, 6.2)


def _schedules():
    """Rev3.3 P3: the 204 DISTINCT underlying fixtures (exit time x stdout kind x stdout close) = 17 x 4 x 3. The stderr
    mode and the reader cost are separate comparison axes, never part of the fixture count."""
    out = [(x, o, c) for x in SCHED_EXITS for o in ("ok", "bad", "none", "big") for c in ("exit", "never", 0.2)]
    assert len(out) == len(set(out)) == 204
    return out


def _simulate(M, exit_t, out_kind, close_t, err_kind, deadline=6, read_cost=0.0, build_cost=0.0, want="tuple"):
    """Run M.browser_online on a fake clock with a scripted fake browser. err_kind: none | flood | hold (stderr never
    closes) | silent. read_cost advances the fake clock per stderr read (time-advancing reader, candidate only)."""
    import selectors as S
    clock = {"t": 0.0}; selects = []
    payload = PAYLOAD[out_kind]
    class Proc:
        def __init__(self, args, stdout=None, stderr=None, stdin=None, env=None, start_new_session=False, close_fds=True):
            self.pid = 999999; self.returncode = None
            r, w = os.pipe(); self.stdout = os.fdopen(r, "rb", buffering=0); self._w = w
            self._pending = payload; self._closed_out = False
            if stderr == subprocess.PIPE:
                er, ew = os.pipe(); self.stderr = os.fdopen(er, "rb", buffering=0); self._ew = ew
                os.set_blocking(ew, False); self._epend = FLOOD_LINE * 3000 if err_kind == "flood" else b""
            else: self.stderr = None; self._ew = None; self._epend = b""
            os.set_blocking(w, False); self._tick()
        def _tick(self):
            t = clock["t"]
            if self._pending and not self._closed_out:
                try: n = os.write(self._w, self._pending[:4096]); self._pending = self._pending[n:]
                except BlockingIOError: pass
            if self._ew is not None and self._epend:
                try: n = os.write(self._ew, self._epend[:8192]); self._epend = self._epend[n:]
                except BlockingIOError: pass
            close_at = exit_t if close_t == "exit" else (None if close_t == "never" else close_t)
            if not self._closed_out and close_at is not None and t >= close_at and not self._pending:
                os.close(self._w); self._closed_out = True
            if (self._ew is not None and exit_t is not None and t >= exit_t and not self._epend and close_t != "never"
                    and err_kind != "hold"):
                os.close(self._ew); self._ew = None
        def poll(self):
            self._tick()
            if exit_t is not None and clock["t"] >= exit_t and self.returncode is None: self.returncode = 0
            return self.returncode
        def wait(self, timeout=None):
            end = clock["t"] + (timeout if timeout is not None else 1e9)
            while clock["t"] < end:
                if self.poll() is not None: return self.returncode
                clock["t"] = min(end, clock["t"] + 0.05); self._tick()
            if self.poll() is None:
                if timeout is not None and timeout >= 5:
                    self.returncode = -15; return self.returncode
                raise subprocess.TimeoutExpired("fake", timeout)
            return self.returncode
    procs = []
    def popen(*a, **k):
        p = Proc(*a, **k); procs.append(p); return p
    class Sub:
        PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
        Popen = staticmethod(popen); run = staticmethod(subprocess.run)
    class Sel(S.DefaultSelector):
        def select(self, timeout=None):
            selects.append((clock["t"], timeout))
            clock["t"] += timeout if timeout else 0.0
            for p in procs: p._tick()
            return []
    class SelShim:
        DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
    class TimeShim:
        @staticmethod
        def monotonic(): return clock["t"]
        @staticmethod
        def sleep(x): clock["t"] += x
        def __getattr__(self, n): import time; return getattr(time, n)
    def end_session(sid, sigrec=None):
        for p in procs:
            if p.returncode is None: p.returncode = -15
            if not p._closed_out:
                try: os.close(p._w)
                except OSError: pass
                p._closed_out = True
            if isinstance(p._ew, int):
                try: os.close(p._ew)
                except OSError: pass
                p._ew = None
        return 0
    saved = {k: getattr(M, k) for k in ("subprocess", "selectors", "time", "_end_session", "_session_pids", "BROWSER_DEADLINE")}
    ev_real = getattr(M, "StderrEvidence", None); bd_real = getattr(M, "_build_diag", None)
    if ev_real is not None and read_cost:
        class TimedEvidence(ev_real):
            def __init__(self, fd, t0, clk, unregister=lambda fd: None, reader=None):
                def timed(fd_, n):
                    clock["t"] += read_cost; return os.read(fd_, n)
                super().__init__(fd, t0, clk, unregister=unregister, reader=timed)
        M.StderrEvidence = TimedEvidence
    if bd_real is not None and build_cost:
        def slow_build(*a, **k):
            clock["t"] += build_cost; return bd_real(*a, **k)
        M._build_diag = slow_build
    M.subprocess, M.selectors, M.time, M._end_session = Sub, SelShim, TimeShim(), end_session
    M._session_pids = lambda sid: []; M.BROWSER_DEADLINE = deadline
    try:
        r = M.browser_online("/fake/chrome", sweep=lambda: 0, live_count=lambda: 0, zombie_count=lambda: 0)
    finally:
        for k, v in saved.items(): setattr(M, k, v)
        if ev_real is not None: M.StderrEvidence = ev_real
        if bd_real is not None: M._build_diag = bd_real
        for p in procs:
            for fd in (p._w if not p._closed_out else None, p._ew if isinstance(p._ew, int) else None):
                if isinstance(fd, int):
                    try: os.close(fd)
                    except OSError: pass
            for f in (p.stdout, p.stderr):
                if f is not None:
                    try: f.close()
                    except OSError: pass
    if want == "full": return r, selects, deadline
    return (r["outcome"], r["value"], r["main_exited"], r["eof"], r["exit"], tuple(r["cleanup_errors"]))


def _rev6i_reference(exit_t, out_kind, close_t, deadline=6):
    """SUPPLEMENTAL in-test transcription of the Rev6i loop's OUTCOME logic over the same fake schedule (stdout only;
    Rev6i discards stderr). Not a substitute for the contributor comparison against the pinned Rev6i source."""
    payload = PAYLOAD[out_kind]; t = 0.0; out = b""; eof = False
    close_at = exit_t if close_t == "exit" else (None if close_t == "never" else close_t)
    def avail(now):
        nonlocal out, eof
        if not eof and len(out) < len(payload): out = payload
        if close_at is not None and now >= close_at and len(out) == len(payload): eof = True
    while True:
        avail(t)
        if len(out) > P.BROWSER_CAP: return ("oversize", None, False, False)
        left = deadline - t
        if left <= 0: return ("timeout", None, False, False)
        if exit_t is not None and t >= exit_t:
            eof = True                          # Rev6i ends the browser's whole session here: every writer closes
            end = min(deadline, t + P.DRAIN_GRACE)
            while not eof and t < end: t = min(end, t + 0.1); avail(t)
            if len(out) > P.BROWSER_CAP: return ("oversize", None, True, eof)
            if not eof: return ("no_eof", None, True, False)
            m = re.fullmatch(rb"\s*<html><head></head><body>(true|false)</body></html>\s*", out)
            return ("parsed" if m else "unparsed", (m.group(1) == b"true") if m else None, True, True)
        t += min(0.1, left)


class D06A_TA1_Drain(_FakeBrowser, unittest.TestCase):
    """T-A1: fair bounded stderr draining integrated without changing stdout/EOF/outcome semantics."""
    FLOOD = "sys.stderr.write('[1:2:1219/000000.000000:ERROR:x.cc(1)] filler line for the flood test\\n' * 16000); sys.stderr.flush()\n"

    def assert_consistent(self, r):
        d = r["diag"]; self.assertTrue(P.valid_diag(d), d); e = d["stderr"]
        if e["eof"]: self.assertEqual(e["stop"], "eof"); self.assertNotIn("unread", e["incomplete"])
        else: self.assertIn("unread", e["incomplete"]); self.assertFalse(e["complete"])
        return e

    def test_01_flood_with_correct_stdout_still_passes(self):
        """Rev3.2: replaces the Rev3.1 assertion stop == main_exit, which raced (2/20 baseline runs saw eof first)."""
        r = self.run_fake(self.FLOOD + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["exit"], r["main_exited"], r["eof"]), ("parsed", True, 0, True, True))
        self.assertEqual(r["cleanup_errors"], []); e = self.assert_consistent(r)
        self.assertIn(e["stop"], ("main_exit", "eof")); self.assertLessEqual(e["lines"], 16000)
        if e["stop"] == "eof": self.assertEqual((e["lines"], e["complete"], e["unprocessed_bytes"]), (16000, True, 0))
        else: self.check_pending(e)                         # Rev3.3 P1 oracle: pending = bytes - lines * line length
        self.assertTrue(P.browser_pass(r, True))

    FLOOD_LEN = len(b"[1:2:1219/000000.000000:ERROR:x.cc(1)] filler line for the flood test\n")

    def check_pending(self, e):
        """Rev3.3 P1 exact oracle for the flood fixture (no cap reached, no long line, no error): every complete line is
        decided; the only undecided bytes are the pending fragment of an unfinished line."""
        pend = e["bytes"] - e["lines"] * self.FLOOD_LEN
        self.assertTrue(0 <= pend < self.FLOOD_LEN, (e["bytes"], e["lines"])); self.assertEqual(e["unprocessed_bytes"], pend)
        self.assertEqual(e["incomplete"], ["unprocessed", "unread"] if pend else ["unread"])

    def test_02_flood_without_stdout_is_timeout(self):
        r = self.run_fake(self.FLOOD + "time.sleep(30)\n")
        self.assertEqual((r["outcome"], r["main_exited"]), ("timeout", False))
        e = self.assert_consistent(r); self.assertEqual(e["stop"], "deadline"); self.check_pending(e)

    def test_03_stderr_held_open_after_main_exit_fake_clock(self):
        r, sel, dl = _simulate(P, 1.0, "ok", "exit", "hold", want="full")
        self.assertEqual((r["outcome"], r["value"], r["eof"]), ("parsed", True, True))
        e = r["diag"]["stderr"]; self.assertTrue(P.valid_diag(r["diag"]))
        self.assertEqual((e["eof"], e["stop"], e["incomplete"]), (False, "main_exit", ["unread"]))
        self.assertLessEqual(e["stop_s"], 1.0 + P.DRAIN_GRACE + 1e-9)

    def test_03b_stderr_held_open_real_subprocess_supplemental(self):
        """Supplemental real-subprocess version: outcome and evidence consistency only, no timing threshold."""
        body = ("c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True, "
                "stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL)\n"
                "open(os.path.join(D, 'child.pid'), 'w').write(str(c.pid))\n"
                "sys.stdout.write(HTML); sys.stdout.flush()\n")
        r = self.run_fake(body)
        self.assertEqual((r["outcome"], r["value"], r["eof"]), ("parsed", True, True))
        e = self.assert_consistent(r); self.assertFalse(e["eof"]); self.assertEqual(e["stop"], "main_exit")

    def test_04_stderr_eof_before_stdout(self):
        r = self.run_fake("sys.stderr.write('x\\n'); sys.stderr.flush(); os.close(2); time.sleep(0.4)\n"
                          "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"]), ("parsed", True))
        e = self.assert_consistent(r); self.assertEqual((e["eof"], e["stop"], e["complete"], e["incomplete"]), (True, "eof", True, []))

    def test_05_stdout_eof_before_stderr(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush(); os.close(1)\n"
                          "sys.stderr.write('late\\n'); sys.stderr.flush(); time.sleep(0.3)\n")
        self.assertEqual((r["outcome"], r["value"], r["main_exited"], r["eof"], r["cleanup_errors"]), ("parsed", True, True, True, []))
        self.assert_consistent(r)

    def _patch_ev(self, **methods):
        real = P.StderrEvidence
        cls = type("PatchedEvidence", (real,), methods)
        P.StderrEvidence = cls; self.addCleanup(setattr, P, "StderrEvidence", real)

    def test_06_stderr_read_error_is_attributed_and_isolated(self):
        base = P.StderrEvidence
        def init(self, fd, t0, clock, unregister=lambda fd: None, reader=None):
            def bad(fd, n): raise OSError(errno.EIO, "injected")
            base.__init__(self, fd, t0, clock, unregister=unregister, reader=bad)
        self._patch_ev(__init__=init)
        r = self.run_fake("sys.stderr.write('x\\n'); sys.stderr.flush(); sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["cleanup_errors"]), ("parsed", True, []))
        e = self.assert_consistent(r); self.assertEqual((e["err"], e["incomplete"], e["stop"]), ("read", ["read", "unread"], "error"))
        self.assertTrue(P.browser_pass(r, True))

    def test_07_processing_error_switches_to_discard_and_keeps_draining(self):
        def line(self, l): raise ValueError("injected")
        self._patch_ev(_line=line)
        r = self.run_fake(self.FLOOD + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["cleanup_errors"]), ("parsed", True, []))
        e = self.assert_consistent(r); self.assertEqual(e["err"], "process"); self.assertIn("process", e["incomplete"])
        self.assertEqual(e["incomplete"], P._canon(e["incomplete"])); self.assertGreaterEqual(e["bytes"], 16000 * 60)

    def test_08_selector_error_propagates_unattributed(self):
        import selectors as S, tempfile as TF
        seen = {}; real_build = P._build_diag; made = []
        def capture(E, sigrec, res, p, setup_failed=False, efb=()):
            seen["inc"] = sorted(E._reasons()) if E is not None else None; seen["err"] = E.err if E is not None else "x"
            return real_build(E, sigrec, res, p, setup_failed, efb)
        class Sel(S.DefaultSelector):
            def select(self, timeout=None): raise RuntimeError("injected select")
        class Shim:
            DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
        class TFShim:
            @staticmethod
            def mkdtemp(*a, **k): d = TF.mkdtemp(*a, **k); made.append(d); return d
        P._build_diag = capture; self.addCleanup(setattr, P, "_build_diag", real_build)
        real_tf = P.tempfile; P.tempfile = TFShim; self.addCleanup(setattr, P, "tempfile", real_tf)
        real_sel = P.selectors; P.selectors = Shim; self.addCleanup(setattr, P, "selectors", real_sel)
        with self.assertRaises(RuntimeError): self.run_fake("time.sleep(30)\n")
        self.assertEqual(len(made), 1); self.assertFalse(os.path.exists(made[0]))
        self.assertEqual((seen["inc"], seen["err"]), (["stopped", "unread"], None))      # not attributed to stderr

    def test_09_stop_at_checked_before_every_read(self):
        E = _ev([b"a" * 4096] * 100, clock=_FakeClock(step=1.0)); E.pump(stop_at=3.5)
        self.assertLessEqual(E.reader.calls, 3)
        E2 = _ev([b"a" * 4096] * 100, clock=_FakeClock(t=10.0)); E2.pump(stop_at=5.0); self.assertEqual(E2.reader.calls, 0)
        E3 = _ev([b"a" * 4096] * 100); E3.pump(stop_at=1e9); self.assertEqual(E3.reader.calls, P.DIAG_PUMP_READS)

    def test_10_generated_schedules_stress_and_reference(self):
        """204 DISTINCT underlying fixtures (Rev3.3 P3). (a) candidate stress: identical outcome tuples with stderr silent vs flooded;
        (b) SUPPLEMENTAL in-test Rev6i transcription agrees on outcome/value/main_exited/eof. The comparison against the
        pinned Rev6i SOURCE is a separately counted contributor control."""
        sch = _schedules(); self.assertEqual(len(set(sch)), 204)    # Rev3.3 P3: 204 distinct underlying fixtures
        diffs, refd, outs = [], [], set()
        for (x, o, c) in sch:
            quiet = _simulate(P, x, o, c, "none"); flood = _simulate(P, x, o, c, "flood")
            outs.add(quiet[0])
            if quiet != flood: diffs.append(((x, o, c), quiet, flood))
            ref = _rev6i_reference(x, o, c)
            if quiet[:4] != ref: refd.append(((x, o, c), quiet[:4], ref))
        self.assertEqual(diffs, []); self.assertEqual(refd, [])
        self.assertTrue({"parsed", "timeout", "unparsed", "oversize"} <= outs, outs)

    NEAR = ((0.0, "parsed_or_timeout"), (0.5, "parsed_or_timeout"), (1.0, "parsed"), (2.0, "parsed"), (4.0, "parsed"))

    def test_11_near_deadline_cases_predeclared(self):
        """Valid stdout, stderr flood, time-advancing reader (cost c per read; W = 16 c = the maximum cumulative work of
        one pump). Exit at deadline - k*W. Predeclared: k >= 1 -> parsed (as without stderr); k < 1 -> parsed or timeout
        (the disclosed bounded perturbation). Every tuple is recorded in the assertion message."""
        c = 0.002; W = P.DIAG_PUMP_READS * c; rows = []
        for k, want in self.NEAR:
            ex = 6 - k * W
            got = _simulate(P, ex, "ok", "exit", "flood", read_cost=c); quiet = _simulate(P, ex, "ok", "exit", "silent")
            rows.append((k, ex, got[:4], quiet[:4]))
            if want == "parsed": self.assertEqual(got[:4], ("parsed", True, True, True), rows)
            else: self.assertIn(got[0], ("parsed", "timeout"), rows)
            self.assertNotIn(got[0], ("oversize", "unparsed", "no_eof"), rows)

    def test_12_remaining_wait_recomputed_after_pump(self):
        """When the pump uses up the remaining time, no select is issued with a stale timeout and the next iteration
        reports timeout (no oversize in this fixture)."""
        r, sel, dl = _simulate(P, None, "none", "never", "flood", read_cost=0.05, want="full")
        self.assertEqual(r["outcome"], "timeout")
        for t, timeout in sel: self.assertTrue(t < dl and 0 < timeout <= dl - t + 1e-9, (t, timeout))


class D06A_TA2_Classify(unittest.TestCase):
    """T-A2: classification only; no raw bytes retained or published."""

    def test_01_each_template_first_match(self):
        for cid, subs in P.DIAG_TABLE:
            for sub in subs:
                E = _drain_all(_ev([b"[1:2:1219/000000.000000:ERROR:z.cc(9)] pre " + sub + b" post\n"], end="eof"))
                self.assertEqual(list(E.ids), [cid], (cid, sub))
        E = _drain_all(_ev([b"system_bus_socket Failed to connect to the bus\n"], end="eof")); self.assertEqual(list(E.ids), ["S01"])

    def test_02_unknown_line_counts_only(self):
        E = _drain_all(_ev([b"nothing recognizable here\n"], end="eof")); d = E.as_dict()
        self.assertEqual((d["unknown_lines"], d["unknown_bytes"], d["ids"], d["complete"]), (1, 25, {}, True))

    def test_03_secret_shaped_content_never_published(self):
        data = ("\n".join(SECRETS) + "\n[1:2:1219/000000.000000:ERROR:x.cc(1)] Fontconfig " + " ".join(SECRETS) + "\n").encode()
        E = _drain_all(_ev([data], end="eof")); blob = json.dumps(_bd(E))
        for s in SECRETS: self.assertNotIn(s, blob)

    def test_04_diag_json_contains_only_fixed_tokens(self):
        data = b"".join(b"[1:2:1219/000000.000000:WARNING:q.cc(2)] " + s.encode() + b" proxy zygote\n" for s in SECRETS)
        E = _drain_all(_ev([data], end="eof")); d = _bd(E, main_exited=False); self.assertTrue(P.valid_diag(d))
        strings = set()
        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items(): strings.add(k); walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
            elif isinstance(o, str): strings.add(o)
        walk(d)
        allowed = (set(P.DIAG_IDS) | set(P.DIAG_LEVELS) | set(P.DIAG_INCOMPLETE) | set(P.DIAG_STOP) | set(P.DIAG_ERRNO)
                   | set(P.DIAG_RC_SEEN) | {"v", "stderr", "sig", "lines", "bytes", "unknown_lines", "unknown_bytes", "long_lines",
                   "unterminated", "unprocessed_bytes", "levels", "ids", "eof", "err", "complete", "incomplete", "stop",
                   "stop_s", "count", "first_s", "last_s", "term", "kill", "rc", "rc_seen_by", "attempted_s", "errno", "recorded"})
        self.assertEqual(strings - allowed, set())

    def test_05_fragmented_line_across_reads(self):
        E = _drain_all(_ev([b"[1:2:1219/0", b"00000.000000:FATAL:a.cc(1)] Check fa", b"iled: x\n"], end="eof"))
        self.assertEqual((E.lines, list(E.ids), E.levels["FATAL"]), (1, ["S12"], 1))

    def test_06_long_line_counted_not_classified(self):
        E = _drain_all(_ev([b"z" * 10240 + b"\nshort Fontconfig\n"], end="eof"))
        self.assertEqual((E.long_lines, E.lines, list(E.ids), sum(E.levels.values())), (1, 2, ["S08"], 1))
        self.assertLessEqual(len(E.buf), P.DIAG_LINE_CAP)

    def test_07_true_eof_unterminated_final_line(self):
        E = _drain_all(_ev([b"one\nheadless at the end"], end="eof")); d = _bd(E)
        self.assertEqual((E.lines, E.unterminated, list(E.ids)), (2, 1, ["S16"])); self.assertTrue(P.valid_diag(d))
        self.assertEqual((d["stderr"]["complete"], d["stderr"]["incomplete"]), (True, []))
        E2 = _drain_all(_ev([b"one\nheadless at the end"], end="block")); E2.finalize("deadline"); d2 = _bd(E2, main_exited=False)
        self.assertEqual((E2.lines, E2.unterminated, list(E2.ids)), (1, 0, []))             # no EOF: fragment never classified
        self.assertEqual((d2["stderr"]["incomplete"], d2["stderr"]["bytes"], d2["stderr"]["unprocessed_bytes"]),
                         (["unprocessed", "unread"], 23, 19))                  # Rev3.3 P1: the 19-byte fragment, exactly

    def test_08_invalid_utf8_and_nuls(self):
        E = _drain_all(_ev([b"\xff\xfe\x00\x00 inotify \x80\x81\n\x00\x00\n"], end="eof"))
        self.assertEqual((E.lines, list(E.ids), E.unknown_lines), (2, ["S14"], 1)); self.assertTrue(P.valid_diag(_bd(E)))

    def test_09_processing_cap_accounting(self):
        old = P.DIAG_PROCESS_CAP; P.DIAG_PROCESS_CAP = 1001; self.addCleanup(setattr, P, "DIAG_PROCESS_CAP", old)
        E = _drain_all(_ev([b"a\n" * 400, b"Fontconfig\n" * 100], end="eof")); d = _bd(E)
        self.assertEqual(E.processed, 1001); self.assertEqual(E.processed + E.unprocessed, E.bytes)
        # Rev3.3 P1 oracle: 400 x "a\n" (800) + 18 x "Fontconfig\n" (198) decided; 3-byte cap-cut fragment + 899 excess not
        self.assertEqual((E.bytes, d["stderr"]["unprocessed_bytes"], E.unprocessed), (1900, 902, 899))
        self.assertIn("unprocessed", d["stderr"]["incomplete"]); self.assertTrue(P.valid_diag(d))
        self.assertEqual(E.unterminated, 0)                       # the fragment cut by the cap is never a classified line

    def test_10_level_parsing(self):
        lines = [b"[12:34:1219/000000.000000:INFO:a.cc(1)] m", b"[12:34:1219/000000.000000:VERBOSE1:a.cc(1)] m",
                 b"[x:34:1219/0:ERROR:a.cc(1)] m", b"[12:34:t:WEIRD:a.cc(1)] m", b"no prefix ERROR here"]
        E = _drain_all(_ev([b"\n".join(lines) + b"\n"], end="eof"))
        self.assertEqual(E.levels, {"INFO": 1, "WARNING": 0, "ERROR": 0, "FATAL": 0, "VERBOSE": 1, "none": 3})

    def test_11_counter_saturation(self):
        self.assertEqual(P._sat(P.DIAG_COUNT_MAX + 5), P.DIAG_COUNT_MAX)
        E = _ev([]); E.lines = P.DIAG_COUNT_MAX; E._line(b"x"); self.assertEqual(E.lines, P.DIAG_COUNT_MAX)
        E.ids["S01"] = [P.DIAG_COUNT_MAX, 0.0, 0.0]; E._line(b"Failed to connect to the bus"); self.assertEqual(E.ids["S01"][0], P.DIAG_COUNT_MAX)

    def test_12_measured_operation_counts(self):
        """Measured, not derived from input length: actual _line calls, bytes passed to _line, and substring checks
        (counted by iterating the table). The C-level substring search cost itself is NOT measured (disclosed)."""
        calls = {"line": 0, "bytes": 0, "checks": 0}
        class CountTuple(tuple):
            def __iter__(s):
                for x in tuple.__iter__(s): calls["checks"] += 1; yield x
        table = tuple((cid, CountTuple(subs)) for cid, subs in P.DIAG_TABLE)
        old = P.DIAG_TABLE; P.DIAG_TABLE = table; self.addCleanup(setattr, P, "DIAG_TABLE", old)
        real = P.StderrEvidence._line
        def counted(self, line):
            calls["line"] += 1; calls["bytes"] += len(line); return real(self, line)
        data = (b"Zygot" * 50 + b"\n") * 300 + b"Fontconfig hit\n" * 7
        E = _ev([data], end="eof"); E._line = counted.__get__(E); _drain_all(E)
        expected_lines = data.count(b"\n")                       # independent count from the input
        total_subs = sum(len(s) for _, s in old)
        self.assertEqual(calls["line"], expected_lines); self.assertEqual(E.lines, expected_lines)
        self.assertLessEqual(calls["bytes"], E.processed)
        self.assertLessEqual(calls["checks"], calls["line"] * total_subs); self.assertGreater(calls["checks"], 0)

    @staticmethod
    def _fail_line(E, nth):
        """Make the nth _line call of E raise (instance override; the real method is used otherwise)."""
        real = E._line; n = {"c": 0}
        def f(line):
            n["c"] += 1
            if n["c"] == nth: raise RuntimeError("injected _line")
            return real(line)
        E._line = f

    def rev33_accounting(self):
        """Rev3.3 P1: every observed byte is either decided (complete line incl. its newline, counted overlong line and its
        skipped tail, true-EOF flushed line) or known-unprocessed; exact oracles from the scripted input bytes."""
        def st(E, **k): return _bd(E, **k)["stderr"]
        # mid-chunk failure: "abcdef\n" decided (7); failing "xyz\n" + "TAIL" + 5 discarded bytes are not (13)
        E = _ev([b"abc", b"def\nxyz\nTAIL", b"more\n"], end="eof"); self._fail_line(E, 2); _drain_all(E); e = st(E)
        self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"], e["err"]), (20, 13, ["process", "unprocessed"], "process"))
        self.assertTrue(P.valid_diag(_bd(E)))
        # failure on a line with earlier buffered bytes: "ok\n" decided (3); "ab" + "cd\n" + "rest" are not (9)
        E = _ev([b"ok\nab", b"cd\nrest"], end="eof"); self._fail_line(E, 2); _drain_all(E); e = st(E)
        self.assertEqual((e["bytes"], e["unprocessed_bytes"]), (12, 9)); self.assertTrue(P.valid_diag(_bd(E)))
        # failed true-EOF flush: "line\n" decided (5); the 4-byte final fragment is not
        E = _ev([b"line\nfrag"], end="eof"); self._fail_line(E, 2); _drain_all(E); e = st(E)
        self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"]), (9, 4, ["process", "unprocessed"]))
        self.assertTrue(P.valid_diag(_bd(E)))
        # processing cap 10: "0123\n" decided (5); cap-cut "56789" (5) + excess "abc\n" (4) are not, with and without EOF
        old = P.DIAG_PROCESS_CAP; P.DIAG_PROCESS_CAP = 10
        try:
            E = _drain_all(_ev([b"0123\n56789abc\n"], end="eof")); e = st(E)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"], e["unterminated"]), (14, 9, ["unprocessed"], 0))
            E = _drain_all(_ev([b"0123\n56789abc\n"], end="block")); E.finalize("deadline"); e = st(E, main_exited=False)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"]), (14, 9, ["unprocessed", "unread"]))
        finally: P.DIAG_PROCESS_CAP = old
        # overlong line + skipped tail + newline, and the newline found immediately after a full buffer: all decided
        for chunks, lines, long_ in (([b"x" * 5000 + b"\nok\n"], 2, 1), ([b"ok\n" + b"q" * 9000], 2, 1),
                                     ([b"y" * 4096, b"z\n"], 1, 1), ([b"y" * 4096, b"\n"], 1, 0)):
            E = _drain_all(_ev(chunks, end="eof")); e = st(E)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["lines"], e["long_lines"], e["complete"]),
                             (sum(map(len, chunks)), 0, lines, long_, True), chunks)
        # repeated finalize is idempotent
        E = _drain_all(_ev([b"one\ntwo"], end="block")); E.finalize("deadline"); a = st(E, main_exited=False)
        E.finalize("deadline"); self.assertEqual(st(E, main_exited=False), a); self.assertEqual(a["unprocessed_bytes"], 3)
        # saturation after prior decided bytes: known discarded bytes never collapse to 0 (naive bytes - decided would)
        oldmax = P.DIAG_COUNT_MAX; P.DIAG_COUNT_MAX = 50
        try:
            E = _drain_all(_ev([b"abcd\n" * 8], end="block"))               # 40 decided first, then 70 read in discard mode
            E.mode = "discard"; E.err = "process"; E.incomplete.add("process")
            E.reader.chunks = [b"Z" * 30]; E.reader.end = "block"; _drain_all(E); e = st(E)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"]), (50, 30))  # observed 70 (saturated), 30 known
            E.reader.chunks = [b"Z" * 40]; E.reader.end = "eof"; _drain_all(E); e = st(E)
            self.assertEqual((e["bytes"], e["unprocessed_bytes"], e["incomplete"]), (50, 50, ["process", "unprocessed"]))
            self.assertTrue(P.valid_diag(_bd(E)))                             # saturated: sum checks skipped, bound kept
        finally: P.DIAG_COUNT_MAX = oldmax

    def test_13_eof_overlong_discard_and_combined_reasons(self):
        E = _drain_all(_ev([b"ok\n" + b"q" * 9000], end="eof"))                 # overlong unterminated at true EOF
        self.assertEqual((E.long_lines, E.unterminated, E.lines), (1, 1, 2)); self.assertTrue(P.valid_diag(_bd(E)))
        E2 = _ev([b"one\nheadless tail"], end="eof"); E2.mode = "discard"; E2.incomplete.add("process"); E2.err = "process"
        _drain_all(E2); self.assertEqual((E2.lines, E2.unterminated, list(E2.ids)), (0, 0, []))   # discard: never classified
        self.assertEqual((_bd(E2)["stderr"]["bytes"], _bd(E2)["stderr"]["unprocessed_bytes"]), (17, 17))   # Rev3.3: 17/17
        self.rev33_accounting()
        old = P.DIAG_PROCESS_CAP; P.DIAG_PROCESS_CAP = 10; self.addCleanup(setattr, P, "DIAG_PROCESS_CAP", old)
        E3 = _ev([b"0123456789abcdef\n"]); E3.err = "process"; E3.incomplete.add("process"); _drain_all(E3); E3.finalize("deadline")
        d3 = _bd(E3, main_exited=False)
        self.assertEqual(d3["stderr"]["incomplete"], ["process", "unprocessed", "unread"]); self.assertTrue(P.valid_diag(d3))


class D06A_TA3_Invariants(_FakeBrowser, unittest.TestCase):
    """T-A3': no snapshot; no D06-A code path touches /proc; the diag schema has no snapshot keys."""
    NEW = {"pump", "_feed", "_line", "finalize", "_eof_flush", "_reasons", "as_dict", "_stop", "_close", "_build_diag",
           "_empty_stderr", "valid_diag", "rebuild_diag", "revalidated", "_canon", "emitted_record", "_scrub", "_has_diag",
           "diag_status", "_safe_id", "parse_reason", "_sig_note", "_sig_try"}

    def test_01_no_proc_access_from_d06a_code(self):
        import builtins, inspect
        hits = []
        def wrap(fn):
            def w(path, *a, **k):
                pth = path.decode() if isinstance(path, bytes) else str(path) if not isinstance(path, int) else ""
                if pth.startswith("/proc"): hits.append({f.function for f in inspect.stack()[1:12]})
                return fn(path, *a, **k)
            return w
        saved = (builtins.open, os.open, os.listdir, os.scandir, os.stat, os.readlink)
        builtins.open, os.open, os.listdir, os.scandir, os.stat, os.readlink = map(wrap, saved)
        try: r = self.run_fake(D06A_TA1_Drain.FLOOD + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        finally: builtins.open, os.open, os.listdir, os.scandir, os.stat, os.readlink = saved
        self.assertEqual(r["outcome"], "parsed")
        self.assertEqual([h & self.NEW for h in hits if h & self.NEW], [])
        self.assertTrue(all(h & {"_session_pids", "_other_uid_pids", "_proc_state"} for h in hits))

    def test_02_schema_rejects_snapshot_keys(self):
        self.assertTrue(P.valid_diag(_diag_ok()))
        d = _diag_ok(); d["snap"] = {"procs": []}; self.assertFalse(P.valid_diag(d))
        d = _diag_ok(); d["stderr"]["procs"] = []; self.assertFalse(P.valid_diag(d))


class D06A_TA4_Signals(_FakeBrowser, unittest.TestCase):
    """T-A4: signals attempted and exit observation recorded as facts; no extra poll."""

    def test_01_main_exits_before_deadline(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush()\n"); g = r["diag"]["sig"]
        self.assertEqual((g["rc"], g["rc_seen_by"], g["recorded"]), (0, "loop_poll", True))
        self.assertIsNotNone(g["term"]["attempted_s"]); self.assertIn(g["term"]["errno"], ("ok", "ESRCH"))

    def test_02_term_handled(self):
        r = self.run_fake("time.sleep(30)\n"); g = r["diag"]["sig"]
        self.assertEqual(r["outcome"], "timeout"); self.assertEqual((g["rc"], g["rc_seen_by"]), (-15, "reap"))
        self.assertEqual(g["term"]["errno"], "ok")

    def test_03_term_ignored_then_kill(self):
        r = self.run_fake("import signal\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\ntime.sleep(30)\n"); g = r["diag"]["sig"]
        self.assertEqual((g["rc"], g["rc_seen_by"], g["term"]["errno"], g["kill"]["errno"]), (-9, "reap", "ok", "ok"))
        self.assertLessEqual(g["term"]["attempted_s"], g["kill"]["attempted_s"])

    def test_04_esrch_recorded(self):
        c = subprocess.Popen([sys.executable, "-c", "pass"], start_new_session=True); c.wait()
        rec = {"t0": 0.0, "term": None, "kill": None}; P._end_session(c.pid, rec)
        self.assertEqual((rec["term"]["errno"], rec["kill"]["errno"]), ("ESRCH", "ESRCH"))

    def test_05_no_extra_poll_call_site(self):
        import inspect
        self.assertEqual(inspect.getsource(P.browser_online).count(".poll()"), 1)


class D06A_TA5_Report(unittest.TestCase):
    """T-A5: validation and redaction at the final report boundary; status from the sanitized projection only."""
    def rec(self, **kw):
        T = Review7740831596; return T.rec(T(), **kw)

    def with_diag(self, diag_before, diag_after=None, **kw):
        r = self.rec(**kw)
        for sect, phase, d in (("check_lo_only", "before", diag_before), ("check_qa0", "after", diag_after)):
            for e in r[sect]["results"]:
                if e[0] == P.id_browser(phase):
                    e[2] = dict(e[2]) if isinstance(e[2], dict) else {}
                    if d is not None: e[2]["diag"] = d
        return r

    def run_report(self, rec, raw=None, inner_rc=0, teardown=lambda ns: 0):
        import contextlib, io, json as J
        buf = io.StringIO()
        raw = raw if raw is not None else J.dumps(rec, sort_keys=True, separators=(",", ":"))
        with contextlib.redirect_stdout(buf): rc = P.report(raw, rec, inner_rc, teardown)
        return rc, buf.getvalue(), raw

    @staticmethod
    def printed_record(out):
        a = out.index("----- BEGIN R31 RECORD"); a = out.index("\n", a) + 1; b = out.index("\n----- END R31 RECORD")
        return out[a:b]

    def emitted_diag(self, out, phase="before"):
        rec = json.loads(self.printed_record(out)); sect = "check_lo_only" if phase == "before" else "check_qa0"
        for e in rec[sect]["results"]:
            if e[0] == P.id_browser(phase): return e[2].get("diag")

    def test_01_no_diag_emitted_equals_raw(self):
        rc, out, raw = self.run_report(self.rec())
        self.assertEqual(rc, 0); self.assertEqual(self.printed_record(out), raw)
        h = hashlib.sha256(raw.encode()).hexdigest()
        self.assertIn("R31-RECORD-SHA256 %s" % h, out); self.assertIn("R31-EMITTED-RECORD-SHA256 %s" % h, out)
        self.assertIn("R31 DIAG NOT VERIFIED before (missing)", out); self.assertIn("R31 DIAG NOT VERIFIED after (missing)", out)

    def test_02_valid_diag_is_rebuilt_and_revalidated(self):
        d = _diag_ok(); r = self.with_diag(d, _diag_ok())
        text, disp = P.emitted_record(json.dumps(r), r)
        got = disp["check_lo_only"]["results"][[e[0] for e in r["check_lo_only"]["results"]].index(P.id_browser("before"))][2]["diag"]
        self.assertIsNot(got, d); self.assertEqual(got, d); self.assertIsNot(got["stderr"], d["stderr"]); self.assertTrue(P.valid_diag(got))
        rc, out, _ = self.run_report(r); self.assertEqual(rc, 0); self.assertIn("R31 DIAG OK before", out); self.assertIn("R31 DIAG OK after", out)

    def test_03_malformed_and_contradictory_withheld(self):
        bad = []
        d = _diag_ok(); d["stderr"]["CANARY_EXTRA"] = "CANARY_TXT_1"; bad.append(d)
        d = _diag_ok(); d["stderr"]["stop_s"] = float("nan"); bad.append(d)
        d = _diag_ok(); d["stderr"]["stop"] = "CANARY_ENUM_2"; bad.append(d)
        d = _diag_ok(); d["stderr"]["ids"]["S02"] = {"count": 1, "first_s": 0.0, "last_s": 0.0, "x": {"CANARY_NEST_3": 1}}; bad.append(d)
        d = _diag_ok(); d["sig"]["rc"] = True; bad.append(d)
        d = _diag_ok(); del d["sig"]["recorded"]; bad.append(d)
        d = _diag_ok(eof=False, stop="deadline"); bad.append(d)                                  # complete without EOF
        d = _diag_ok(incomplete=["unread"], complete=True, eof=False, stop="deadline"); bad.append(d)
        d = _diag_ok(incomplete=["unread"], complete=False); bad.append(d)                       # EOF and unread together
        d = _diag_ok(incomplete=["unread", "read"], complete=False, eof=False, stop="deadline", err="read"); bad.append(d)   # order
        d = _diag_ok(incomplete=["read", "read", "unread"], complete=False, eof=False, stop="deadline", err="read"); bad.append(d)
        d = _diag_ok(lines=4); bad.append(d)                                                     # counts don't add up
        d = _diag_ok(unprocessed_bytes=130, incomplete=["unprocessed"], complete=False); bad.append(d)   # Rev3.3: > bytes
        d = _diag_ok(unprocessed_bytes=5); bad.append(d)                                         # Rev3.3: bytes, no reason
        d = _diag_ok(incomplete=["unprocessed"], complete=False); bad.append(d)                  # Rev3.3: reason, no bytes
        for d in bad:
            self.assertFalse(P.valid_diag(d))
            text, disp = P.emitted_record("{}", self.with_diag(d))
            self.assertIn(json.dumps(P.withheld_diag("malformed"), sort_keys=True, separators=(",", ":")), text)
            for c in ("CANARY_TXT_1", "CANARY_ENUM_2", "CANARY_NEST_3"): self.assertNotIn(c, text)
        old = P.DIAG_CAP; P.DIAG_CAP = 100; self.addCleanup(setattr, P, "DIAG_CAP", old)
        self.assertFalse(P.valid_diag(_diag_ok()))
        text, _ = P.emitted_record("{}", self.with_diag(_diag_ok())); self.assertIn('"reason":"malformed"', text)

    def test_04_malicious_diag_secrets_never_printed(self):
        d = _diag_ok(); d["stderr"]["err"] = SECRETS[0]; d["stderr"]["levels"][SECRETS[1]] = 1
        d["stderr"]["ids"][SECRETS[2]] = {"count": 1, "first_s": 0.0, "last_s": 0.0}; d[SECRETS[3]] = list(SECRETS[4:])
        r = self.with_diag(d, {"msg": " ".join(SECRETS)})
        raw = json.dumps(r, sort_keys=True, separators=(",", ":"))
        rc, out, _ = self.run_report(r, raw=raw)
        for s in SECRETS: self.assertNotIn(s, out)
        h1 = re.search(r"R31-RECORD-SHA256 ([0-9a-f]{64})", out).group(1); h2 = re.search(r"R31-EMITTED-RECORD-SHA256 ([0-9a-f]{64})", out).group(1)
        self.assertEqual(h1, hashlib.sha256(raw.encode()).hexdigest()); self.assertNotEqual(h1, h2); self.assertEqual(rc, 0)

    def test_05_unexpected_location_in_display_fields(self):
        r = self.rec(kernel={"diag": {"x": SECRETS[0]}}, dummy={"created": True, "ipv6_disabled": True, "diag": SECRETS[4]})
        r["diag"] = SECRETS[5]; r["initial"][0][2] = {"diag": SECRETS[6]}; r["pid_ns"] = "pid:[4026532000]"
        rc, out, _ = self.run_report(r)
        for s in (SECRETS[0], SECRETS[4], SECRETS[5], SECRETS[6]): self.assertNotIn(s, out)
        self.assertIn('"reason": "unexpected_location"', out.split("R31 kernel: ", 1)[1].split("\n", 1)[0])
        self.assertIn("unexpected_location", out.split("R31 dummy: ", 1)[1].split("\n", 1)[0])

    def test_06_sanitizer_exception_prints_no_record(self):
        real = P._scrub
        def boom(*a, **k): raise RuntimeError("INJECTED_EXCEPTION_TEXT " + SECRETS[0])
        P._scrub = boom; self.addCleanup(setattr, P, "_scrub", real)
        rc, out, raw = self.run_report(self.with_diag(_diag_ok()))
        self.assertNotIn("BEGIN R31 RECORD", out); self.assertNotIn(raw, out); self.assertNotIn("INJECTED_EXCEPTION_TEXT", out)
        self.assertNotIn(SECRETS[0], out); self.assertIn("R31 EMITTED RECORD: none", out)
        self.assertIn("outer: probe PID namespace withheld", out); self.assertEqual(rc, 2)

    def test_07_core_malformed_still_fails_closed(self):
        r = self.with_diag({"leak": SECRETS[0]}); r["check_qa0"] = {"phase": "after", "results": "CANARY_CORE"}
        rc, out, _ = self.run_report(r)
        self.assertEqual(rc, 2); self.assertIn("R31 UNVERIFIED section check_qa0 is malformed", out)
        self.assertNotIn(SECRETS[0], out); self.assertEqual(P.verdict_of(r), 2)

    def run_outer(self, stdout_bytes):
        import contextlib, io
        class CP: pass
        cp = CP(); cp.stdout = stdout_bytes; cp.stderr = b""; cp.returncode = 1
        saved = (P.subprocess, os.geteuid, P.trusted_path, P.sha256_file)
        class Sub:
            def run(*a, **k): return cp
            PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL
        P.subprocess = Sub; os.geteuid = lambda: 0; P.trusted_path = lambda c: None; P.sha256_file = lambda c: "0" * 64
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()): rc = P.outer("/x")
        finally: P.subprocess, os.geteuid, P.trusted_path, P.sha256_file = saved
        return rc, buf.getvalue()

    def test_08_unparseable_variants_withhold_all_output(self):
        variants = [b'R31-RECORD {"di\\u0061g":"CANARY_ESC"}garbage CANARY_ESC2\n',
                    b'R31-RECORD {"check_qa0":{"results":[["x","PASS",{"dia',
                    b'R31-RECORD {not json CANARY_MAL}\n', b'\x00\xffCANARY_BIN\xfe' * 50,
                    b'R31-RECORD {"a":' + b'CANARY_TAIL ' * 1000,
                    b'R31-RECORD {"CANARY_DUP":1,"CANARY_DUP":2}\n', b'R31-RECORD {"CANARY_OVF":1e400}\n',
                    b'R31-RECORD [1]\nR31-RECORD {"CANARY_TWO":1}\n']
        for v in variants:
            rc, out = self.run_outer(v)
            self.assertEqual(rc, 2, v[:40]); self.assertNotIn("CANARY", out, v[:40])
            self.assertIn("output withheld (inner stdout bytes=%d, sha256=%s)" % (len(v), hashlib.sha256(v).hexdigest()), out)
            self.assertRegex(out, r"record unparseable \(reason=(utf8|marker_count|marker_line|strict_json|json|not_object|other), inner rc=1\)")

    def test_09_multi_reason_emitted_canonical_and_revalidated(self):
        import itertools
        seen = 0
        for n in range(1, len(P.DIAG_INCOMPLETE) + 1):
            for combo in itertools.combinations(P.DIAG_INCOMPLETE, n):
                for order in (combo, tuple(reversed(combo))):
                    d = _diag_with(order)
                    if d is None: continue
                    self.assertTrue(P.valid_diag(d), combo)
                    rc, out, _ = self.run_report(self.with_diag(d, _diag_ok()))
                    ed = self.emitted_diag(out)
                    self.assertTrue(P.valid_diag(ed), combo); self.assertEqual(ed["stderr"]["incomplete"], P._canon(combo))
                    self.assertIn("R31 DIAG INCOMPLETE before (%s)" % ",".join(P._canon(combo)), out)
                    self.assertEqual(rc, 0); seen += 1
        self.assertGreater(seen, 40)
        d = _diag_with(["unread", "setup"]); d["stderr"]["incomplete"] = ["unprocessed", "unread", "setup"]
        d["stderr"]["unprocessed_bytes"] = 1; self.assertFalse(P.valid_diag(d))    # Rev3.3: setup read nothing
        # rebuilt-object revalidation: a valid input whose REBUILD is invalid must be withheld, and the status line must
        # come from that emitted (withheld) projection, never from the original record
        real = P.rebuild_diag
        def broken(d):
            r = real(d); del r["sig"]["recorded"]; return r
        P.rebuild_diag = broken; self.addCleanup(setattr, P, "rebuild_diag", real)
        d = _diag_with(["read", "unread"]); self.assertTrue(P.valid_diag(d))
        rc, out, _ = self.run_report(self.with_diag(d, _diag_ok()))
        self.assertEqual(self.emitted_diag(out), P.withheld_diag("malformed"))
        self.assertIn("R31 DIAG NOT VERIFIED before (malformed)", out); self.assertNotIn("R31 DIAG INCOMPLETE before", out)

    def test_10_browser_pass_parity(self):
        import random
        good = {"outcome": "parsed", "exit": 0, "survivors": 0, "profile_removed": True, "main_exited": True, "eof": True,
                "cleanup_errors": [], "teardown_seconds": 0.1, "cleanup_seconds": 0.2}
        for want in (True, False):                          # fixed cases whose core result is PASS (Rev3.2 run-1 M5 gap)
            b = dict(good, value=want); self.assertTrue(P.browser_pass(dict(b), want))
            for d in (_diag_ok(), P.withheld_diag("malformed"), {"junk": 1}, _diag_with(["read", "unread"]), None):
                self.assertTrue(P.browser_pass(dict(b, diag=d), want), d)
        rnd = random.Random(20261221)
        for _ in range(50):
            b = {"outcome": rnd.choice(["parsed", "timeout", "no_eof"]), "value": rnd.choice([True, False, None]),
                 "exit": rnd.choice([0, 1, -15]), "survivors": rnd.choice([0, 1]), "profile_removed": rnd.choice([True, False]),
                 "main_exited": rnd.choice([True, False]), "eof": rnd.choice([True, False]), "cleanup_errors": rnd.choice([[], ["x"]]),
                 "teardown_seconds": rnd.choice([0.1, 99.0]), "cleanup_seconds": rnd.choice([0.2, 99.0])}
            for want in (True, False):
                base = P.browser_pass(dict(b), want)
                for d in (_diag_ok(), P.withheld_diag("malformed"), {"junk": 1}, _diag_with(["read", "unread"])):
                    self.assertEqual(P.browser_pass(dict(b, diag=d), want), base)

    def test_11_cross_verdict_core_neutrality(self):
        variants = [None, _diag_ok(), _diag_with(["stopped", "unread"]), P.withheld_diag("malformed"), {"x": 1},
                    P.withheld_diag("unexpected_location")]
        for core in ("ok", "fail", "unverified"):
            codes = set()
            for d in variants:
                r = self.with_diag(d, d)
                if core == "fail": r["check_lo_only"]["results"][0][1] = "FAIL"
                if core == "unverified": r["check_qa0"] = {"phase": "after", "results": "malformed"}
                codes.add((P.verdict_of(r), self.run_report(r)[0]))
            r = self.rec(); r["dummy"]["diag"] = {"x": 1}
            if core == "fail": r["check_lo_only"]["results"][0][1] = "FAIL"
            if core == "unverified": r["check_qa0"] = {"phase": "after", "results": "malformed"}
            codes.add((P.verdict_of(r), self.run_report(r)[0]))
            self.assertEqual(codes, {{"ok": (0, 0), "fail": (1, 1), "unverified": (2, 2)}[core]}, core)

    def test_12_emitted_hash_matches_printed_text(self):
        for r in (self.rec(), self.with_diag(_diag_ok(), {"bad": SECRETS[0]})):
            rc, out, _ = self.run_report(r)
            txt = self.printed_record(out)
            self.assertIn("R31-EMITTED-RECORD-SHA256 %s" % hashlib.sha256(txt.encode()).hexdigest(), out)

    def test_13_total_output_bound(self):
        d = _diag_ok(); n = len(P.DIAG_IDS)
        d["stderr"]["ids"] = {i: {"count": 1, "first_s": 30.999, "last_s": 30.999} for i in P.DIAG_IDS}
        d["stderr"].update(unknown_lines=0, unknown_bytes=0, lines=n, levels=dict(P.DIAG_LEVELS and dict.fromkeys(P.DIAG_LEVELS, 0), none=n))
        self.assertTrue(P.valid_diag(d))
        rc, out, raw = self.run_report(self.with_diag(d, d))
        self.assertLess(len(out), len(raw) + 2 * P.DIAG_CAP + 16384)

    def test_14_sanitizer_failure_no_emitted_hash(self):
        real = P.emitted_record
        P.emitted_record = lambda raw, rec: (_ for _ in ()).throw(ValueError("x")); self.addCleanup(setattr, P, "emitted_record", real)
        rc, out, raw = self.run_report(self.rec())
        self.assertNotIn("R31-EMITTED-RECORD-SHA256", out); self.assertIn("R31-RECORD-SHA256 %s" % hashlib.sha256(raw.encode()).hexdigest(), out)
        self.assertIn("R31 UNVERIFIED record withheld (sanitizer error)", out); self.assertEqual(rc, 2)

    def test_15_unparseable_has_no_record_hash_lines(self):
        rc, out = self.run_outer(b"nothing here\n")
        self.assertNotIn("R31-RECORD-SHA256", out); self.assertNotIn("R31-EMITTED-RECORD-SHA256", out); self.assertEqual(rc, 2)

    def test_16_print_arguments_are_safe(self):
        import ast, inspect, textwrap
        forbidden = {"rec", "raw", "d", "detail", "out", "entries", "c", "e2", "pd"}
        for fn in (P.report, P.outer):
            tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
            parse_line = min((n.lineno for n in ast.walk(tree) if isinstance(n, ast.Assign)
                              and "parse_record" in ast.unparse(n.value)), default=0)
            for node in ast.walk(tree):
                if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "print":
                    hashed = {id(n) for a in node.args for h in ast.walk(a) if isinstance(h, ast.Call)
                              and ast.unparse(h.func) == "hashlib.sha256" for n in ast.walk(h)}
                    names = {n.id for a in node.args for n in ast.walk(a) if isinstance(n, ast.Name) and id(n) not in hashed}
                    self.assertEqual(names & forbidden, set(), (fn.__name__, ast.unparse(node)))
                    safe = {id(n) for a in node.args for h in ast.walk(a) if isinstance(h, ast.Call)
                            and getattr(h.func, "id", None) in ("_safe_id", "parse_reason") for n in ast.walk(h)}
                    for a in node.args:
                        for n in ast.walk(a):
                            if id(n) in safe: continue
                            if isinstance(n, ast.Name) and n.id == "why" and fn is P.outer and node.lineno > parse_line:
                                self.fail("outer prints `why` directly: %s" % ast.unparse(node))
                            if isinstance(n, ast.Name) and n.id == "cid":
                                self.fail("check id printed without _safe_id: %s" % ast.unparse(node))
            if fn is P.outer: self.assertIn("parse_reason(why)", inspect.getsource(fn))

    def test_17_sanitizer_failure_status_unavailable_fail_precedence_teardown(self):
        real = P._scrub; P._scrub = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")); self.addCleanup(setattr, P, "_scrub", real)
        marker = []
        def td(ns): marker.append(ns); return 0
        r = self.with_diag(_diag_ok(), _diag_ok())
        rc, out, _ = self.run_report(r, teardown=td)
        self.assertIn("R31 DIAG NOT VERIFIED before (unavailable)", out); self.assertIn("R31 DIAG NOT VERIFIED after (unavailable)", out)
        self.assertNotIn("R31 DIAG OK", out); self.assertEqual(rc, 2); self.assertEqual(len(marker), 1)
        r2 = self.with_diag(_diag_ok(), _diag_ok()); r2["check_lo_only"]["results"][0][1] = "FAIL"; marker.clear()
        rc2, out2, _ = self.run_report(r2, teardown=td)
        self.assertEqual(rc2, 1); self.assertNotIn("R31 DIAG OK", out2); self.assertEqual(len(marker), 1)

    def test_18_nested_pid_ns_and_display_canaries(self):
        for ns in ({"diag": SECRETS[0]}, {"a": {"b": {"diag": SECRETS[1]}}}, [{"diag": SECRETS[2]}]):
            r = self.rec(); r["pid_ns"] = ns
            rc, out, _ = self.run_report(r, teardown=lambda n: None)
            for s in SECRETS[:3]: self.assertNotIn(s, out)
            line = [l for l in out.splitlines() if " outer: probe PID namespace " in l][0]
            self.assertIn("unexpected_location", line); self.assertIn("R31 UNVERIFIED outer", line)
            self.assertTrue(all(re.match(r"^R31 DIAG (OK|INCOMPLETE|NOT VERIFIED) (before|after)( \([a-z_,]+\))?$", l)
                                for l in out.splitlines() if l.startswith("R31 DIAG ")))


class D06A_TA6_Cleanup(_FakeBrowser, unittest.TestCase):
    """T-A6: evidence-stage and stderr-setup failures never skip cleanup, never become cleanup errors."""
    OK = "sys.stdout.write(HTML); sys.stdout.flush()\n"

    def check_ok(self, r):
        self.assertEqual(r["cleanup_errors"], []); self.assertTrue(r["profile_removed"]); self.assertEqual(r["survivors"], 0)
        self.assertTrue(P.timing_ok(r["cleanup_seconds"], P.CLEANUP_BUDGET)); self.assertTrue(P.browser_pass(r, True))

    def patch(self, obj, name, fn):
        real = getattr(obj, name); setattr(obj, name, fn); self.addCleanup(setattr, obj, name, real)

    def test_01_stderr_finalize_failure(self):
        self.patch(P.StderrEvidence, "finalize", lambda self, why: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertTrue(P.valid_diag(r["diag"])); self.assertIn("stopped", r["diag"]["stderr"]["incomplete"])

    def test_02_stderr_pipe_close_failure(self):
        import io
        real = subprocess.Popen
        class Pop(real):
            def __init__(s, *a, **k):
                super().__init__(*a, **k)
                if s.stderr is not None:
                    orig = s.stderr
                    class W(io.RawIOBase):
                        def fileno(self): return orig.fileno()
                        def close(self):
                            if not orig.closed: orig.close(); raise OSError(errno.EIO, "injected close")
                    s.stderr = W()
        class Sub:
            Popen = Pop; PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
            run = staticmethod(subprocess.run)
        self.patch(P, "subprocess", Sub)
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertIn("stopped", r["diag"]["stderr"]["incomplete"])

    def test_03_diag_build_failure(self):
        self.patch(P, "_build_diag", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r); self.assertEqual(r["diag"], P.withheld_diag("malformed"))

    def test_04_signal_record_failure_is_explicit(self):
        self.patch(P, "_sig_note", lambda *a: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r)
        g = r["diag"]["sig"]; self.assertFalse(g["recorded"]); self.assertEqual(g["term"], {"attempted_s": None, "errno": None})

    def test_05_stderr_setup_failures_contained(self):
        import io, selectors as S
        real = subprocess.Popen
        def make_sub(mode):
            class Pop(real):
                def __init__(s, *a, **k):
                    super().__init__(*a, **k)
                    if mode in ("fileno", "set_blocking") and s.stderr is not None:
                        orig = s.stderr
                        class W(io.RawIOBase):
                            def fileno(self):
                                if mode == "fileno": raise OSError(errno.EBADF, "injected fileno")
                                return -1 if mode == "set_blocking" else orig.fileno()
                            def close(self): orig.close()
                        s.stderr = W(); s._orig = orig
            class Sub:
                Popen = Pop; PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
                run = staticmethod(subprocess.run)
            return Sub
        for mode in ("fileno", "set_blocking", "register", "constructor"):     # Rev3.2 modes (Rev3.3 modes below)
            with self.subTest(mode=mode):
                saved = (P.subprocess, P.selectors, P.StderrEvidence)
                calls = {"reg": 0, "unreg": 0}
                try:
                    P.subprocess = make_sub(mode)
                    if mode == "register":
                        class Sel(S.DefaultSelector):
                            def register(s, fo, ev, data=None):
                                calls["reg"] += 1
                                if calls["reg"] == 2: raise ValueError("injected stderr register")
                                return super().register(fo, ev, data)
                        class Shim:
                            DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
                        P.selectors = Shim
                    if mode == "constructor":
                        class Sel(S.DefaultSelector):
                            def unregister(s, fo):
                                calls["unreg"] += 1; return super().unregister(fo)
                        class Shim:
                            DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
                        P.selectors = Shim
                        class Bad(saved[2]):
                            def __init__(self, *a, **k): raise RuntimeError("injected constructor")
                        P.StderrEvidence = Bad
                    r = self.run_fake(self.OK)
                finally: P.subprocess, P.selectors, P.StderrEvidence = saved
                self.check_ok(r); self.assertEqual((r["outcome"], r["value"]), ("parsed", True))
                d = r["diag"]; self.assertTrue(P.valid_diag(d), d)
                self.assertEqual((d["stderr"]["incomplete"], d["stderr"]["bytes"]), (["unread", "setup"], 0))
                if mode == "constructor": self.assertEqual(calls["unreg"], 1)        # partial registration undone
        self.rev33_setup_modes(real)
        class BadOut(real):
            def __init__(s, *a, **k):
                super().__init__(*a, **k); orig = s.stdout
                class W(io.RawIOBase):
                    def fileno(self): raise OSError(errno.EBADF, "injected stdout fileno")
                    def close(self): orig.close()
                s.stdout = W()
        class SubOut:
            Popen = BadOut; PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
            run = staticmethod(subprocess.run)
        self.patch(P, "subprocess", SubOut)
        with self.assertRaises(OSError): self.run_fake(self.OK)           # stdout setup failures still propagate

    def rev33_setup_modes(self, real):
        """Rev3.3 P2: partial stderr registration on the SAME selector. Predeclared per mode: the core result stays
        parsed/True (the fixture keeps stdout readable), stdout is never unregistered, stderr is closed exactly once and
        only in the original cleanup (after the selector and stdout), every cleanup stage runs, and the evidence is the
        exact fallback below."""
        import io, selectors as S
        WANT = {"register_after_store": ["unread", "setup"], "get_map_fails": ["stopped", "unread", "setup"],
                "unregister_fails": ["stopped", "unread", "setup"], "stderr_close_fails": ["stopped", "unread", "setup"]}
        for mode, want in WANT.items():
            with self.subTest(mode=mode):
                ev, calls = [], {"reg": [], "unreg": []}
                class Pop(real):
                    def __init__(s, *a, **k):
                        super().__init__(*a, **k); oe, oo = s.stderr, s.stdout
                        class EW(io.RawIOBase):
                            def fileno(self): return oe.fileno()
                            def close(self):
                                if self.closed: return
                                ev.append("err_close"); oe.close(); io.RawIOBase.close(self)
                                if mode == "stderr_close_fails": raise OSError(errno.EIO, "injected stderr close")
                        class OW(io.RawIOBase):
                            def fileno(self): return oo.fileno()
                            def read(self, *x): return oo.read(*x)
                            def close(self):
                                if self.closed: return
                                ev.append("out_close"); oo.close(); io.RawIOBase.close(self)
                        s.stderr = EW(); s.stdout = OW(); s._keep = (oe, oo)
                class Sub:
                    Popen = Pop; PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
                    run = staticmethod(subprocess.run)
                class Sel(S.DefaultSelector):
                    def register(s, fo, evm, data=None):
                        calls["reg"].append(fo); k = super().register(fo, evm, data)
                        if len(calls["reg"]) == 2 and mode != "stderr_close_fails": raise ValueError("injected after store")
                        return k
                    def unregister(s, fo):
                        calls["unreg"].append(fo)
                        if mode == "unregister_fails": raise KeyError("injected unregister")
                        return super().unregister(fo)
                    def get_map(s):
                        if mode == "get_map_fails": raise RuntimeError("injected get_map")
                        return super().get_map()
                    def close(s): ev.append("sel_close"); return super().close()
                class Shim:
                    DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
                saved = (P.subprocess, P.selectors, P.StderrEvidence)
                try:
                    P.subprocess = Sub; P.selectors = Shim
                    if mode == "stderr_close_fails":
                        class Bad(saved[2]):
                            def __init__(self, *a, **k): raise RuntimeError("injected constructor")
                        P.StderrEvidence = Bad
                    r = self.run_fake(self.OK)
                finally: P.subprocess, P.selectors, P.StderrEvidence = saved
                self.check_ok(r); self.assertEqual((r["outcome"], r["value"], r["exit"]), ("parsed", True, 0))
                d = r["diag"]; self.assertTrue(P.valid_diag(d), d)
                self.assertEqual((d["stderr"]["incomplete"], d["stderr"]["bytes"]), (want, 0))
                out_fd, err_fd = calls["reg"][0], calls["reg"][1]
                self.assertNotIn(out_fd, calls["unreg"])                        # stdout never unregistered
                if mode in ("register_after_store", "unregister_fails"): self.assertEqual(calls["unreg"], [err_fd])
                if mode == "get_map_fails": self.assertEqual(calls["unreg"], [])
                self.assertEqual(ev, ["sel_close", "out_close", "err_close"])  # no premature close; original cleanup order

    def test_06_diag_build_inside_cleanup_measurement(self):
        r, _, _ = _simulate(P, 0.5, "ok", "exit", "silent", build_cost=1.0, want="full")
        self.assertGreaterEqual(r["cleanup_seconds"], 1.0); self.assertEqual(r["cleanup_errors"], [])
        self.assertTrue(P.timing_ok(r["cleanup_seconds"], P.CLEANUP_BUDGET))
        r2, _, _ = _simulate(P, 0.5, "ok", "exit", "silent", build_cost=P.CLEANUP_BUDGET + 1.0, want="full")
        self.assertTrue(any(e.startswith("cleanup over budget") for e in r2["cleanup_errors"]))
        self.assertFalse(P.browser_pass(r2, True))                       # an actual overrun still fails closed



# ======================================================================================================================
# R31-D06-C Stage C-1 (record-only controls B0/P). 27 definitions, 314 named fixture rows, fakes/injection only: no real
# browser, process, netlink or network. Every definition except test_c1_17 first asserts the C-1 interface explicitly,
# so against an older probe it FAILS (never ERRORs).
# ======================================================================================================================
import contextlib as _cl, io as _io, json as _J, threading as _th, time, selectors, signal


def _c1_ids(phase):
    return [i for i in P.ids_for(phase) if i != P.id_browser(phase)]


def _c1_detail(outcome="timeout", **kw):
    d = {"outcome": outcome, "value": None, "exit": 0, "main_exited": False, "eof": False, "survivors": 0, "escaped": 0,
         "zombies": 11, "profile_removed": True, "cleanup_errors": [], "cleanup_seconds": 0.13}
    d.update(kw); return d


def _c1_check(phase, browser_verdict="FAIL", detail=None):
    return {"phase": phase, "results": [[i, "PASS", {}] for i in _c1_ids(phase)]
            + [[P.id_browser(phase), browser_verdict, _c1_detail() if detail is None else detail]]}


_C1_SNAP = {"links": [{"index": 1}], "addrs4": [], "addrs6": [], "routes4": [{"type": 2}], "routes6": [], "rules4": [],
            "rules6": "unsupported", "nexthops": []}


def _c1_rec(**kw):
    r = {"kernel": "k", "trusted_userns": "4:1", "pid_ns": "pid:[4026532000]", "snapshot_lo_only": dict(_C1_SNAP),
         "snapshot_qa0": dict(_C1_SNAP), "initial": [[i, "PASS", {}] for i in P.INIT_IDS],
         "dummy": {"created": True, "ipv6_disabled": True}, "provisional": [[i, "PASS", {}] for i in P.PROV_IDS],
         "check_lo_only": _c1_check("before"), "check_qa0": _c1_check("after")}
    r.update(kw); return r


def _c1_core(**kw):
    c = {"outcome": "timeout", "value": None, "exit": 0, "main_exited": False, "eof": False, "survivors": 0, "escaped": 0,
         "zombies": 11, "profile_removed": True, "cleanup_errors_n": 0, "teardown_s": None, "cleanup_s": 0.13, "pass": False}
    c.update(kw); c["pass"] = P.core_pass(c); return c


_C1_PASSCORE = dict(outcome="parsed", value=True, exit=0, main_exited=True, eof=True, teardown_s=0.5, cleanup_s=0.2)
_C1_ISO = None


def _c1_iso(**over):
    d = {k: "PASS" for k, _ in P.CTL_ISO}; d.update(over); return d


def _c1_ran(ctl, prov="ok", diag=None, **core):
    return P._item(ctl, "ran", None, isolation=_c1_iso(), provenance=prov, core=_c1_core(**core), diag=diag, ts=1.0, te=2.0)


def _c1_env(b0, p, admission=None):
    env, S = P._envelope("run", None, [b0, p], admission if admission is not None else {"elapsed_s": 70.0, "limit_s": P.ADMISSION_LIMIT})
    return env


class _C1Clock:
    def __init__(self, seq): self.seq = list(seq); self.n = 0
    last = None
    def __call__(self):
        v = self.seq[min(self.n, len(self.seq) - 1)]; self.n += 1; self.last = v; return v


class _C1FakeProc:
    """Real pipes (no process): writer threads feed stdout/stderr; wait() is scripted."""
    def __init__(self, out=b"", err=b"", close_out=True, close_err=True, waits=("ok",), rc=0, bad_close=False):
        ro, self._wo = os.pipe(); re_, self._we = os.pipe()
        self.stdout = _C1Wrap(ro, bad_close); self.stderr = _C1Wrap(re_, False)
        self.pid = 2 ** 22 + 7; self.waits = list(waits); self.rc = rc; self.threads = []
        for fd, data, close in ((self._wo, out, close_out), (self._we, err, close_err)):
            t = _th.Thread(target=self._feed, args=(fd, data, close), daemon=True); t.start(); self.threads.append(t)
    def _feed(self, fd, data, close):
        try:
            while data:
                n = os.write(fd, data[:65536]); data = data[n:]
        except OSError: pass
        if close:
            try: os.close(fd)
            except OSError: pass
    def finish(self):
        for fd in (self._wo, self._we):
            try: os.close(fd)
            except OSError: pass
        for t in self.threads: t.join(5)
    def wait(self, timeout=None):
        w = self.waits.pop(0) if self.waits else "ok"
        if w == "ok": return self.rc
        if w == "hang": raise subprocess.TimeoutExpired("fake", timeout)
        raise OSError(errno.EIO, "injected wait")


class _C1Wrap:
    def __init__(self, fd, bad_close): self.fd = fd; self.bad = bad_close; self.closed = False
    def fileno(self): return self.fd
    def close(self):
        if self.closed: return
        self.closed = True; os.close(self.fd)
        if self.bad: raise OSError(errno.EIO, "injected close")


def _c1_child_out(ctl="B0", entry_over=None, browser=None, fds=None, launched=True):
    fds = fds if fds is not None else {"0": ["chr", "/dev/null rdev=1:3"], "1": ["fifo", "pipe:[11]"], "2": ["fifo", "pipe:[12]"]}
    entry = []
    for k, cid in P.CTL_ISO:
        v = (entry_over or {}).get(k, "PASS"); entry.append([cid, v, fds if k == "fds" else {}])
    b = (browser if browser is not None else _c1_detail(teardown_seconds=None)) if launched else None
    return (_J.dumps({"ctl": ctl, "entry": entry, "browser": b}, sort_keys=True) + "\n").encode()


def _c1_runner(out=None, state="ok", rc=0, pipes=("pipe:[11]", "pipe:[12]"), popen=True):
    def run(argv, attempt=None, **kw):
        if not popen: raise P.ControlPrelaunch()
        if attempt is not None: attempt["popen"] = True
        return {"state": state, "rc": rc, "out": out if out is not None else _c1_child_out(), "err_n": 0, "pipes": pipes, "faults": []}
    return run


def _c1_ctl_run(items, calls=None, raise_after=None, raise_before=None):
    """Fake ctl_run for run_controls: returns a prepared item per id, or raises before/after a launch attempt."""
    def run(chrome, ctl, userns, clock, t0, attempt):
        if calls is not None: calls.append(ctl)
        if raise_before == ctl: raise RuntimeError("injected prelaunch")
        attempt["popen"] = True
        if raise_after == ctl: raise RuntimeError("injected postlaunch")
        return items[ctl]
    return run


def _c1_report(rec, inner_rc=0, teardown=lambda ns: 0, raw=None):
    buf = _io.StringIO(); raw = raw if raw is not None else _J.dumps(rec, sort_keys=True, separators=(",", ":"))
    with _cl.redirect_stdout(buf): rc = P.report(raw, rec, inner_rc, teardown)
    return rc, buf.getvalue()


class _C1Patch:
    """Temporarily replace module attributes of P (restored even on failure)."""
    def __init__(self, **kw): self.kw = kw; self.old = {}
    def __enter__(self):
        for k, v in self.kw.items(): self.old[k] = getattr(P, k); setattr(P, k, v)
        return self
    def __exit__(self, *a):
        for k, v in self.old.items(): setattr(P, k, v)


class _C1RaiseClock:
    """Like _C1Clock; an exception instance in the sequence is raised instead of returned (Rev2 admission rows)."""
    def __init__(self, seq): self.seq = list(seq); self.n = 0; self.last = None
    def __call__(self):
        v = self.seq[min(self.n, len(self.seq) - 1)]; self.n += 1
        if isinstance(v, BaseException): raise v
        self.last = v; return v


def _c1_raw(obj): return (_J.dumps(obj, sort_keys=True) + "\n").encode()


def _c1_out_obj(ctl="B0", entry_over=None, browser=None, extra=None):
    o = _J.loads(_c1_child_out(ctl, entry_over, browser)); o.update(extra or {}); return o


def _c1_real_run(outs, pipes=("pipe:[11]", "pipe:[12]")):
    """ctl_run for run_controls that goes through the REAL parent run_control (trusted report path) with a fake runner."""
    def run(chrome, ctl, userns, clock, t0, attempt):
        out = outs.get(ctl) if ctl in outs else _c1_child_out(ctl)
        return P.run_control(chrome, ctl, userns, clock=clock, t0=t0, attempt=attempt, runner=_c1_runner(out, pipes=pipes))
    return run


class TestD06CControls(unittest.TestCase):
    NEED = ("CONTROLS", "control", "control_argv", "run_capped", "run_control", "run_controls", "control_preconditions",
            "valid_controls", "revalidated_controls", "interpret", "s17_observed", "control_lines", "ADMISSION_LIMIT",
            "FACT_KEYS", "extract_facts", "facts_safety")

    def need(self):
        for n in self.NEED: self.assertTrue(hasattr(P, n), "C-1 interface absent: %s" % n)

    def table(self, rows, n):
        self.assertEqual(len(rows), n, "exact fixture row count")
        self.assertEqual(len({r for r, _ in rows}), n, "unique row ids")
        for rid, fn in rows:
            with self.subTest(row=rid): fn()

    # ------------------------------------------------------------------ C1 admission/transport (47 rows)
    def test_c1_01_admission_constants(self):
        self.need()
        def r():
            self.assertEqual((P.OUTER_TIMEOUT, P.CHECK_TIMEOUT, P.RUN_GRACE, P.FINAL_RESERVE), (900, 180, 10, 60.0))
            self.assertEqual(P.ADMISSION_LIMIT, 650.0); self.assertEqual(P.BROWSER_DEADLINE, 30)
            import inspect; self.assertIn("timeout=900", inspect.getsource(P.outer))
        self.table([("constants", r)], 1)

    def test_c1_02_admission_each_boundary(self):
        self.need()
        safe = {"B0": _c1_ran("B0"), "P": _c1_ran("P")}
        def row(target, e):
            def f():
                calls = []
                seq = [e, e] if target == "B0" else [0.0, e]
                env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run(safe, calls), _C1Clock(seq), 0.0)
                admitted = e <= 650.0
                if target == "B0":
                    self.assertEqual(calls, ["B0", "P"] if admitted else [])
                    if not admitted:
                        self.assertEqual((env["items"][0]["state"], env["items"][0]["reason"]), ("not_run", "admission"))
                else:
                    self.assertEqual(calls, ["B0", "P"] if admitted else ["B0"])
                    if not admitted: self.assertEqual((env["items"][1]["state"], env["items"][1]["reason"]), ("not_run", "admission"))
                self.assertEqual(env["admission"], {"elapsed_s": e, "limit_s": 650.0})
                self.assertEqual(P.CHECK_TIMEOUT, 180)
                self.assertIs(env["stop"], not admitted); self.assertTrue(P.valid_controls(env), env)
            return f
        rows = [("%s_%s" % (t, e), row(t, e)) for t in ("B0", "P") for e in (649.999, 650.0, 650.000001)]
        def late():
            calls = []
            env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run(safe, calls), _C1Clock([649.0, 654.0]), 0.0)
            self.assertEqual(calls, ["B0"]); self.assertEqual(env["items"][1]["reason"], "admission")
            self.assertEqual(env["admission"]["elapsed_s"], 654.0)
            self.assertIs(env["stop"], True); self.assertTrue(P.valid_controls(env), env)
        rows.append(("late_after_initial", late))
        def bad(target, v):
            def f():
                calls = []
                seq = [v, v] if target == "B0" else [0.0, v]
                env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run(safe, calls), _C1RaiseClock(seq), 0.0)
                i = 0 if target == "B0" else 1
                self.assertEqual((env["items"][i]["state"], env["items"][i]["reason"]), ("not_run", "admission_clock"))
                self.assertEqual(calls, [] if target == "B0" else ["B0"])
                self.assertIsNone(env["admission"]); self.assertIs(env["stop"], True); self.assertEqual(S, 0)
                if target == "B0":
                    self.assertEqual(env["items"][1]["reason"], "k1_not_comparable"); self.assertEqual(env["safety"], "none")
                else:
                    self.assertEqual(env["items"][0]["safety"], "safe"); self.assertEqual(env["safety"], "safe")
                self.assertTrue(P.valid_controls(env), env); self.assertEqual(P.revalidated_controls(env), env)
            return f
        inv = [("negative_elapsed", -1.0), ("nan_elapsed", float("nan")), ("negative_inf_elapsed", float("-inf")),
               ("positive_inf_elapsed", float("inf")), ("elapsed_over_900", 900.5)]
        rows += [("%s_%s" % (t, n), bad(t, v)) for t in ("B0", "P") for n, v in inv]
        rows += [("P_invalid_clock_after_safe_B0", bad("P", RuntimeError("injected clock"))),
                 ("B0_wrong_type_clock", bad("B0", 5)), ("P_wrong_type_clock", bad("P", 5)),
                 ("B0_clock_exception", bad("B0", RuntimeError("injected clock")))]
        self.table(rows, 21)

    def test_c1_03_k2_suppressed_unsafe_k1(self):
        self.need()
        cases = [
            ("safe_timeout", _c1_ran("B0"), True, None, 0),
            ("safe_nonreproduction", _c1_ran("B0", outcome="parsed", value=True), True, None, 0),
            ("isolation_fail", P._item("B0", "not_launched", "isolation", isolation=_c1_iso(ns="FAIL"), provenance="ok", ts=1.0, te=2.0), False, "k1_unsafe", 1),
            ("pipe_mismatch", _c1_ran("B0", prov="mismatch"), False, "k1_unsafe", 1),
            ("unsafe_cleanup", _c1_ran("B0", survivors=1), False, "k1_unsafe", 1),
            ("unavailable_provenance", _c1_ran("B0", prov="unavailable"), False, "k1_unverified", 2),
            ("entry_unverified", P._item("B0", "not_launched", "isolation", isolation=_c1_iso(raw="UNVERIFIED"), provenance="ok", ts=1.0, te=2.0), False, "k1_unverified", 2),
            ("child_timeout", P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0), False, "k1_unverified", 2),
            ("transport_error", P._item("B0", "transport_error", "transport_exception", ts=1.0, te=2.0), False, "k1_unverified", 2),
            ("invalid_schema", P._item("B0", "invalid", "schema", provenance="unavailable", ts=1.0, te=2.0), False, "k1_unverified", 2),
            ("post_attempt_exception", "post", False, "k1_unverified", 2),
            ("prelaunch_exception", "pre", False, "k1_not_comparable", 0)]
        def row(k1, eligible, reason, S_want):
            def f():
                calls = []
                items = {"B0": k1 if isinstance(k1, dict) else None, "P": _c1_ran("P")}
                run = _c1_ctl_run(items, calls, raise_after="B0" if k1 == "post" else None, raise_before="B0" if k1 == "pre" else None)
                env, S = P.run_controls(_c1_rec(), "/c", run, _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual(calls, ["B0", "P"] if eligible else ["B0"])
                self.assertEqual(S, S_want); self.assertEqual(env["items"][0]["id"], "B0")
                if not eligible:
                    self.assertEqual((env["items"][1]["state"], env["items"][1]["reason"]), ("not_run", reason))
                    self.assertTrue(env["stop"])
                    self.assertEqual(env["safety"], {0: "none", 1: "fail", 2: "unverified"}[S_want])
                else:
                    self.assertEqual(env["items"][1]["state"], "ran")
                if k1 is cases[1][1]: self.assertTrue(env["stop"])          # nonreproduction: stop before C-2
                self.assertTrue(P.valid_controls(env), env)
            return f
        def real(out, want_state, want_reason, p_reason, patch=None):
            def f():
                calls = []; run = _c1_real_run({"B0": out})
                def counted(c, ctl, *a): calls.append(ctl); return run(c, ctl, *a)
                with (patch() if patch else _C1Patch()):
                    env, S = P.run_controls(_c1_rec(), "/c", counted, _C1Clock([0.0, 1.0, 2.0]), 0.0)
                self.assertEqual((calls, S), (["B0"], 1))
                self.assertEqual((env["items"][0]["state"], env["items"][0]["reason"]), (want_state, want_reason))
                self.assertEqual((env["items"][1]["state"], env["items"][1]["reason"]), ("not_run", p_reason))
                self.assertIs(env["stop"], True); self.assertTrue(P.valid_controls(env), env)
            return f
        orig_item = P._item if hasattr(P, "_item") else None
        def ran_boom():
            def w(ctl, state, *a, **k):
                if state == "ran": raise RuntimeError("injected item construction")
                return orig_item(ctl, state, *a, **k)
            return _C1Patch(_item=w)
        extra = [("invalid_K1_validated_isolation_fail", real(_c1_child_out(entry_over={"caps": "FAIL"}), "invalid", "schema", "k1_unsafe")),
                 ("invalid_K1_confirmed_browser_fact", real(_c1_raw(_c1_out_obj(browser=_c1_detail(survivors=2), extra={"x": 1})), "invalid", "schema", "k1_unsafe")),
                 ("K1_confirmed_fail_item_construction_exception", real(_c1_child_out(browser=_c1_detail(survivors=1)), "error",
                                                                         "exception_postlaunch", "k1_unverified", ran_boom))]
        self.table([(n, row(k, e, r, s)) for n, k, e, r, s in cases] + extra, 15)

    def test_c1_04_exception_core_preserved(self):
        self.need()
        def ops_for(core, raise_before=None, raise_after=None, items=None):
            bv = {0: "PASS", 1: "FAIL", 2: "UNVERIFIED"}[core]
            det = _c1_detail("parsed", value=True, exit=0, main_exited=True, eof=True, teardown_seconds=0.5, cleanup_seconds=0.2) if core == 0 else _c1_detail()
            class Ops:
                calls = []
                netlink = staticmethod(lambda: type("NL", (), {"close": lambda self: None})())
                userns = staticmethod(lambda: "4:1"); pidns = staticmethod(lambda: "pid:[1]")
                set_up = staticmethod(lambda nl, i: None); link_index = staticmethod(lambda nl, n: {"lo": 1, "qa0": 2}[n])
                create_dummy = staticmethod(lambda nl, n: Ops.calls.append("dummy")); add_addr4 = staticmethod(lambda *a: None)
                disable_ipv6 = staticmethod(lambda n: True); clock = staticmethod(_C1Clock([0.0, 1.0, 2.0, 3.0]))
                run_check = staticmethod(lambda c, ph, u: _c1_check(ph, bv, det))
                run_control = staticmethod(_c1_ctl_run(items or {"B0": _c1_ran("B0"), "P": _c1_ran("P")}, None, raise_after, raise_before))
            return Ops
        def run_inner(ops):
            with _C1Patch(initial_checks=lambda s: [[i, "PASS", {}] for i in P.INIT_IDS],
                          valid_snapshot=lambda s: True, links_summary=lambda s: {"lo": {"index": 1, "up": True, "kind": None}, "qa0": {"index": 2, "up": True, "kind": "dummy"}},
                          addr_summary=lambda s, k, f: sorted({(1, "127.0.0.1", 8), (2, "192.0.2.1", 32)}) if k == "addrs4" else [],
                          route_findings=lambda s, q: ([], [], True)):
                ops.snapshot = staticmethod(lambda nl: {"links": [0, 0], "nexthops": []})
                return P.inner("/c", ops)
        rows = []
        for ctl in ("B0", "P"):
            for when in ("before", "after"):
                for core in (0, 1, 2):
                    def f(ctl=ctl, when=when, core=core):
                        kw = {"raise_before": ctl} if when == "before" else {"raise_after": ctl}
                        rec, rc = run_inner(ops_for(core, **kw))
                        c = rec["controls"]; self.assertTrue(P.valid_controls(c), c)
                        it = c["items"][0 if ctl == "B0" else 1]
                        self.assertEqual((it["state"], it["reason"]), ("error", "exception_%s" % ("prelaunch" if when == "before" else "postlaunch")))
                        S = 0 if when == "before" else 2
                        self.assertEqual(rc, P.combine(core, S))
                        self.assertEqual(P.verdict_of({k: v for k, v in rec.items() if k != "controls"}), P.verdict_of(rec))
                        self.assertEqual([r[1] for r in rec["check_qa0"]["results"]][-1], {0: "PASS", 1: "FAIL", 2: "UNVERIFIED"}[core])
                    rows.append(("%s_%s_core%d" % (ctl, when, core), f))
        def established(first, later):
            def f():
                b0 = _c1_ran("B0", survivors=1) if first == "fail" else _c1_ran("B0", prov="unavailable")
                ops = ops_for(0, items={"B0": b0, "P": _c1_ran("P")})
                if later == "envelope":
                    def boom(items): raise RuntimeError("injected later")
                    with _C1Patch(_stop=boom): rec, rc = run_inner(ops)
                    self.assertEqual(rec["controls"], P.CTL_WITHHELD)
                    self.assertEqual(rc, 1 if first == "fail" else 2)
                else:
                    rec, rc = run_inner(ops); raw = _J.dumps(rec, sort_keys=True, separators=(",", ":"))
                    def boom(d): raise RuntimeError("injected projection")
                    with _C1Patch(control_lines=boom):
                        frc, out = _c1_report(rec, rc, raw=raw)
                    self.assertEqual(frc, 1 if first == "fail" else 2); self.assertIn("R31 CONTROL WITHHELD (malformed)", out)
                    self.assertNotIn("PROBE OK", out)
            return f
        rows += [("established_fail_later_exception", established("fail", "envelope")),
                 ("established_nv_later_exception", established("nv", "envelope")),
                 ("confirmed_fail_later_projection_exception", established("fail", "projection")),
                 ("established_nv_later_projection_exception", established("nv", "projection"))]
        bad_fds = {"0": ["chr", "/dev/null rdev=1:3"], "1": "garbage", "2": ["fifo", "pipe:[12]"]}
        def real(kind):
            def f():
                ops = ops_for(0)
                if kind == "fail":
                    outs = {"B0": _c1_child_out(browser=_c1_detail(survivors=1))}
                    def boom(b): raise RuntimeError("injected normalize")
                    ctx = _C1Patch(normalize_core=boom)
                elif kind == "nv":
                    outs = {"B0": _c1_child_out(fds=bad_fds)}
                    def boom(c): raise RuntimeError("injected projection")
                    ctx = _C1Patch(revalidated_controls=boom)
                elif kind == "diag":
                    outs = {c: _c1_child_out(c, browser=_c1_detail(teardown_seconds=None, diag=_diag_ok())) for c in ("B0", "P")}
                    def boom(d): raise RuntimeError("injected diag rebuild")
                    ctx = _C1Patch(revalidated=boom)
                else:
                    outs = {c: _c1_child_out(c) for c in ("B0", "P")}; ctx = _C1Patch()
                ops.run_control = staticmethod(_c1_real_run(outs))
                with ctx: rec, rc = run_inner(ops)
                c = rec["controls"]
                if kind == "fail":
                    self.assertEqual(rc, 1); self.assertTrue(P.valid_controls(c), c)
                    self.assertEqual((c["items"][0]["state"], c["items"][0]["reason"]), ("error", "exception_postlaunch"))
                    self.assertEqual(c["items"][1]["reason"], "k1_unverified")
                elif kind == "nv":
                    self.assertEqual((rc, c), (2, P.CTL_WITHHELD))
                else:
                    self.assertEqual(rc, 0); self.assertTrue(P.valid_controls(c), c)
                    self.assertEqual([(i["state"], i["safety"]) for i in c["items"]], [("ran", "safe"), ("ran", "safe")])
                    want = P.withheld_diag("malformed") if kind == "diag" else None
                    self.assertEqual([i["diag"] for i in c["items"]], [want, want])
            return f
        rows += [("confirmed_fail_before_construction", real("fail")), ("known_nv_before_projection_exception", real("nv")),
                 ("verified_safe_diag_rebuild_fault", real("diag")), ("provisional_then_verified_safe", real("safe"))]
        self.table(rows, 20)

    def test_c1_05_capped_fair_transport(self):
        self.need()
        CAN = b"CANARY-STDERR-SECRET"
        def go(proc, timeout=5.0, grace=0.5, clock=None, killpg=None, wrap_read=None):
            kills = []
            def kp(pid, sig):
                kills.append(sig)
                if killpg: killpg()
            try:
                if wrap_read:
                    real = os.read; os.read = wrap_read(real)
                try:
                    r = P.run_capped(["fake"], timeout=timeout, grace=grace, clock=clock or time.monotonic,
                                     popen=lambda *a, **k: proc, killpg=kp, pipe_ids=lambda p: ("pipe:[11]", "pipe:[12]"))
                finally:
                    if wrap_read: os.read = real
            finally: proc.finish()
            self.assertNotIn(CAN, repr(r).encode()); self.assertEqual(set(r), {"state", "rc", "out", "err_n", "pipes", "faults"})
            return r, kills
        def r1():
            r, k = go(_C1FakeProc(out=b"x" * 65536)); self.assertEqual((r["state"], len(r["out"])), ("ok", 65536))
        def r2():
            r, k = go(_C1FakeProc(out=b"x" * 65537, close_out=False, waits=("hang", "ok")))
            self.assertEqual((r["state"], len(r["out"])), ("cap", 65536)); self.assertEqual(k, [signal.SIGKILL])
        def r3():
            r, k = go(_C1FakeProc(out=b"ok", err=CAN * 50000)); self.assertEqual((r["state"], r["err_n"]), ("ok", len(CAN) * 50000))
        def r4():                                                       # Rev2.1 (#42 7936220819, #27 7936360784): deterministic
            """Real run_capped; scripted readiness and finite scripted streams on dummy pipe fds (no threads, no wall
            time). Every assertion is made on the ACTUAL select/read trace that run_capped produced."""
            alloc, wraps, real, patched, kills = [], {}, os.read, False, []   # Rev2.2 A4: own each fd as allocated
            try:
                alloc.extend(os.pipe()); alloc.extend(os.pipe())
                ro, wo, re_, we = alloc
                wraps[ro] = _C1Wrap(ro, False); wraps[re_] = _C1Wrap(re_, False)
                OUT = [bytes([65 + k % 26]) * 2048 for k in range(48)]      # 16 x 2048 B per iteration: cap after 2 iterations
                ERR = [b"e" * 1000 for _ in range(100)]                     # abundant, finite, never EOF before the cap
                streams = {ro: list(OUT), re_: list(ERR)}
                trace = {"it": 0, "reads": [], "selects": 0}
                class ScriptSel:
                    def __init__(s): s.keys = {}
                    def register(s, fd, ev, data=None): s.keys[fd] = selectors.SelectorKey(fd, fd, ev, data)
                    def unregister(s, fd): s.keys.pop(fd)
                    def select(s, t=None):
                        trace["selects"] += 1; trace["it"] += 1
                        if trace["selects"] > 8: raise RuntimeError("r4 iteration bound")      # bounded: never loops forever
                        return [(s.keys[fd], selectors.EVENT_READ) for fd in (ro, re_) if fd in s.keys]
                    def close(s): pass
                def rd(fd, n):
                    if fd not in streams: return real(fd, n)
                    q = streams[fd]
                    if not q: b = b""
                    else:
                        b = q[0][:n]; rest = q[0][n:]
                        if rest: q[0] = rest
                        else: q.pop(0)
                    trace["reads"].append((trace["it"], fd, n, len(b))); return b
                class Proc:
                    stdout = wraps[ro]; stderr = wraps[re_]; pid = 2 ** 22 + 7
                    def wait(self, timeout=None): return 0
                os.read = rd; patched = True
                r = P.run_capped(["fake"], timeout=5.0, grace=0.5, clock=_C1Clock([0.0]), popen=lambda *a, **k: Proc(),
                                 killpg=lambda pid, sig: kills.append(sig), mksel=ScriptSel, pipe_ids=lambda p: ("a", "b"))
            finally:
                if patched: os.read = real
                for fd in alloc:                                        # each exactly once: wrappers are idempotent
                    if fd in wraps: wraps[fd].close()
                    else:
                        try: os.close(fd)
                        except OSError: pass
            R = trace["reads"]
            self.assertEqual(r["state"], "cap", "state: stdout over the cap must end as cap")
            self.assertEqual(r["out"], b"".join(OUT)[:65536], "retained stdout: exactly the first 65536 bytes read")
            self.assertEqual(kills, [signal.SIGKILL], "one SIGKILL after the cap")
            self.assertTrue(all(n <= 4096 for _, _, n, _ in R), "read size: every request <= 4096")
            self.assertTrue(all(got <= n for _, _, n, got in R), "fake never returns more than requested")
            per = {}
            for it, fd, n, got in R: per[(it, fd)] = per.get((it, fd), 0) + 1
            self.assertTrue(all(v <= 16 for v in per.values()), "reads per fd per iteration: <= 16")
            cap_it = max(it for it, fd, n, got in R if fd == ro)
            both = [it for it in range(1, cap_it) if any(i == it and f == ro and g > 0 for i, f, _, g in R)
                    and any(i == it and f == re_ and g > 0 for i, f, _, g in R)]
            self.assertTrue(both, "fairness: some pre-cap iteration served BOTH fds with nonempty data")
            self.assertGreater(sum(g for _, f, _, g in R if f == ro), 65536, "overflow: stdout beyond the cap was read")
            self.assertEqual(r["err_n"], sum(g for _, f, _, g in R if f == re_), "stderr counted exactly")
            self.assertNotIn(b"e" * 8, r["out"], "stderr never enters retained stdout")
            self.assertEqual(r["faults"], [], "no transport faults")
        class DetProc:                                                  # Rev2 (#42 7934857222 items 1-2): deterministic
            """No writer thread: stdout is written up front (<= one pipe buffer) and its writer is kept open or closed;
            stderr is EOF at once; wait() always reaps."""
            def __init__(self, out, close_out):
                ro, self.wo = os.pipe(); re_, we = os.pipe(); os.write(self.wo, out); os.close(we)
                if close_out: os.close(self.wo); self.wo = None
                self.stdout = _C1Wrap(ro, False); self.stderr = _C1Wrap(re_, False); self.pid = 2 ** 22 + 7
            def wait(self, timeout=None): return 0
            def finish(self):
                if self.wo is not None: os.close(self.wo); self.wo = None
                for f in (self.stdout, self.stderr): f.close()
        def phase_clock(pre, step, killed):
            """Scripted clock: the `pre` values (last one repeated) until the SIGKILL, then last + step per call."""
            st = {"n": 0, "k": 0, "last": None}
            def clk():
                if killed: st["k"] += 1; v = pre[-1] + step * st["k"]
                else: v = pre[min(st["n"], len(pre) - 1)]; st["n"] += 1
                st["last"] = v; return v
            clk.st = st; return clk
        def det(out, close_out, pre, step):
            killed, reads = [], []
            clk = phase_clock(pre, step, killed); proc = DetProc(out, close_out); so, se = proc.stdout.fileno(), proc.stderr.fileno()
            def wrap(real):
                def rd(fd, n):
                    b = real(fd, n); reads.append((fd, b, clk.st["last"], bool(killed))); return b
                return rd
            r, k = go(proc, timeout=1.0, grace=0.5, clock=clk, wrap_read=wrap, killpg=lambda: killed.append(1))
            return r, k, reads, so, se
        def r5():                                                       # Rev2 R03 (#27 7934246212 item 1, as ruled)
            r, k, reads, so, se = det(b"y" * 8192, False, [0.0, 0.0, 0.0, 0.0, 5.0], 0.2)
            pump = [x for x in reads if not x[3]]
            self.assertEqual((r["state"], k), ("transport", [signal.SIGKILL])); self.assertIn("open_writer", r["faults"])
            self.assertTrue(all(t < 1.0 for _, _, t, _ in pump))        # no pump read at/after the deadline, none in the gap before the kill
            self.assertEqual(r["out"], b"".join(b for fd, b, _, _ in pump if fd == so))   # retained = observed pump stdout only
            self.assertEqual(r["err_n"], 0)
        def r6():                                                       # Rev2 R03 (#27 7934246212 item 2, as ruled)
            r, k, reads, so, se = det(b"z" * 10, True, [0.0, 5.0], 0.01)
            self.assertEqual(([x for x in reads if not x[3]], r["out"], r["faults"], k), ([], b"", [], [signal.SIGKILL]))
            eof = {fd for fd, b, _, after in reads if after and b == b""}
            self.assertEqual(eof, {so, se}); self.assertEqual(r["state"], "timeout")     # timeout only with both EOF + reap
        def r7():
            with _C1Patch(CTL_COUNT_MAX=100):
                r, k = go(_C1FakeProc(out=b"ok", err=CAN * 100))
            self.assertEqual(r["err_n"], 100)
        def r8():
            def bad(): raise PermissionError(errno.EPERM, "injected kill")
            r, k = go(_C1FakeProc(out=b"", close_out=False, waits=("hang", "ok")), timeout=0.3, killpg=bad)
            self.assertEqual(r["state"], "transport"); self.assertIn("kill", r["faults"])
        def r9():
            r, k = go(_C1FakeProc(out=b"ok", bad_close=True)); self.assertEqual(r["state"], "transport"); self.assertIn("close", r["faults"])
        def r10():
            r, k = go(_C1FakeProc(out=b"", close_out=False, waits=("hang", "error")), timeout=0.3)
            self.assertEqual(r["state"], "transport"); self.assertIn("reap", r["faults"])
        def r11():                                                      # Rev2 R03: open writer is not a plain timeout
            t = time.monotonic()
            r, k = go(_C1FakeProc(out=b"partial", close_out=False, waits=("ok", "ok")), timeout=0.4, grace=0.2)
            self.assertEqual(r["state"], "transport"); self.assertIn("open_writer", r["faults"]); self.assertEqual(k, [signal.SIGKILL])
            self.assertLess(time.monotonic() - t, 3.0)
            it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=lambda argv, attempt=None: dict(r))
            self.assertEqual((it["state"], it["reason"], it["safety"]), ("transport_error", "transport_exception", "unverified"))
        def r12():
            spy, att = [], {"popen": False}
            with self.assertRaises(P.ControlPrelaunch): P.run_capped([], popen=lambda *a, **k: spy.append(1), attempt=att)
            self.assertEqual((spy, att["popen"]), ([], False))
            it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=lambda argv, attempt=None: P.run_capped([], attempt=attempt))
            self.assertEqual((it["state"], it["reason"], it["safety"]), ("error", "exception_prelaunch", "none"))
        def r13():
            seen, att = [], {"popen": False}
            def bad(argv, **k): seen.append(list(argv)); raise OSError(errno.EAGAIN, "injected popen")
            with self.assertRaises(OSError): P.run_capped(["fake"], popen=bad, attempt=att)
            self.assertEqual((seen, att["popen"]), ([["fake"]], True))
            def run(c, ctl, u, clk, t0, a):
                return P.run_control(c, ctl, u, clock=clk, t0=t0, attempt=a,
                                     runner=lambda argv, attempt=None: P.run_capped(argv, popen=bad, attempt=attempt))
            env, S = P.run_controls(_c1_rec(), "/c", run, _C1Clock([0.0, 1.0]), 0.0)
            i0 = env["items"][0]
            self.assertEqual((i0["state"], i0["reason"], i0["safety"], S), ("error", "exception_postlaunch", "unverified", 2))
            self.assertEqual(env["items"][1]["reason"], "k1_unverified"); self.assertTrue(P.valid_controls(env), env)
        def r14():
            r, k = go(_C1FakeProc(out=b"x", waits=("hang", "ok")), timeout=0.5)
            self.assertEqual((r["state"], r["faults"], r["out"], k), ("timeout", [], b"x", [signal.SIGKILL]))
            r2, k2 = go(_C1FakeProc(out=b"x", waits=("hang", "hang")), timeout=0.5)
            self.assertEqual(r2["state"], "transport"); self.assertIn("reap", r2["faults"]); self.assertNotIn("open_writer", r2["faults"])
        self.table([("stdout_65536", r1), ("stdout_65537", r2), ("stderr_flood", r3), ("fair_pump", r4),
                    ("deadline_before_read", r5), ("deadline_before_iteration", r6), ("stderr_saturating", r7),
                    ("kill_error", r8), ("close_error", r9), ("reap_error", r10), ("escaped_writer", r11),
                    ("proven_pre_popen_fault", r12), ("attempted_popen_raises_unknown", r13), ("deadline_both_eof_reaped", r14)], 14)

    # ------------------------------------------------------------------ C2 gating/isolation (69 rows)
    def test_c1_06_all_preconditions(self):
        self.need()
        def bad_check(ph, i): c = _c1_check(ph); c["results"][i][1] = "FAIL"; return c
        def to(ph): return {"phase": ph, "results": [["check process", "UNVERIFIED", "timed out after 180s"]]}
        breaks = [
            ("aborted", lambda r: r.__setitem__("aborted", "x")),
            ("dummy", lambda r: r["dummy"].__setitem__("created", False)),
            ("ipv6", lambda r: r["dummy"].__setitem__("ipv6_disabled", False)),
            ("initial", lambda r: r["initial"][1].__setitem__(1, "FAIL")),
            ("provisional", lambda r: r["provisional"][2].__setitem__(1, "FAIL")),
            ("valid_before", lambda r: r["check_lo_only"]["results"].pop(0)),
            ("valid_after", lambda r: r["check_qa0"]["results"].pop(0)),
            ("nonbrowser_before", lambda r: r.__setitem__("check_lo_only", bad_check("before", 3))),
            ("nonbrowser_after", lambda r: r.__setitem__("check_qa0", bad_check("after", 6))),
            ("child_timeout_before", lambda r: r.__setitem__("check_lo_only", to("before"))),
            ("child_timeout_after", lambda r: r.__setitem__("check_qa0", to("after"))),
            ("unsafe_before", lambda r: r["check_lo_only"]["results"][-1][2].__setitem__("survivors", 1)),
            ("unsafe_after", lambda r: r["check_qa0"]["results"][-1][2].__setitem__("escaped", 2)),
            ("safety_detail_malformed", lambda r: r["check_qa0"]["results"][-1].__setitem__(2, {}))]
        def guard(reason, brk):
            def f():
                rec = _c1_rec(); brk(rec); calls = []
                self.assertEqual(P.control_preconditions(rec), reason)
                env, S = P.run_controls(rec, "/c", _c1_ctl_run({}, calls), _C1Clock([0.0]), 0.0)
                self.assertEqual((calls, env["status"], env["reason"], S, env["items"], env["stop"], env["admission"]),
                                 ([], "not_run", reason, 0, [], False, None))
                self.assertTrue(P.valid_controls(env))
            return f
        rows = [("pre_" + n, guard(n, b)) for n, b in breaks]
        def order(both):
            def f():
                calls = []
                class Ops:
                    netlink = staticmethod(lambda: type("NL", (), {"close": lambda self: None})())
                    userns = staticmethod(lambda: "4:1"); pidns = staticmethod(lambda: "pid:[1]")
                    set_up = staticmethod(lambda nl, i: None); link_index = staticmethod(lambda nl, n: {"lo": 1, "qa0": 2}[n])
                    create_dummy = staticmethod(lambda nl, n: None); add_addr4 = staticmethod(lambda *a: None)
                    disable_ipv6 = staticmethod(lambda n: True); clock = staticmethod(_C1Clock([0.0, 1.0, 2.0]))
                    snapshot = staticmethod(lambda nl: {"links": [0, 0], "nexthops": []})
                    @staticmethod
                    def run_check(c, ph, u):
                        calls.append(ph)
                        return _c1_check(ph) if (both or ph == "after") else to("before")
                    run_control = staticmethod(_c1_ctl_run({"B0": _c1_ran("B0"), "P": _c1_ran("P")}, calls))
                with _C1Patch(initial_checks=lambda s: [[i, "PASS", {}] for i in P.INIT_IDS], valid_snapshot=lambda s: True,
                              links_summary=lambda s: {"lo": {"index": 1, "up": True, "kind": None}, "qa0": {"index": 2, "up": True, "kind": "dummy"}},
                              addr_summary=lambda s, k, f: sorted({(1, "127.0.0.1", 8), (2, "192.0.2.1", 32)}) if k == "addrs4" else [],
                              route_findings=lambda s, q: ([], [], True)):
                    rec, rc = P.inner("/c", Ops)
                self.assertEqual(calls, ["before", "after", "B0", "P"] if both else ["before"])
                if not both: self.assertNotIn("controls", rec)
            return f
        rows += [("order_after_both_checks", order(True)), ("order_abort_no_controls", order(False))]
        variants = [("survivors", lambda d: d.__setitem__("survivors", 1), "unsafe"),
                    ("escaped", lambda d: d.__setitem__("escaped", 1), "unsafe"),
                    ("profile_false", lambda d: d.__setitem__("profile_removed", False), "unsafe"),
                    ("errors_nonempty", lambda d: d.__setitem__("cleanup_errors", ["rm"]), "unsafe"),
                    ("missing_detail", lambda d: d.pop("survivors"), "malformed"),
                    ("bool_count", lambda d: d.__setitem__("escaped", True), "malformed")]
        for ph, sect in (("before", "check_lo_only"), ("after", "check_qa0")):
            for verdict in ("PASS", "FAIL"):
                for vn, mut, kind in variants:
                    def f(ph=ph, sect=sect, verdict=verdict, mut=mut, kind=kind):
                        rec = _c1_rec(); rec[sect]["results"][-1][1] = verdict; mut(rec[sect]["results"][-1][2]); calls = []
                        want = "unsafe_" + ph if kind == "unsafe" else "safety_detail_malformed"
                        self.assertEqual(P.control_preconditions(rec), want)
                        env, S = P.run_controls(rec, "/c", _c1_ctl_run({}, calls), _C1Clock([0.0]), 0.0)
                        self.assertEqual((calls, env["reason"]), ([], want))
                        own = P.verdict_of(rec); self.assertIn(own, (0, 1, 2))
                    rows.append(("%s_%s_%s" % (ph, verdict, vn), f))
        self.table(rows, 40)

    def test_c1_07_safe_timeout_eligible(self):
        self.need()
        def f(ph):
            def g():
                rec = _c1_rec(); det = rec["check_lo_only" if ph == "before" else "check_qa0"]["results"][-1][2]
                self.assertNotIn("teardown_seconds", det)
                self.assertIsNone(P.control_preconditions(rec))
                self.assertFalse(P.browser_pass(det, ph == "after"))         # admission only, never a browser pass
                calls = []
                env, S = P.run_controls(rec, "/c", _c1_ctl_run({"B0": _c1_ran("B0"), "P": _c1_ran("P")}, calls), _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual(calls, ["B0", "P"])
            return g
        self.table([("before_timeout", f("before")), ("after_timeout_no_teardown", f("after"))], 2)

    def entry_env(self, over, browser_calls):
        def fake_entry(phase, userns, fds, add):
            for k, cid in P.CTL_ISO: add(cid, {"PASS": True, "FAIL": False, "UNVERIFIED": None}[over.get(k, "PASS")], fds if k == "fds" else {})
        def fake_browser(chrome, **kw): browser_calls.append(kw); return _c1_detail(teardown_seconds=None)
        return _C1Patch(_entry_results=fake_entry, browser_online=fake_browser,
                        fd_report=lambda: {0: ("chr", "/dev/null rdev=1:3"), 1: ("fifo", "pipe:[11]"), 2: ("fifo", "pipe:[12]")})

    def test_c1_08_entry_gate(self):
        self.need()
        def row(k, v):
            def f():
                bc = []; buf = _io.StringIO()
                with self.entry_env({k: v}, bc), _cl.redirect_stdout(buf): rc = P.control("/c", "B0", "4:1")
                self.assertEqual((rc, bc), (0, []))
                out = buf.getvalue().encode(); self.assertIsNone(_J.loads(out)["browser"])
                it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=_c1_runner(out))
                self.assertEqual((it["state"], it["reason"]), ("not_launched", "isolation"))
                self.assertEqual(it["safety"], "fail" if v == "FAIL" else "unverified")
                calls = []
                env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": it, "P": _c1_ran("P")}, calls), _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual(calls, ["B0"]); self.assertEqual(S, 1 if v == "FAIL" else 2)
            return f
        self.table([("%s_%s" % (k, v), row(k, v)) for k, _ in (P.CTL_ISO if hasattr(P, "CTL_ISO") else [(x, 0) for x in ("caps", "ns", "fds", "raw", "lookup", "conn", "local")])
                    for v in ("FAIL", "UNVERIFIED")], 14)

    def test_c1_09_parent_pipe_provenance(self):
        self.need()
        def row(out, pipes, want, safety):
            def f():
                it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=_c1_runner(out, pipes=pipes))
                self.assertEqual((it["provenance"], it["safety"]), (want, safety))
                self.assertNotIn("pipe:[", _J.dumps(it))
                calls = []
                env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": it, "P": _c1_ran("P")}, calls), _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual(calls, ["B0", "P"] if safety == "safe" else ["B0"]); self.assertEqual(S, P.S_CODE[safety])
            return f
        bad_fds = {"0": ["chr", "/dev/null rdev=1:3"], "1": "garbage", "2": ["fifo", "pipe:[12]"]}
        def adverse(obj, pipes, state, prov, safety, S_want, facts, withheld):
            def f():
                out = _c1_raw(obj)
                it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=_c1_runner(out, pipes=pipes))
                self.assertEqual((it["state"], it["reason"], it["provenance"], it["safety"]), (state, "schema", prov, safety))
                if facts: self.assertEqual({k: it["facts"][k] for k in facts}, facts)
                self.assertNotIn("pipe:[", _J.dumps(it))
                calls = []; run = _c1_real_run({"B0": out}, pipes)
                def counted(c, ctl, *a): calls.append(ctl); return run(c, ctl, *a)
                env, S = P.run_controls(_c1_rec(), "/c", counted, _C1Clock([0.0, 1.0, 2.0]), 0.0)
                self.assertEqual((calls, S), (["B0"], S_want))
                if withheld: self.assertFalse(P.valid_controls(env)); self.assertEqual(P.revalidated_controls(env), P.CTL_WITHHELD)
                else: self.assertTrue(P.valid_controls(env), env)
            return f
        ok, bad = ("pipe:[11]", "pipe:[12]"), ("pipe:[11]", "pipe:[99]")
        D = _c1_detail
        nulls = {k: None for k in ("isolation", "survivors", "escaped", "profile_removed", "cleanup_errors_n")}
        ADV = [
            ("mismatch_unrelated_malformed", _c1_out_obj(extra={"x": 1}), bad, "invalid", "mismatch", "fail", 1, None, False),
            ("entry_fail_nonnull_browser", _c1_out_obj(entry_over={"caps": "FAIL"}), ok, "invalid", "ok", "fail", 1,
             {"isolation": _c1_iso(caps="FAIL")}, False),
            ("survivors_fail_bad_timing", _c1_out_obj(browser=D(survivors=1, cleanup_seconds="bad")), ok, "invalid", "ok", "fail", 1,
             {"survivors": 1}, False),
            ("escaped_fail_bad_cleanup", _c1_out_obj(browser=D(escaped=2, cleanup_errors="x")), ok, "invalid", "ok", "fail", 1,
             {"escaped": 2, "cleanup_errors_n": None}, False),
            ("profile_false_bad_survivor", _c1_out_obj(browser=D(profile_removed=False, survivors="x")), ok, "invalid", "ok", "fail", 1,
             {"profile_removed": False, "survivors": None}, False),
            ("cleanup_nonempty_unrelated_invalid", _c1_out_obj(browser=D(outcome="bogus", cleanup_errors=["rm"])), ok, "invalid", "ok",
             "fail", 1, {"cleanup_errors_n": 1}, False),
            ("adverse_count_over_cap", _c1_out_obj(browser=D(survivors=5000)), ok, "invalid", "ok", "fail", 1, {"survivors": 5000}, True),
            ("unattributable_ctl_with_fail_entry", _c1_out_obj("P", entry_over={"caps": "FAIL"}), ok, "invalid", "unavailable",
             "unverified", 2, nulls, False)]
        CANON = {"0": ["chr", "/dev/null rdev=1:3"], "1": ["fifo", "pipe:[11]"], "2": ["fifo", "pipe:[12]"]}
        def fdx(**kv): d = dict(CANON); d.update(kv); return d
        def prow(out, want, S_want, pipes=ok, rc=0, state="ok", facts=None, companion=None):
            def f():
                runner = _c1_runner(out, state=state, rc=rc, pipes=pipes)
                it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=runner)
                self.assertEqual((it["state"], it["reason"], it["safety"]), want, "direct returned item")
                if facts is not None: self.assertEqual({k: it["facts"][k] for k in facts}, facts, "facts retained or null")
                self.assertNotIn("pipe:[", _J.dumps(it), "no raw pipe identity in the item")
                calls = []
                def run(c, ctl, u, clk, t0, a): calls.append(ctl); return P.run_control(c, ctl, u, clock=clk, t0=t0, attempt=a, runner=runner)
                env, S = P.run_controls(_c1_rec(), "/c", run, _C1Clock([0.0, 1.0, 2.0]), 0.0)
                self.assertEqual(calls, ["B0"], "K2 not invoked")
                self.assertEqual(S, S_want, "trusted S")
                self.assertTrue(P.valid_controls(env), env)
                self.assertNotEqual(env["safety"], "safe", "projection never SAFE")
                if companion: companion()
            return f
        def schema_companion():                                         # MC17 companion (#27 7958072069): rc 0, safe facts, extra field
            runner = _c1_runner(_c1_raw(_c1_out_obj(extra={"x": 1})))
            it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=runner)
            self.assertEqual((it["state"], it["reason"], it["safety"]), ("invalid", "schema", "unverified"),
                             "companion: schema-invalid item with safe facts is NV, never SAFE")
            self.assertEqual(it["facts"], {"isolation": _c1_iso(), "survivors": 0, "escaped": 0, "profile_removed": True, "cleanup_errors_n": 0},
                             "companion: independently safe facts retained, nothing invented")
            self.assertEqual(it["provenance"], "ok", "companion: canonical matching provenance")
            calls = []
            def run(c, ctl, u, clk, t0, a): calls.append(ctl); return P.run_control(c, ctl, u, clock=clk, t0=t0, attempt=a, runner=runner)
            env, S = P.run_controls(_c1_rec(), "/c", run, _C1Clock([0.0, 1.0, 2.0]), 0.0)
            self.assertEqual((calls, S), (["B0"], 0), "companion: no K2, trusted S0 neutral")
            self.assertNotEqual(env["safety"], "safe", "companion: no outer SAFE")
            out2 = self.final(dict(self.good(0), controls=env), 0, S, 0, 0, 0)
            self.assertNotIn("R31 CONTROL SAFETY SAFE", out2, "companion: report never says SAFE")
        V = ("ran", None, "unverified")
        NEW14 = [
            ("fds_alias_collision_unavailable", prow(_c1_child_out(fds=dict(CANON, **{"01": ["fifo", "pipe:[99]"]})), V, 2)),
            ("fds_alias_only_unavailable", prow(_c1_child_out(fds={"00": CANON["0"], "01": CANON["1"], "02": CANON["2"]}), V, 2)),
            ("fds_dict_value_unavailable", prow(_c1_child_out(fds=fdx(**{"1": {"fifo": 0, "pipe:[11]": 1}})), V, 2)),
            ("fds_string_value_unavailable", prow(_c1_child_out(fds=fdx(**{"1": "fp"})), V, 2)),
            ("fds_three_item_list_unavailable", prow(_c1_child_out(fds=fdx(**{"1": ["fifo", "pipe:[11]", "x"]})), V, 2)),
            ("fds_malformed_plus_entry_fail", prow(_c1_child_out(entry_over={"caps": "FAIL"}, fds=fdx(**{"1": "fp"}), launched=False),
                                                   ("not_launched", "isolation", "fail"), 1, facts={"isolation": _c1_iso(caps="FAIL")})),
            ("rc_nonzero_entry_fail", prow(_c1_child_out(entry_over={"caps": "FAIL"}, launched=False), ("invalid", "rc_nonzero", "fail"), 1,
                                           rc=1, facts={"isolation": _c1_iso(caps="FAIL")})),
            ("rc_nonzero_browser_adverse", prow(_c1_child_out(browser=_c1_detail(survivors=1)), ("invalid", "rc_nonzero", "fail"), 1,
                                                rc=1, facts={"survivors": 1})),
            ("rc_nonzero_pipe_mismatch", prow(_c1_child_out(), ("invalid", "rc_nonzero", "fail"), 1, rc=1, pipes=bad)),
            ("rc_nonzero_safe_looking", prow(_c1_child_out(), ("invalid", "rc_nonzero", "unverified"), 2, rc=1, facts=nulls,
                                             companion=schema_companion)),
            ("rc_nonzero_wrong_id", prow(_c1_child_out("P"), ("invalid", "rc_nonzero", "unverified"), 2, rc=1, facts=nulls)),
            ("timeout_adverse_bytes_unattributed", prow(_c1_child_out(browser=_c1_detail(survivors=1)), ("child_timeout", "child_timeout", "unverified"),
                                                        2, state="timeout", facts=nulls)),
            ("rc_nonzero_malformed_report", prow(b'{"ctl": "B0", "entry": [\n', ("invalid", "rc_nonzero", "unverified"), 2, rc=1, facts=nulls)),
            ("cap_adverse_bytes_unattributed", prow(_c1_child_out(browser=_c1_detail(survivors=1)), ("transport_error", "stdout_cap", "unverified"),
                                                    2, state="cap", facts=nulls))]
        self.table([("matching", row(_c1_child_out(), ("pipe:[11]", "pipe:[12]"), "ok", "safe")),
                    ("nonmatching", row(_c1_child_out(), ("pipe:[11]", "pipe:[99]"), "mismatch", "fail")),
                    ("unavailable", row(_c1_child_out(fds=bad_fds), ("pipe:[11]", "pipe:[12]"), "unavailable", "unverified"))]
                   + [(n, adverse(o, pp, st, prv, sf, S, fc, wh)) for n, o, pp, st, prv, sf, S, fc, wh in ADV] + NEW14, 25)

    def test_c1_10_control_id_closed(self):
        self.need()
        def row(argv, want_rc, want_out):
            def f():
                bc = []; buf = _io.StringIO()
                with self.entry_env({}, bc), _cl.redirect_stdout(buf): rc = P.main(argv)
                self.assertEqual(rc, want_rc)
                if want_out: self.assertEqual(_J.loads(buf.getvalue())["ctl"], argv[4]); self.assertEqual(bc, [{"ctl": argv[4]}])
                else: self.assertEqual((buf.getvalue(), bc), ("", []))
            return f
        base = ["control", "--chrome", "/c", "--ctl", "%s", "--userns", "4:1"]
        mk = lambda c: [x % c if "%s" in x else x for x in base]
        self.table([("B0", row(mk("B0"), 0, True)), ("P", row(mk("P"), 0, True)), ("unknown", row(mk("Z9"), 2, False)),
                    ("missing", row(["control", "--chrome", "/c", "--userns", "4:1"], 2, False)),
                    ("extra_flag", row(mk("B0") + ["--extra"], 2, False)),
                    ("unexpected_phase", row(["control", "--chrome", "/c", "--phase", "after", "--userns", "4:1"], 2, False))], 6)

    def golden_env(self, log):
        def conn(fam, ip, port, kind, bind=None): log.append(("conn", ip, port, kind, bind)); return "ENETUNREACH" if ip != "192.0.2.1" else "ECONNREFUSED"
        class NL:
            def close(self): pass
        class FakeN:
            Netlink = NL
            @staticmethod
            def route_get(nl, fam, ip): log.append(("route", ip)); return "error", "ENETUNREACH"
        return _C1Patch(status_caps=lambda: {k: ["0000000000000000"] for k in ("CapInh", "CapPrm", "CapEff", "CapBnd", "CapAmb")} | {"NoNewPrivs": ["1"]},
                        ns_owner=lambda: ((4, 1), (4, 1)), try_socket=lambda *a: "EPERM", raw_ok=lambda m, p, g: True,
                        probe_conn=conn, N=FakeN, fd_report=lambda: {0: ("chr", "/dev/null rdev=1:3"), 1: ("fifo", "pipe:[1]"), 2: ("fifo", "pipe:[2]")},
                        browser_online=lambda chrome, **kw: log.append(("browser", tuple(sorted(kw.items())))) or _c1_detail())

    def test_c1_11_entry_golden_equivalence(self):
        self.need()
        def golden(ph):
            def f():
                log = []; buf = _io.StringIO()
                with self.golden_env(log), _cl.redirect_stdout(buf): P.check("/c", ph, "4:1")
                obj = _J.loads(buf.getvalue())
                self.assertEqual([r[0] for r in obj["results"]], P.ids_for(ph))
                self.assertEqual([r[1] for r in obj["results"]][:-1], ["PASS"] * (len(P.ids_for(ph)) - 1))
                bound = [e for e in log if e[0] == "conn" and e[4] == "192.0.2.1"]
                local = [e for e in log if e[0] == "conn" and e[1] == "192.0.2.1"]
                self.assertEqual(len(bound), 2 * len(P.PUBLIC4) if ph == "after" else 0)
                self.assertEqual(len(local), 1 if ph == "after" else 0)
                self.assertEqual([e for e in log if e[0] == "browser"], [("browser", ())])   # acceptance: no control token
                self.assertEqual(log.index([e for e in log if e[0] == "browser"][0]), len(log) - 1)
            return f
        def same():
            la, lc = [], []; ba, bc = _io.StringIO(), _io.StringIO()
            with self.golden_env(la), _cl.redirect_stdout(ba): P.check("/c", "after", "4:1")
            with self.golden_env(lc), _cl.redirect_stdout(bc): P.control("/c", "P", "4:1")
            a = _J.loads(ba.getvalue()); c = _J.loads(bc.getvalue())
            self.assertEqual(a["results"][:-1], c["entry"]); self.assertEqual(la[:-1], lc[:-1])
            self.assertEqual(lc[-1], ("browser", (("ctl", "P"),)))
        def no_real():
            called = []
            with _C1Patch(run_control=lambda *a, **k: called.append(1)):
                class Old:                                                       # an old fake: no control hook
                    netlink = staticmethod(lambda: type("NL", (), {"close": lambda self: None})())
                    userns = staticmethod(lambda: "4:1"); pidns = staticmethod(lambda: "pid:[1]")
                    set_up = staticmethod(lambda nl, i: None); link_index = staticmethod(lambda nl, n: {"lo": 1, "qa0": 2}[n])
                    create_dummy = staticmethod(lambda nl, n: None); add_addr4 = staticmethod(lambda *a: None)
                    disable_ipv6 = staticmethod(lambda n: True); snapshot = staticmethod(lambda nl: {"links": [0, 0], "nexthops": []})
                    run_check = staticmethod(lambda c, ph, u: {"phase": ph, "results": [[i, "PASS", {}] for i in P.ids_for(ph)]})
                with _C1Patch(initial_checks=lambda s: [[i, "PASS", {}] for i in P.INIT_IDS], valid_snapshot=lambda s: True,
                              links_summary=lambda s: {"lo": {"index": 1, "up": True, "kind": None}, "qa0": {"index": 2, "up": True, "kind": "dummy"}},
                              addr_summary=lambda s, k, f: sorted({(1, "127.0.0.1", 8), (2, "192.0.2.1", 32)}) if k == "addrs4" else [],
                              route_findings=lambda s, q: ([], [], True)):
                    rec, rc = P.inner("/c", Old)
                    self.assertNotIn("controls", rec); self.assertEqual(called, [])
                    class Placeholder(Old):                                      # placeholder {} details cannot authorize
                        clock = staticmethod(_C1Clock([0.0]))
                        run_control = staticmethod(lambda *a: called.append(1))
                    rec, rc = P.inner("/c", Placeholder)
                    self.assertEqual((rec["controls"]["status"], rec["controls"]["reason"], called), ("not_run", "safety_detail_malformed", []))
        self.table([("before_golden", golden("before")), ("after_golden", golden("after")), ("control_entry_equals_after", same),
                    ("old_fakes_never_real", no_real)], 4)

    # ------------------------------------------------------------------ C3 argv/env (6 rows)
    def launch_capture(self, **kw):
        cap = []
        class Sub:
            PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired
            @staticmethod
            def Popen(args, **k): cap.append((list(args), dict(k["env"]))); raise OSError(errno.ENOENT, "fake launch")
            run = staticmethod(lambda *a, **k: None)
        import shutil
        with _C1Patch(subprocess=Sub, _remove_profile=lambda prof: shutil.rmtree(prof)):
            r = P.browser_online("/c", sweep=lambda: 0, live_count=lambda: 0, zombie_count=lambda: 0, **kw)
        self.assertEqual(r["outcome"], "launch_error"); self.assertIs(r.get("profile_removed"), True)
        args, env = cap[0]; prof = env["HOME"]
        return [a.replace(prof, "<PROF>") for a in args], {k: (v.replace(prof, "<PROF>")) for k, v in env.items()}, prof

    def test_c1_12_b0_argv_exact(self):
        self.need()
        def r1():
            a, ea, pa = self.launch_capture(); b, eb, pb = self.launch_capture(ctl="B0"); self.assertEqual(a, b)
        def r2():
            a, ea, pa = self.launch_capture(ctl="B0"); b, eb, pb = self.launch_capture(ctl="B0")
            self.assertNotEqual(pa, pb); self.assertFalse(os.path.exists(pa) or os.path.exists(pb))
        self.table([("matched_argv", r1), ("fresh_profile_each", r2)], 2)

    def test_c1_13_p_one_proxy_token(self):
        self.need()
        def r():
            a, _, _ = self.launch_capture(); b, _, _ = self.launch_capture(ctl="P")
            i = next(n for n, x in enumerate(a) if x.startswith("--user-data-dir="))
            self.assertEqual(b, a[:i] + ["--no-proxy-server"] + a[i:]); self.assertEqual(len(b), len(a) + 1)
        self.table([("singleton_before_user_data_dir", r)], 1)

    def test_c1_14_env_acceptance_unchanged(self):
        self.need()
        def acc(ph):
            def f():
                log = []; buf = _io.StringIO()
                with self.golden_env(log), _cl.redirect_stdout(buf): P.check("/c", ph, "4:1")
                self.assertEqual([e for e in log if e[0] == "browser"], [("browser", ())])
                a, ea, _ = self.launch_capture(); self.assertEqual(ea, {"HOME": "<PROF>", "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
                self.assertEqual((P.BROWSER_DEADLINE, P.TEARDOWN_BUDGET, P.CLEANUP_BUDGET), (30, 12.0, 50.0))
            return f
        def parity():
            _, ea, _ = self.launch_capture(); _, eb, _ = self.launch_capture(ctl="B0"); _, ep, _ = self.launch_capture(ctl="P")
            self.assertEqual(ea, eb); self.assertEqual(ea, ep)
        self.table([("acceptance_before", acc("before")), ("acceptance_after", acc("after")), ("b0_p_env_parity", parity)], 3)

    # ------------------------------------------------------------------ C4 schema/sanitizer (80 rows)
    def proj(self, rec):
        text, disp = P.emitted_record(_J.dumps(rec, sort_keys=True, separators=(",", ":")), rec)
        return text, disp

    def test_c1_15_closed_valid_states(self):
        self.need()
        def run_env(items, clock=(0.0, 1.0), **kw):
            return P.run_controls(_c1_rec(), "/c", _c1_ctl_run(items, **kw), _C1Clock(list(clock)), 0.0)[0]
        def ran(ctl): return _c1_ran(ctl)
        def k1(it): return run_env({"B0": it, "P": ran("P")})
        cases = [
            ("pre_not_run", lambda: P.run_controls(_c1_rec(dummy={"created": False}), "/c", _c1_ctl_run({}), _C1Clock([0.0]), 0.0)[0]),
            ("top_error_prelaunch_empty", lambda: P._envelope("error", "exception_prelaunch", [], None)[0]),
            ("safe_pair", lambda: run_env({"B0": ran("B0"), "P": ran("P")})),
            ("entry_fail", lambda: k1(P._item("B0", "not_launched", "isolation", isolation=_c1_iso(caps="FAIL"), provenance="ok", ts=1.0, te=2.0))),
            ("entry_nv", lambda: k1(P._item("B0", "not_launched", "isolation", isolation=_c1_iso(conn="UNVERIFIED"), provenance="ok", ts=1.0, te=2.0))),
            ("child_timeout", lambda: k1(P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0))),
            ("transport_cap", lambda: k1(P._item("B0", "transport_error", "stdout_cap", ts=1.0, te=2.0))),
            ("transport_exception", lambda: k1(P._item("B0", "transport_error", "transport_exception", ts=1.0, te=2.0))),
            ("invalid_rc", lambda: k1(P._item("B0", "invalid", "rc_nonzero", provenance="unavailable", ts=1.0, te=2.0))),
            ("invalid_schema_unavailable", lambda: k1(P._item("B0", "invalid", "schema", provenance="unavailable", ts=1.0, te=2.0))),
            ("invalid_pipe_mismatch", lambda: k1(P._item("B0", "invalid", "schema", provenance="mismatch", ts=1.0, te=2.0))),
            ("k1_admission_skip", lambda: run_env({}, clock=(651.0, 651.0))),
            ("k2_admission_skip", lambda: run_env({"B0": ran("B0"), "P": ran("P")}, clock=(0.0, 651.0))),
            ("b0_error_prelaunch", lambda: run_env({"B0": None, "P": ran("P")}, raise_before="B0")),
            ("b0_error_postlaunch", lambda: run_env({"B0": None, "P": ran("P")}, raise_after="B0")),
            ("p_error_prelaunch", lambda: run_env({"B0": ran("B0"), "P": None}, raise_before="P")),
            ("p_error_postlaunch", lambda: run_env({"B0": ran("B0"), "P": None}, raise_after="P")),
            ("invalid_item_validated_facts_fail", lambda: k1(P._item("B0", "invalid", "schema", provenance="ok", ts=1.0, te=2.0,
                                                                     facts=dict({k: None for k in P.FACT_KEYS}, survivors=1)))),
            ("invalid_item_missing_fact_nv", lambda: k1(P._item("B0", "invalid", "schema", provenance="ok", ts=1.0, te=2.0,
                                                                facts={"isolation": _c1_iso(), "survivors": 0, "escaped": 0,
                                                                       "profile_removed": True, "cleanup_errors_n": None}))),
            ("launch_error_unknown_survivors_profile", lambda: k1(_c1_ran("B0", outcome="launch_error", exit=None, survivors=None,
                                                                          profile_removed=None)))]
        want = {"pre_not_run": ("not_run", "none", False), "top_error_prelaunch_empty": ("error", "none", True),
                "safe_pair": ("run", "safe", False), "entry_fail": ("run", "fail", True), "entry_nv": ("run", "unverified", True),
                "child_timeout": ("run", "unverified", True), "transport_cap": ("run", "unverified", True),
                "transport_exception": ("run", "unverified", True), "invalid_rc": ("run", "unverified", True),
                "invalid_schema_unavailable": ("run", "unverified", True), "invalid_pipe_mismatch": ("run", "fail", True),
                "k1_admission_skip": ("run", "none", True), "k2_admission_skip": ("run", "safe", True),
                "b0_error_prelaunch": ("run", "none", True), "b0_error_postlaunch": ("run", "unverified", True),
                "p_error_prelaunch": ("run", "safe", True), "p_error_postlaunch": ("run", "unverified", True),
                "invalid_item_validated_facts_fail": ("run", "fail", True), "invalid_item_missing_fact_nv": ("run", "unverified", True),
                "launch_error_unknown_survivors_profile": ("run", "unverified", True)}
        def row(name, mk):
            def f():
                env = mk(); self.assertTrue(P.valid_controls(env), env)
                self.assertEqual((env["status"], env["safety"], env["stop"]), want[name])
                if env["status"] == "run": self.assertEqual([i["id"] for i in env["items"]], ["B0", "P"])
                rb = P.revalidated_controls(env); self.assertEqual(rb, env)
                text, disp = self.proj(_c1_rec(controls=env)); self.assertEqual(disp["controls"], env)
            return f
        self.table([(n, row(n, mk)) for n, mk in cases], 20)

    def test_c1_16_malformed_withheld(self):
        self.need()
        CAN = "CANARY-MALFORMED-SECRET"
        def base(): return _J.loads(_J.dumps(_c1_env(_c1_ran("B0"), _c1_ran("P", **_C1_PASSCORE))))
        def item(e, i=1): return e["items"][i]
        muts = [
            ("extra_envelope_key", lambda e: e.__setitem__("x", CAN)),
            ("missing_envelope_key", lambda e: e.pop("stop")),
            ("bad_version", lambda e: e.__setitem__("v", 2)),
            ("wrong_status", lambda e: e.__setitem__("status", "ok")),
            ("invalid_reason", lambda e: e.__setitem__("reason", CAN)),
            ("nonbool_stop", lambda e: e.__setitem__("stop", 0)),
            ("inconsistent_stop", lambda e: e.__setitem__("stop", True)),
            ("inconsistent_aggregate_safety", lambda e: e.__setitem__("safety", "none")),
            ("nonfinite_elapsed", lambda e: e["admission"].__setitem__("elapsed_s", float("inf"))),
            ("elapsed_over_900", lambda e: e["admission"].__setitem__("elapsed_s", 901.0)),
            ("wrong_limit", lambda e: e["admission"].__setitem__("limit_s", 700.0)),
            ("reversed_items", lambda e: e["items"].reverse()),
            ("duplicate_ids", lambda e: e["items"].__setitem__(1, dict(e["items"][0]))),
            ("empty_run", lambda e: e.__setitem__("items", [])),
            ("three_items", lambda e: e["items"].append(dict(e["items"][1]))),
            ("unknown_state", lambda e: item(e).__setitem__("state", "weird")),
            ("missing_item_key", lambda e: item(e).pop("t_end_s")),
            ("extra_item_key", lambda e: item(e).__setitem__("note", CAN)),
            ("null_ran_core", lambda e: item(e).__setitem__("core", None)),
            ("nonnull_skipped_core", lambda e: (e["items"].__setitem__(1, P._item("P", "not_run", "admission")), item(e).__setitem__("core", _c1_core()))),
            ("postlaunch_error_empty", lambda e: (e.__setitem__("status", "error"), e.__setitem__("reason", "exception_postlaunch"), e.__setitem__("items", []))),
            ("invalid_isolation_id", lambda e: item(e)["isolation"].__setitem__("bogus", "PASS")),
            ("invalid_isolation_verdict", lambda e: item(e)["isolation"].__setitem__("caps", "OK")),
            ("bool_survivors", lambda e: item(e)["core"].__setitem__("survivors", False)),
            ("escaped_over_4096", lambda e: item(e)["core"].__setitem__("escaped", 4097)),
            ("wrong_time_type", lambda e: item(e).__setitem__("t_start_s", "1.0")),
            ("cleanup_errors_n_over_64", lambda e: item(e)["core"].__setitem__("cleanup_errors_n", 65)),
            ("mismatching_pass", lambda e: item(e)["core"].__setitem__("pass", False)),
            ("wrong_outcome", lambda e: item(e)["core"].__setitem__("outcome", CAN)),
            ("bool_exit", lambda e: item(e)["core"].__setitem__("exit", False)),
            ("negative_count", lambda e: item(e)["core"].__setitem__("zombies", -1)),
            ("nonfinite_teardown", lambda e: item(e)["core"].__setitem__("teardown_s", float("nan"))),
            ("inverted_times", lambda e: (item(e).__setitem__("t_start_s", 5.0), item(e).__setitem__("t_end_s", 4.0))),
            ("nonbool_pass", lambda e: item(e)["core"].__setitem__("pass", 1))]
        def fix(e): e["safety"] = P.aggregate_safety(e["items"])[1]; e["stop"] = P._stop(e["items"])
        def js(x): return _J.loads(_J.dumps(x))
        def pair(b0=None, p=None, adm="keep"):
            def m(e):
                if b0 is not None: e["items"][0] = js(b0)
                if p is not None: e["items"][1] = js(p)
                if adm != "keep": e["admission"] = adm
                fix(e)
            return m
        A651 = {"elapsed_s": 651.0, "limit_s": 650.0}
        def facts_core(e): item(e)["facts"]["survivors"] = 1; item(e)["safety"] = "fail"; fix(e)
        muts += [
            ("unsafe_B0_ran_P", pair(b0=_c1_ran("B0", survivors=1))),
            ("unverified_B0_ran_P", pair(b0=_c1_ran("B0", prov="unavailable"))),
            ("noncomparable_B0_ran_P", pair(b0=P._item("B0", "error", "exception_prelaunch"))),
            ("mismatched_K2_skip_reason", pair(b0=_c1_ran("B0", survivors=1), p=P._item("P", "not_run", "k1_unverified"))),
            ("safe_B0_unjustified_k1_unsafe", pair(p=P._item("P", "not_run", "k1_unsafe"))),
            ("B0_admission_P_wrong_reason", pair(b0=P._item("B0", "not_run", "admission"), p=P._item("P", "not_run", "admission"), adm=A651)),
            ("invoked_pair_elapsed_over_650", pair(adm=A651)),
            ("admission_refusal_elapsed_le_650", pair(p=P._item("P", "not_run", "admission"))),
            ("invoked_pair_null_metadata", pair(adm=None)),
            ("facts_core_mismatch", facts_core),
            ("bool_fact_count", lambda e: item(e)["facts"].__setitem__("escaped", False)),
            ("extra_facts_key", lambda e: item(e)["facts"].__setitem__("note", CAN)),
            ("invalid_admission_clock_envelope", pair(b0=P._item("B0", "not_run", "admission_clock"), p=P._item("P", "not_run", "k1_not_comparable")))]
        def row(m):
            def f():
                e = base(); self.assertTrue(P.valid_controls(e)); m(e)
                self.assertFalse(P.valid_controls(e)); self.assertEqual(P.revalidated_controls(e), P.CTL_WITHHELD)
                rec = _c1_rec(controls=e)
                try: raw = _J.dumps(rec, sort_keys=True, separators=(",", ":"))
                except ValueError: raw = _J.dumps(rec, sort_keys=True, separators=(",", ":"), allow_nan=True)
                rc, out = _c1_report(rec, raw=raw)
                printed = out.split("BEGIN R31 RECORD", 1)[1].split("END R31 RECORD", 1)[0]
                self.assertNotIn(CAN, printed); self.assertIn('"controls":{"reason":"malformed","status":"withheld","v":1}', printed)
                self.assertIn("R31 CONTROL WITHHELD (malformed)", out)
            return f
        self.table([(n, row(m)) for n, m in muts], 47)

    def test_c1_17_absent_controls_hash(self):
        import hashlib as _h
        def r1():
            rec = {"kernel": "k", "dummy": {"created": True}, "check_qa0": {"phase": "after", "results": []}}
            raw = _J.dumps(rec, sort_keys=True, separators=(",", ":")); text, disp = P.emitted_record(raw, rec)
            self.assertEqual(text, raw); self.assertIs(disp, rec)
            self.assertEqual(_h.sha256(text.encode()).hexdigest(), _h.sha256(raw.encode()).hexdigest())
        def r2():
            d = _diag_ok()
            rec = {"kernel": "k", "check_qa0": {"phase": "after", "results": [[P.id_browser("after"), "FAIL", {"diag": d}]]}}
            raw = _J.dumps(rec, sort_keys=True, separators=(",", ":")); text, disp = P.emitted_record(raw, rec)
            want = {"kernel": "k", "check_qa0": {"phase": "after", "results": [[P.id_browser("after"), "FAIL", {"diag": P.revalidated(d)}]]}}
            self.assertEqual(text, _J.dumps(want, sort_keys=True, separators=(",", ":"), allow_nan=False))
        self.table([("old_no_controls_no_diag_raw_hash", r1), ("old_core_diag_sanitized", r2)], 2)

    def test_c1_18_nested_canaries(self):
        self.need()
        CAN = "CANARY-NESTED-SECRET"
        env = lambda: _c1_env(_c1_ran("B0"), _c1_ran("P"))
        places = [
            ("controls_in_kernel", lambda r: r.__setitem__("kernel", {"controls": CAN})),
            ("controls_in_dummy", lambda r: r["dummy"].__setitem__("controls", CAN)),
            ("controls_in_initial_detail", lambda r: r["initial"][0][2].__setitem__("controls", CAN)),
            ("controls_in_check_detail", lambda r: r["check_qa0"]["results"][0][2].__setitem__("controls", CAN)),
            ("controls_in_control_item", lambda r: r.__setitem__("controls", dict(env(), items=[dict(env()["items"][0], controls=CAN), env()["items"][1]]))),
            ("controls_in_control_diag", lambda r: r.__setitem__("controls", dict(env(), items=[env()["items"][0], dict(env()["items"][1], diag={"controls": CAN})]))),
            ("diag_in_kernel", lambda r: r.__setitem__("kernel", {"diag": CAN})),
            ("diag_in_control_core", lambda r: r.__setitem__("controls", dict(env(), items=[env()["items"][0], dict(env()["items"][1], core=dict(env()["items"][1]["core"], diag=CAN))])))]
        def row(m):
            def f():
                rec = _c1_rec(controls=env()); m(rec)
                rc, out = _c1_report(rec)
                after = out.split("END R31 RECORD", 1)[1]; printed = out.split("BEGIN R31 RECORD", 1)[1].split("END R31 RECORD", 1)[0]
                self.assertNotIn(CAN, printed); self.assertNotIn(CAN, after)
                self.assertIn("R31-EMITTED-RECORD-SHA256", out); self.assertIn("R31 CORE ", out)
                self.assertEqual(rc, P.combine(P.verdict_of(rec), 0))
            return f
        self.table([(n, row(m)) for n, m in places], 8)

    def test_c1_19_control_diag_revalidation(self):
        self.need()
        CAN = "CANARY-DIAG-SECRET"
        ok = _diag_ok(); inc = _diag_ok(eof=False, stop="deadline", incomplete=["unread"], complete=False)
        rows = [("complete_valid", ok, "valid"), ("incomplete_valid", inc, "valid"), ("missing", None, "null"),
                ("withheld", P.withheld_diag("malformed") if hasattr(P, "withheld_diag") else None, "withheld"),
                ("malformed", {"v": 1, "stderr": "x"}, "withheld"), ("nested_canary", {"v": 1, "x": CAN}, "withheld")]
        def row(d, kind):
            def f():
                b = _c1_detail(teardown_seconds=None)
                if d is not None: b["diag"] = d
                it = P.run_control("/c", "P", "4:1", clock=_C1Clock([1.0, 2.0]), runner=_c1_runner(_c1_child_out("P", browser=b)))
                self.assertEqual((it["state"], it["safety"]), ("ran", "safe"))           # diag never a safety fact
                if kind == "valid": self.assertTrue(P.valid_diag(it["diag"])); self.assertEqual(it["diag"], P.revalidated(d))
                elif kind == "null": self.assertIsNone(it["diag"])
                else: self.assertEqual(it["diag"], P.withheld_diag("malformed"))
                self.assertNotIn(CAN, _J.dumps(it))
                env = _c1_env(_c1_ran("B0"), it); text, disp = self.proj(_c1_rec(controls=env))
                self.assertEqual(disp["controls"]["items"][1]["diag"], it["diag"]); self.assertNotIn(CAN, text)
            return f
        def raw_outer(kind):
            def f():
                env = _c1_env(_c1_ran("B0"), _c1_ran("P", diag=_diag_ok()))
                self.assertTrue(P.valid_controls(env), env)
                raw = _J.loads(_J.dumps(env)); ctx = _C1Patch()
                if kind == "malformed": raw["items"][1]["diag"] = {"v": 1, "stderr": "x"}
                elif kind == "canary": raw["items"][1]["diag"] = {"v": 1, "x": CAN}
                else:
                    def boom(d): raise RuntimeError("injected diag rebuild")
                    ctx = _C1Patch(revalidated=boom)
                with ctx: text, disp = self.proj(_c1_rec(controls=raw))
                c = disp["controls"]
                self.assertTrue(P.valid_controls(c), c)
                self.assertEqual([i["diag"] for i in c["items"]], [None, P.withheld_diag("malformed")])
                nod = lambda x: dict(x, items=[dict(i, diag=None) for i in x["items"]])
                self.assertEqual(nod(c), nod(env)); self.assertEqual(c["safety"], env["safety"]); self.assertNotIn(CAN, text)
            return f
        self.table([(n, row(d, k)) for n, d, k in rows] + [("raw_outer_malformed_diag", raw_outer("malformed")),
                    ("raw_outer_nested_diag_canary", raw_outer("canary")), ("outer_diag_revalidation_fault", raw_outer("fault"))], 9)

    def test_c1_20_exact_caps(self):
        self.need()
        e = _c1_env(_c1_ran("B0", diag=_diag_ok()), _c1_ran("P", diag=_diag_ok()))
        dump = lambda o: len(_J.dumps(o, sort_keys=True, separators=(",", ":"), allow_nan=False))
        L_meta = dump(dict(e, items=[dict(i, diag=None) for i in e["items"]])); L_diag = dump(_diag_ok()); L_tot = dump(e)
        def cap(name, L, delta):
            def f():
                with _C1Patch(**{name: L + delta}): got = P.valid_controls(e)
                self.assertIs(got, delta == 0)
            return f
        rows = []
        for name, L in (("CTL_META_CAP", L_meta), ("DIAG_CAP", L_diag), ("CTL_TOTAL_CAP", L_tot)):
            rows += [("%s_edge" % name, cap(name, L, 0)), ("%s_next" % name, cap(name, L, -1))]
        def real():
            self.assertTrue(P.valid_controls(e)); self.assertLessEqual(L_meta, 4096); self.assertLessEqual(L_tot, 16384)
            self.assertLessEqual(L_diag, 6144)
        rows.append(("real_rebuilt_envelope", real))
        self.table(rows, 7)

    def test_c1_21_optional_key_only(self):
        self.need()
        good = lambda: _c1_rec(check_lo_only={"phase": "before", "results": [[i, "PASS", {}] for i in P.ids_for("before")]},
                               check_qa0={"phase": "after", "results": [[i, "PASS", {}] for i in P.ids_for("after")]})
        rows = [("old_exact_keys", lambda: good(), 0), ("optional_valid", lambda: dict(good(), controls=_c1_env(_c1_ran("B0"), _c1_ran("P"))), 0),
                ("optional_malformed", lambda: dict(good(), controls={"junk": 1}), 0), ("unknown_key", lambda: dict(good(), extra=1), 2),
                ("aborted_core", lambda: {k: v for k, v in dict(good(), aborted="x").items() if k not in ("check_qa0", "snapshot_qa0")}, 2),
                ("explicit_fail_invalid_shape", lambda: dict(good(), provisional=[[P.PROV_IDS[0], "FAIL", {}]], snapshot_qa0=None), 1)]
        def row(mk, want):
            def f(): self.assertEqual(P.verdict_of(mk()), want)
            return f
        self.table([(n, row(mk, w)) for n, mk, w in rows], 6)

    # ------------------------------------------------------------------ C5 report/verdict (78 rows)
    def good(self, own):
        r = _c1_rec(check_lo_only={"phase": "before", "results": [[i, "PASS", {}] for i in P.ids_for("before")]},
                    check_qa0={"phase": "after", "results": [[i, "PASS", {}] for i in P.ids_for("after")]})
        if own == 1: r["provisional"][0][1] = "FAIL"
        if own == 2: r["snapshot_qa0"] = None
        return r

    def final(self, rec, own, S, td, want_rc, want_core):
        rc, out = _c1_report(rec, P.combine(own, S), lambda ns: td)
        self.assertEqual(rc, want_rc)
        self.assertIn("R31 CORE %s" % {0: "OK", 1: "FAIL", 2: "NOT VERIFIED"}[want_core], out)
        self.assertIn("R31 %s" % {0: "PROBE OK", 1: "PROBE FAIL", 2: "PROBE NOT VERIFIED (no-go)"}[want_rc], out)
        if want_rc != 0: self.assertNotIn("PROBE OK", out)
        return out

    def c1_inner(self, items, clock_seq):
        """P.inner with fake ops (no netlink/process): safe core 0, the given control items, an injected clock."""
        det = _c1_detail("parsed", value=True, exit=0, main_exited=True, eof=True, teardown_seconds=0.5, cleanup_seconds=0.2)
        class Ops:
            netlink = staticmethod(lambda: type("NL", (), {"close": lambda self: None})())
            userns = staticmethod(lambda: "4:1"); pidns = staticmethod(lambda: "pid:[1]")
            set_up = staticmethod(lambda nl, i: None); link_index = staticmethod(lambda nl, n: {"lo": 1, "qa0": 2}[n])
            create_dummy = staticmethod(lambda nl, n: None); add_addr4 = staticmethod(lambda *a: None)
            disable_ipv6 = staticmethod(lambda n: True); clock = staticmethod(_C1Clock(clock_seq))
            snapshot = staticmethod(lambda nl: {"links": [0, 0], "nexthops": []})
            run_check = staticmethod(lambda c, ph, u: _c1_check(ph, "PASS", det))
            run_control = staticmethod(_c1_ctl_run(items))
        with _C1Patch(initial_checks=lambda s: [[i, "PASS", {}] for i in P.INIT_IDS], valid_snapshot=lambda s: True,
                      links_summary=lambda s: {"lo": {"index": 1, "up": True, "kind": None}, "qa0": {"index": 2, "up": True, "kind": "dummy"}},
                      addr_summary=lambda s, k, f: sorted({(1, "127.0.0.1", 8), (2, "192.0.2.1", 32)}) if k == "addrs4" else [],
                      route_findings=lambda s, q: ([], [], True)):
            return P.inner("/c", Ops)

    def test_c1_22_core_and_final_safety_matrix(self):
        self.need()
        TD = {0: 0, 1: 1, 2: None}
        envS = {0: lambda: _c1_env(_c1_ran("B0"), _c1_ran("P")), 1: lambda: _c1_env(_c1_ran("B0", survivors=1), P._item("P", "not_run", "k1_unsafe")),
                2: lambda: _c1_env(P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0), P._item("P", "not_run", "k1_unverified"))}
        rows = []
        for own in (0, 1, 2):
            for S in (0, 1, 2):
                for td in (0, 1, 2):
                    def f(own=own, S=S, td=td):
                        rec = dict(self.good(own), controls=envS[S]())
                        core = P.combine(own, td); want = P.combine(P.combine(own, S), td)
                        out = self.final(rec, own, S, TD[td], want, core)
                        self.assertIn("R31 CONTROL SAFETY %s" % {0: "SAFE", 1: "NO-GO", 2: "UNVERIFIED"}[S], out)
                    rows.append(("core%d_S%d_td%d" % (own, S, td), f))
        def extra(ctl, S, want_rc, want_line):
            def f():
                rec = dict(self.good(0), controls=ctl) if ctl is not None else self.good(0)
                out = self.final(rec, 0, S, 0, want_rc, 0)
                if want_line: self.assertIn(want_line, out)
            return f
        rows += [("malformed_projection_S1", extra({"junk": 1}, 1, 1, "R31 CONTROL SAFETY UNKNOWN")),
                 ("malformed_projection_S2", extra({"junk": 1}, 2, 2, "R31 CONTROL SAFETY UNKNOWN")),
                 ("withheld_S0", extra(dict(P.CTL_WITHHELD), 0, 0, "R31 CONTROL WITHHELD (malformed)")),
                 ("exception_before_launch_S0", extra(P._envelope("error", "exception_prelaunch", [], None)[0], 0, 0, "R31 CONTROL ERROR (exception_prelaunch)")),
                 ("exception_after_launch_S2", extra(_c1_env(P._item("B0", "error", "exception_postlaunch"), P._item("P", "not_run", "k1_unverified")), 2, 2, "R31 CONTROL SAFETY UNVERIFIED")),
                 ("no_controls_S0", extra(None, 0, 0, None))]
        def inner_rows(kind):
            def f():
                if kind in ("fail_then_error", "nv_then_error"):
                    b0 = _c1_ran("B0", survivors=1) if kind == "fail_then_error" else _c1_ran("B0", prov="unavailable")
                    trust = {"S": 0, "attempted": False}
                    def boom(items): raise RuntimeError("later")
                    with _C1Patch(_stop=boom):
                        with self.assertRaises(RuntimeError):
                            P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": b0, "P": _c1_ran("P")}), _C1Clock([0.0, 1.0]), 0.0, trust)
                    self.assertEqual(trust["S"], 1 if kind == "fail_then_error" else 2)
                    self.assertTrue(trust["attempted"])
                else:
                    d = {"v": 1, "stderr": "bad"} if kind == "malformed_diag_safe" else None
                    b = _c1_detail(teardown_seconds=None)
                    if d is not None: b["diag"] = d
                    it = P.run_control("/c", "B0", "4:1", clock=_C1Clock([1.0, 2.0]), runner=_c1_runner(_c1_child_out("B0", browser=b)))
                    rec, rc = self.c1_inner({"B0": it, "P": _c1_ran("P")}, [0.0, 1.0, 651.0 if kind == "malformed_diag_safe" else 2.0])
                    env = rec["controls"]; self.assertTrue(P.valid_controls(env), env)
                    self.assertEqual(rc, 0)                                   # trusted exit: core 0, S 0 (evidence-only)
                    if kind == "malformed_diag_safe": self.assertEqual(P.interpret(env), "NOT_INTERPRETABLE")
                    self.final(dict(self.good(0), controls=env), 0, 0, 0, 0, 0)
            return f
        rows += [("confirmed_fail_then_later_error", inner_rows("fail_then_error")), ("known_nv_then_later_error", inner_rows("nv_then_error")),
                 ("core0_malformed_diag_independently_safe", inner_rows("malformed_diag_safe")),
                 ("core0_missing_diag_independently_safe", inner_rows("missing_diag_safe"))]
        self.table(rows, 37)

    def test_c1_23_report_sanitized_only(self):
        self.need()
        def valid():
            rec = dict(self.good(0), controls=_c1_env(_c1_ran("B0"), _c1_ran("P", **_C1_PASSCORE)))
            out = self.final(rec, 0, 0, 0, 0, 0)
            for l in ("R31 CONTROL B0 ran timeout", "R31 CONTROL P ran parsed", "R31 CONTROL RESULT ASSOCIATION_OBSERVED s17=unknown/unknown",
                      "R31 CONTROL SAFETY SAFE"): self.assertIn(l, out)
        def malformed():
            out = self.final(dict(self.good(0), controls={"x": "CANARY-REPORT"}), 0, 0, 0, 0, 0)
            self.assertIn("R31 CONTROL WITHHELD (malformed)", out); self.assertNotIn("CANARY-REPORT", out)
        def local_exc():
            def boom(d): raise RuntimeError("CANARY-EXC")
            with _C1Patch(control_lines=boom): out = self.final(dict(self.good(0), controls=_c1_env(_c1_ran("B0"), _c1_ran("P"))), 0, 0, 0, 0, 0)
            self.assertIn("R31 CONTROL WITHHELD (malformed)", out); self.assertNotIn("CANARY-EXC", out)
        def core_exc():
            def boom(o, path=()): raise RuntimeError("CANARY-CORE")
            with _C1Patch(_scrub=boom):
                rc, out = _c1_report(dict(self.good(0), controls=_c1_env(_c1_ran("B0"), _c1_ran("P"))), 0, lambda ns: 0)
            self.assertEqual(rc, 2); self.assertIn("R31 UNVERIFIED record withheld (sanitizer error)", out)
            self.assertIn("R31 PASS outer", out); self.assertNotIn("CANARY-CORE", out)
        self.table([("valid_projection", valid), ("malformed_projection", malformed), ("local_projection_exception", local_exc),
                    ("whole_core_sanitizer_exception", core_exc)], 4)

    def test_c1_24_safety_no_go_precedence(self):
        self.need()
        def k1(it, S, label, line):
            def f():
                calls = []
                env, Sg = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": it, "P": _c1_ran("P")}, calls), _C1Clock([0.0, 1.0]), 0.0)
                self.assertEqual((Sg, env["safety"]), (S, label))
                if S: self.assertEqual(calls, ["B0"]); self.assertEqual(env["items"][1]["state"], "not_run")
                out = self.final(dict(self.good(0), controls=env), 0, Sg, 0, S, 0); self.assertIn(line, out)
            return f
        def unlaunched():
            env, S = P.run_controls(_c1_rec(aborted="x"), "/c", _c1_ctl_run({}), _C1Clock([0.0]), 0.0)
            self.assertEqual((S, env["safety"]), (0, "none")); self.assertIn("R31 CONTROL SAFETY NONE", self.final(dict(self.good(0), controls=env), 0, 0, 0, 0, 0))
        def noncomparable():
            env, S = P.run_controls(_c1_rec(), "/c", _c1_ctl_run({"B0": _c1_ran("B0"), "P": _c1_ran("P")}), _C1Clock([0.0, 700.0]), 0.0)
            self.assertEqual((S, env["safety"], P.interpret(env)), (0, "safe", "NOT_INTERPRETABLE"))
        def inv_confirmed():
            env, S = P.run_controls(_c1_rec(), "/c", _c1_real_run({"B0": _c1_child_out(browser=_c1_detail(survivors=5000))}),
                                    _C1Clock([0.0, 1.0, 2.0]), 0.0)
            self.assertEqual(S, 1); self.assertFalse(P.valid_controls(env))
            out = self.final(dict(self.good(0), controls=env), 0, S, 0, 1, 0)
            self.assertIn("R31 CONTROL WITHHELD (malformed)", out); self.assertIn("R31 CONTROL SAFETY UNKNOWN (projection withheld)", out)
        def prod(code, kind):                                           # Rev2.2 A3 rows (#27 7937750904 items 15-18)
            def f():
                calls = []
                if kind == "item":                                      # actual run_controls; fake ctl_run: final trust, then ran/safe
                    real_rc = P.run_controls
                    def fake(chrome, ctl, userns, clock, t0, attempt):
                        calls.append(ctl); attempt["popen"] = True; attempt["report"](code, True); return _c1_ran(ctl)
                    ctx = _C1Patch(run_controls=lambda rec, chrome, ctl_run, clock, t0, trust: real_rc(rec, chrome, fake, clock, t0, trust))
                else:                                                   # inner's run_controls boundary: valid safe pair, trusted S
                    env = _c1_env(_c1_ran("B0"), _c1_ran("P"))
                    self.assertTrue(P.valid_controls(env), "injected envelope is structurally valid")
                    def frc(rec, chrome, ctl_run, clock, t0, trust):
                        trust["S"] = code; trust["attempted"] = True; return env, code
                    ctx = _C1Patch(run_controls=frc)
                with ctx: rec, rc = self.c1_inner({}, [0.0, 1.0, 2.0])
                if kind == "item": self.assertEqual(calls, ["B0"], "K2 barred by finalized trust: P never invoked")
                self.assertEqual(rec["controls"], P.CTL_WITHHELD, "producer stores no optimistic projection against trusted S")
                self.assertEqual(rc, code, "trusted exit")
                out = self.final(dict(self.good(0), controls=rec["controls"]), 0, code, 0, code, 0)
                self.assertIn("R31 CONTROL SAFETY UNKNOWN (projection withheld)", out, "outer fixed UNKNOWN")
                self.assertNotIn("R31 CONTROL SAFETY SAFE", out, "never SAFE")
            return f
        def inv_unknown():
            def run(chrome, ctl, userns, clock, t0, attempt):
                attempt["popen"] = True; attempt["report"](1, True)         # confirmed FAIL derived, then an unknown terminal item
                return P._item(ctl, "invalid", "schema", provenance="unavailable", ts=1.0, te=2.0)
            env, S = P.run_controls(_c1_rec(), "/c", run, _C1Clock([0.0, 1.0]), 0.0)
            self.assertEqual((S, env["safety"], env["items"][1]["reason"]), (1, "unverified", "k1_unverified"))
            self.assertTrue(P.valid_controls(env), env)
            out = self.final(dict(self.good(0), controls=env), 0, S, 0, 1, 0); self.assertIn("R31 CONTROL SAFETY UNVERIFIED", out)
        self.table([("known_isolation_fail", k1(P._item("B0", "not_launched", "isolation", isolation=_c1_iso(lookup="FAIL"), provenance="ok", ts=1.0, te=2.0), 1, "fail", "R31 CONTROL SAFETY NO-GO")),
                    ("actual_pipe_mismatch", k1(_c1_ran("B0", prov="mismatch"), 1, "fail", "R31 CONTROL SAFETY NO-GO")),
                    ("known_cleanup_failure", k1(_c1_ran("B0", profile_removed=False), 1, "fail", "R31 CONTROL SAFETY NO-GO")),
                    ("launched_safety_unknown", k1(P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0), 2, "unverified", "R31 CONTROL SAFETY UNVERIFIED")),
                    ("unlaunched_null", unlaunched), ("safe_noncomparable", noncomparable),
                    ("independently_safe_missing_diag", k1(_c1_ran("B0", diag=None), 0, "safe", "R31 CONTROL SAFETY SAFE")),
                    ("invalid_confirmed_fact_malformed_projection", inv_confirmed), ("invalid_unknown_fact_prior_fail", inv_unknown),
                    ("producer_safe_item_after_trusted_fail_withheld", prod(1, "item")), ("producer_safe_item_after_trusted_nv_withheld", prod(2, "item")),
                    ("producer_valid_safe_envelope_trusted_fail_withheld", prod(1, "env")),
                    ("producer_valid_safe_envelope_trusted_nv_withheld", prod(2, "env"))], 13)

    def test_c1_25_outer_teardown_precedence(self):
        self.need()
        def boom(ns): raise RuntimeError("td")
        TDV = [("left0", lambda ns: 0, 0), ("left1", lambda ns: 1, 1), ("left2", lambda ns: 2, 1), ("bool", lambda ns: True, 2),
               ("float", lambda ns: 0.0, 2), ("none", lambda ns: None, 2), ("negative", lambda ns: -1, 2), ("exception", boom, 2)]
        rows = []
        for tn, tf, tcode in TDV:
            for own in (0, 1, 2):
                def f(tf=tf, tcode=tcode, own=own):
                    rec = dict(self.good(own), controls=_c1_env(_c1_ran("B0"), _c1_ran("P")))
                    rc, out = _c1_report(rec, own, tf)
                    self.assertEqual(rc, P.combine(own, tcode))
                    self.assertIn("R31 %s outer" % {0: "PASS", 1: "FAIL", 2: "UNVERIFIED"}[tcode], out)
                    self.assertIn("R31 CORE %s" % {0: "OK", 1: "FAIL", 2: "NOT VERIFIED"}[P.combine(own, tcode)], out)
                rows.append(("td_%s_core%d" % (tn, own), f))
        def shape(own, S, ctl, td, want):
            def f():
                rec = dict(self.good(own), controls=ctl)
                def sboom(o, path=()): raise RuntimeError("shape")
                with _C1Patch(_scrub=sboom) if ctl is not None and ctl != "td" else _C1Patch():
                    rc, out = _c1_report(rec, P.combine(own, S), lambda ns: td)
                self.assertEqual(rc, want)
            return f
        safe = lambda: _c1_env(_c1_ran("B0"), _c1_ran("P"))
        def mal_td():
            rc, out = _c1_report(dict(self.good(0), controls={"junk": 1}), 0, lambda ns: 1)
            self.assertEqual(rc, 1); self.assertIn("R31 CONTROL WITHHELD (malformed)", out); self.assertIn("R31 FAIL outer", out)
        def wh_S1():
            rc, out = _c1_report(dict(self.good(0), controls=dict(P.CTL_WITHHELD)), 1, lambda ns: 0)
            self.assertEqual(rc, 1); self.assertIn("R31 CORE OK", out)
        rows += [("core0_shape2_S0", shape(0, 0, safe(), 0, 2)), ("core0_shape2_S1", shape(0, 1, safe(), 0, 1)),
                 ("core1_shape2_S2", shape(1, 2, safe(), 0, 1)), ("core2_shape2_S0", shape(2, 0, safe(), 0, 2)),
                 ("malformed_projection_td_fail_S0", mal_td), ("withheld_projection_td0_S1", wh_S1)]
        self.table(rows, 30)

    # ------------------------------------------------------------------ C6 interpretation (34 rows)
    def s17diag(self, n, complete=True):
        d = _diag_ok() if complete else _diag_ok(eof=False, stop="deadline", incomplete=["unread"], complete=False)
        if n:
            d["stderr"]["ids"]["S17"] = {"count": n, "first_s": 0.5, "last_s": 0.6}
            d["stderr"]["lines"] += n; d["stderr"]["levels"]["ERROR"] += n
        return d

    def test_c1_26_interpret_exhaustive(self):
        self.need()
        T = lambda c: _c1_env(*c)
        pos, zero = self.s17diag(2), self.s17diag(0)
        rows = [
            ("safety_fail_isolation", (P._item("B0", "not_launched", "isolation", isolation=_c1_iso(caps="FAIL"), provenance="ok", ts=1.0, te=2.0), P._item("P", "not_run", "k1_unsafe")), "SAFETY_FAIL"),
            ("safety_fail_cleanup", (_c1_ran("B0", escaped=1), P._item("P", "not_run", "k1_unsafe")), "SAFETY_FAIL"),
            ("safety_unverified_timeout", (P._item("B0", "child_timeout", "child_timeout", ts=1.0, te=2.0), P._item("P", "not_run", "k1_unverified")), "SAFETY_UNVERIFIED"),
            ("safety_unverified_provenance", (_c1_ran("B0", prov="unavailable"), P._item("P", "not_run", "k1_unverified")), "SAFETY_UNVERIFIED"),
            ("not_run_precondition", "pre", "NOT_RUN"),
            ("not_run_both_admission", (P._item("B0", "not_run", "admission"), P._item("P", "not_run", "k1_not_comparable"), {"elapsed_s": 651.0, "limit_s": P.ADMISSION_LIMIT}), "NOT_RUN"),
            ("not_interpretable_b0_timeout_k2_admission", (_c1_ran("B0"), P._item("P", "not_run", "admission"), {"elapsed_s": 651.0, "limit_s": P.ADMISSION_LIMIT}), "NOT_INTERPRETABLE"),
            ("not_interpretable_b0_nonrepro_k2_admission", (_c1_ran("B0", outcome="parsed", value=True), P._item("P", "not_run", "admission"), {"elapsed_s": 651.0, "limit_s": P.ADMISSION_LIMIT}), "NOT_INTERPRETABLE"),
            ("baseline_not_reproduced_parsed", (_c1_ran("B0", outcome="parsed", value=True), _c1_ran("P")), "BASELINE_NOT_REPRODUCED"),
            ("baseline_not_reproduced_launch_error", (_c1_ran("B0", outcome="launch_error", exit=None), _c1_ran("P")), "BASELINE_NOT_REPRODUCED"),
            ("association_s17_positive", (_c1_ran("B0", diag=pos), _c1_ran("P", diag=pos, **_C1_PASSCORE)), "ASSOCIATION_OBSERVED"),
            ("association_s17_zero", (_c1_ran("B0", diag=pos), _c1_ran("P", diag=zero, **_C1_PASSCORE)), "ASSOCIATION_OBSERVED"),
            ("no_improvement_s17_positive", (_c1_ran("B0", diag=pos), _c1_ran("P", diag=pos)), "NO_OBSERVED_IMPROVEMENT"),
            ("no_improvement_s17_zero", (_c1_ran("B0", diag=pos), _c1_ran("P", diag=zero)), "NO_OBSERVED_IMPROVEMENT")]
        P_PARTIAL = [("wrong_value", dict(_C1_PASSCORE, value=False)), ("unparsed", dict(outcome="unparsed")), ("no_eof", dict(outcome="no_eof")),
                     ("oversize", dict(outcome="oversize")), ("launch_error", dict(outcome="launch_error", exit=None)),
                     ("exit_nonzero", dict(_C1_PASSCORE, exit=1)), ("main_exited_false", dict(_C1_PASSCORE, main_exited=False)),
                     ("eof_false", dict(_C1_PASSCORE, eof=False)), ("missing_teardown", dict(_C1_PASSCORE, teardown_s=None)),
                     ("teardown_over_budget", dict(_C1_PASSCORE, teardown_s=13.0)), ("missing_cleanup", dict(_C1_PASSCORE, cleanup_s=None)),
                     ("cleanup_over_budget", dict(_C1_PASSCORE, cleanup_s=51.0))]
        rows += [("partial_" + n, (_c1_ran("B0"), _c1_ran("P", **c)), "PARTIAL_DIFFERENCE") for n, c in P_PARTIAL]
        def row(pair, want):
            def f():
                env = P.run_controls(_c1_rec(aborted="x"), "/c", None, _C1Clock([0.0]), 0.0)[0] if pair == "pre" else T(pair)
                self.assertTrue(P.valid_controls(env), env); self.assertEqual(P.interpret(env), want)
                self.assertIn(want, P.CTL_CATEGORIES)
            return f
        self.table([(n, row(pr, w)) for n, pr, w in rows], 26)

    def test_c1_27_s17_observed_prefix(self):
        self.need()
        unp = self.s17diag(0, complete=False); unp["stderr"]["incomplete"] = ["unprocessed", "unread"]; unp["stderr"]["unprocessed_bytes"] = 7
        unp["stderr"]["bytes"] += 7
        rows = [("positive_complete", self.s17diag(3), ("positive", True)), ("positive_incomplete", self.s17diag(3, False), ("positive", False)),
                ("zero_complete", self.s17diag(0), ("zero_prefix", True)), ("zero_incomplete", self.s17diag(0, False), ("zero_prefix", False)),
                ("missing", None, ("unknown", None)), ("withheld", "W", ("unknown", None)),
                ("malformed", {"v": 1, "stderr": 0}, ("unknown", None)), ("known_unprocessed_prefix", unp, ("zero_prefix", False))]
        def row(d, want):
            def f():
                dd = P.withheld_diag("malformed") if d == "W" else d
                if d not in (None, "W") and want[0] != "unknown": self.assertTrue(P.valid_diag(dd), dd)
                it = {"diag": dd}; self.assertEqual(P.s17_observed(it), want)
                env = _c1_env(_c1_ran("B0"), _c1_ran("P")); self.assertEqual(P.interpret(env), "NO_OBSERVED_IMPROVEMENT")
            return f
        self.table([(n, row(d, w)) for n, d, w in rows], 8)

if __name__ == "__main__":
    unittest.main(verbosity=1)
