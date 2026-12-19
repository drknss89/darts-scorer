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


if __name__ == "__main__":
    unittest.main(verbosity=1)
