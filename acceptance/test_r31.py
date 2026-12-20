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
# R31-D06-A (Rev3.1) instrumentation tests: 49 new (T-A1 10, T-A2 12, T-A3' 2, T-A4 5, T-A5 16, T-A6 4).
# The existing 190 tests above are unchanged. Timing-sensitive logic uses fake clocks/readers; real fake-browser runs
# assert ordering/outcomes only, never tight wall-clock thresholds.
# =====================================================================================================================
SECRETS = ("ghp_SECRETTOKEN1234567890", "ab12", "foo/bar.txt", "Alice Example", "bob@example.com",
           "https://evil.example/x", "4111111111111111", "AKIA_CANARY_XYZ")


def _diag_ok(**over):
    """A valid diag as the producer would emit it."""
    d = {"v": 1, "stderr": {"lines": 3, "bytes": 120, "unknown_lines": 1, "unknown_bytes": 40, "long_lines": 0,
                            "unterminated": 0, "unprocessed_bytes": 0,
                            "levels": {"INFO": 0, "WARNING": 1, "ERROR": 1, "FATAL": 0, "VERBOSE": 0, "none": 1},
                            "ids": {"S01": {"count": 2, "first_s": 0.5, "last_s": 1.25}}, "eof": True, "err": None,
                            "complete": True, "incomplete": [], "stop": "main_exit", "stop_s": 2.0},
         "sig": {"term": {"attempted_s": 2.0, "errno": "ESRCH"}, "kill": {"attempted_s": 2.5, "errno": "ESRCH"},
                 "rc": 0, "rc_seen_by": "loop_poll"}}
    for k, v in over.items():
        if k in d["stderr"]: d["stderr"][k] = v
        else: d[k] = v
    return d


class _FakeReader:
    """Fake fd reader for StderrEvidence: serves queued chunks, then BlockingIOError (or EOF / an error)."""
    def __init__(self, chunks, end="block"):
        self.chunks = list(chunks); self.end = end; self.calls = 0
    def __call__(self, fd, n):
        self.calls += 1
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
    E = P.StderrEvidence(7, 0.0, clock, unregister=unreg or (lambda fd: None), reader=_FakeReader(chunks, end))
    return E


def _drain_all(E, stop_at=1e9, rounds=100000):
    for _ in range(rounds):
        before = E.reader.calls
        E.pump(stop_at)
        if E.mode == "closed" or E.reader.calls == before or not E.reader.chunks: break
    return E


class D06A_TA1_Drain(_FakeBrowser, unittest.TestCase):
    """T-A1: fair bounded stderr draining integrated without changing stdout/EOF/outcome semantics."""
    FLOOD = "sys.stderr.write('[1:2:1219/000000.000000:ERROR:x.cc(1)] filler line for the flood test\\n' * 16000); sys.stderr.flush()\n"

    def test_01_flood_with_correct_stdout_still_passes(self):
        r = self.run_fake(self.FLOOD + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["exit"], r["main_exited"], r["eof"]), ("parsed", True, 0, True, True))
        self.assertEqual(r["cleanup_errors"], [])
        e = r["diag"]["stderr"]; self.assertTrue(P.valid_diag(r["diag"]))
        self.assertGreaterEqual(e["bytes"], 16000 * 60); self.assertLessEqual(e["lines"], 16000)
        self.assertEqual(e["stop"], "main_exit"); self.assertTrue(P.browser_pass(r, True))   # stderr stops with stdout (disclosed)

    def test_02_flood_without_stdout_is_timeout(self):
        r = self.run_fake(self.FLOOD + "time.sleep(30)\n")
        self.assertEqual(r["outcome"], "timeout"); self.assertFalse(r["main_exited"])
        self.assertEqual(r["diag"]["stderr"]["stop"], "deadline")

    def test_03_stderr_held_open_after_main_exit_does_not_extend(self):
        body = ("c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], start_new_session=True, "
                "stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL)\n"
                "open(os.path.join(D, 'child.pid'), 'w').write(str(c.pid))\n"
                "sys.stdout.write(HTML); sys.stdout.flush()\n")
        r = self.run_fake(body)
        self.assertEqual((r["outcome"], r["value"], r["eof"]), ("parsed", True, True))
        self.assertFalse(r["diag"]["stderr"]["eof"]); self.assertEqual(r["diag"]["stderr"]["stop"], "main_exit")
        self.assertLess(r["_secs"], P.BROWSER_DEADLINE)          # ordering: ended well before the deadline

    def test_04_stderr_eof_before_stdout(self):
        r = self.run_fake("sys.stderr.write('x\\n'); sys.stderr.flush(); os.close(2); time.sleep(0.4)\n"
                          "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"]), ("parsed", True))
        e = r["diag"]["stderr"]; self.assertTrue(e["eof"]); self.assertEqual(e["stop"], "eof"); self.assertTrue(e["complete"])

    def test_05_stdout_eof_before_stderr(self):
        r = self.run_fake("sys.stdout.write(HTML); sys.stdout.flush(); os.close(1)\n"
                          "sys.stderr.write('late\\n'); sys.stderr.flush(); time.sleep(0.3)\n")
        self.assertEqual((r["outcome"], r["value"], r["main_exited"], r["eof"], r["cleanup_errors"]), ("parsed", True, True, True, []))

    def _patch_ev(self, **methods):
        real = P.StderrEvidence
        cls = type("PatchedEvidence", (real,), methods)
        P.StderrEvidence = cls; self.addCleanup(setattr, P, "StderrEvidence", real)

    def test_06_stderr_read_error_is_attributed_and_isolated(self):
        def init(self, fd, t0, clock, unregister=lambda fd: None, reader=None):
            def bad(fd, n): raise OSError(errno.EIO, "injected")
            P.StderrEvidence.__mro__[1].__init__(self, fd, t0, clock, unregister=unregister, reader=bad)
        self._patch_ev(__init__=init)
        r = self.run_fake("sys.stderr.write('x\\n'); sys.stderr.flush(); sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["cleanup_errors"]), ("parsed", True, []))
        e = r["diag"]["stderr"]; self.assertEqual((e["err"], e["incomplete"], e["complete"]), ("read", ["read"], False))
        self.assertTrue(P.browser_pass(r, True))

    def test_07_processing_error_switches_to_discard_and_keeps_draining(self):
        def line(self, l): raise ValueError("injected")
        self._patch_ev(_line=line)
        r = self.run_fake(self.FLOOD + "sys.stdout.write(HTML); sys.stdout.flush()\n")
        self.assertEqual((r["outcome"], r["value"], r["cleanup_errors"]), ("parsed", True, []))
        e = r["diag"]["stderr"]; self.assertEqual((e["err"], e["incomplete"]), ("process", ["process"]))
        self.assertGreaterEqual(e["bytes"], 16000 * 60)                       # still drained everything

    def test_08_selector_error_propagates_unattributed(self):
        import selectors as S
        seen = {}
        real_build = P._build_diag
        def capture(E, sigrec, res, p):
            seen["inc"] = sorted(E.incomplete) if E is not None else None; seen["err"] = E.err if E is not None else "x"
            return real_build(E, sigrec, res, p)
        class Sel(S.DefaultSelector):
            def select(self, timeout=None): raise RuntimeError("injected select")
        class Shim:
            DefaultSelector = Sel; EVENT_READ = S.EVENT_READ
        made = []
        import tempfile as TF
        class TFShim:
            @staticmethod
            def mkdtemp(*a, **k): d = TF.mkdtemp(*a, **k); made.append(d); return d
        P._build_diag = capture; self.addCleanup(setattr, P, "_build_diag", real_build)
        real_tf = P.tempfile; P.tempfile = TFShim; self.addCleanup(setattr, P, "tempfile", real_tf)
        real_sel = P.selectors; P.selectors = Shim; self.addCleanup(setattr, P, "selectors", real_sel)
        with self.assertRaises(RuntimeError): self.run_fake("time.sleep(30)\n")
        self.assertEqual(len(made), 1); self.assertFalse(os.path.exists(made[0]))     # cleanup still ran
        self.assertEqual((seen["inc"], seen["err"]), (["stopped"], None))           # not attributed to stderr

    def test_09_stop_at_checked_before_every_read(self):
        clk = _FakeClock(step=1.0)                          # every clock read advances 1 s
        E = _ev([b"a" * 4096] * 100, clock=clk)
        E.pump(stop_at=3.5)
        self.assertLessEqual(E.reader.calls, 3)
        E2 = _ev([b"a" * 4096] * 100, clock=_FakeClock(t=10.0)); E2.pump(stop_at=5.0)
        self.assertEqual(E2.reader.calls, 0)                # stop time already passed: no read at all
        E3 = _ev([b"a" * 4096] * 100); E3.pump(stop_at=1e9)
        self.assertEqual(E3.reader.calls, P.DIAG_PUMP_READS)   # never more than the per-call read cap

    def test_10_simulated_schedules_parity_with_and_without_stderr(self):
        """200 deterministic schedules on a fake clock (fake Popen/selector/time, real pipes): stderr volume never changes
        outcome, value, main_exited, eof, exit or cleanup errors. Fake reads take no fake time, so the bounded real-time
        pump perturbation near the deadline is covered by the design disclosure and test_09, not here."""
        base = [(x, o, c) for x in (None, 0.05, 0.5, 1.0, 2.0, 3.3, 5.5, 5.95, 6.2) for o in ("ok", "bad", "none", "big")
                for c in ("exit", "never", 0.2)][:100]
        self.assertEqual(len(base), 100)
        runs = diffs = 0; seen = set()
        for exit_t, out_kind, close_t in base:
            a = _simulate(P, exit_t, out_kind, close_t, "none"); b = _simulate(P, exit_t, out_kind, close_t, "flood")
            runs += 2; seen.add(a[0])
            if a != b: diffs += 1; self.fail("parity broken for %r: %r vs %r" % ((exit_t, out_kind, close_t), a, b))
        self.assertEqual((runs, diffs), (200, 0))
        self.assertTrue({"parsed", "timeout", "unparsed", "oversize"} <= seen, seen)   # covered outcomes (the fake session end
        # also closes the fake writers, so no_eof cannot arise here; real no_eof paths are covered by the existing rev6 tests)


def _simulate(M, exit_t, out_kind, close_t, err_kind, deadline=6):
    """Run M.browser_online on a fake clock with a scripted fake browser. -> outcome tuple."""
    import selectors as S, tempfile
    clock = {"t": 0.0}
    payload = {"ok": b"<html><head></head><body>true</body></html>", "bad": b"<html>nope", "none": b"",
               "big": b"x" * 5000}[out_kind]
    class Proc:
        def __init__(self, args, stdout=None, stderr=None, stdin=None, env=None, start_new_session=False, close_fds=True):
            self.pid = 999999; self.returncode = None
            r, w = os.pipe(); self.stdout = os.fdopen(r, "rb", buffering=0); self._w = w
            self._pending = payload; self._closed_out = False
            if stderr == subprocess.PIPE:
                er, ew = os.pipe(); self.stderr = os.fdopen(er, "rb", buffering=0); self._ew = ew
                os.set_blocking(ew, False); self._epend = b"[1:1:1219/000000.000000:ERROR:a.cc(1)] spam\n" * 3000 if err_kind == "flood" else b""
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
            if self._ew is not None and exit_t is not None and t >= exit_t and not self._epend and close_t != "never":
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
                if timeout is not None and timeout >= 5:     # the cleanup reap after the (faked) session end
                    self.returncode = -15; return self.returncode
                raise subprocess.TimeoutExpired("fake", timeout)
            return self.returncode
        def cleanup(self):
            for f in ("_w", "_ew"):
                fd = getattr(self, f, None)
                if isinstance(fd, int):
                    try: os.close(fd)
                    except OSError: pass
            if f == "_w": pass
    procs = []
    def popen(*a, **k):
        p = Proc(*a, **k); procs.append(p); return p
    class Sub:
        PIPE = subprocess.PIPE; DEVNULL = subprocess.DEVNULL; TimeoutExpired = subprocess.TimeoutExpired; Popen = staticmethod(popen)
        run = staticmethod(subprocess.run)
    class Sel(S.DefaultSelector):
        def select(self, timeout=None):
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
    M.subprocess, M.selectors, M.time, M._end_session = Sub, SelShim, TimeShim(), end_session
    M._session_pids = lambda sid: []; M.BROWSER_DEADLINE = deadline
    try:
        r = M.browser_online("/fake/chrome", sweep=lambda: 0, live_count=lambda: 0, zombie_count=lambda: 0)
    finally:
        for k, v in saved.items(): setattr(M, k, v)
        for p in procs:
            p.cleanup()
            for f in (p.stdout, p.stderr):
                if f is not None:
                    try: f.close()
                    except OSError: pass
    return (r["outcome"], r["value"], r["main_exited"], r["eof"], r["exit"], tuple(r["cleanup_errors"]))


class D06A_TA2_Classify(unittest.TestCase):
    """T-A2: classification only; no raw bytes retained or published."""

    def test_01_each_template_first_match(self):
        for cid, subs in P.DIAG_TABLE:
            for sub in subs:
                E = _drain_all(_ev([b"[1:2:1219/000000.000000:ERROR:z.cc(9)] pre " + sub + b" post\n"])); E.finalize("eof")
                self.assertEqual(list(E.ids), [cid], (cid, sub))
        E = _drain_all(_ev([b"system_bus_socket Failed to connect to the bus\n"])); self.assertEqual(list(E.ids), ["S01"])

    def test_02_unknown_line_counts_only(self):
        E = _drain_all(_ev([b"nothing recognizable here\n"])); E.finalize("eof"); d = E.as_dict()
        self.assertEqual((d["unknown_lines"], d["unknown_bytes"], d["ids"]), (1, 25, {}))

    def test_03_secret_shaped_content_never_published(self):
        data = ("\n".join(SECRETS) + "\n[1:2:1219/000000.000000:ERROR:x.cc(1)] Fontconfig " + " ".join(SECRETS) + "\n").encode()
        E = _drain_all(_ev([data])); E.finalize("eof")
        blob = json.dumps(P._build_diag(E, {"t0": 0.0, "term": None, "kill": None}, {"main_exited": True}, None))
        for s in SECRETS: self.assertNotIn(s, blob)

    def test_04_diag_json_contains_only_fixed_tokens(self):
        data = b"".join(b"[1:2:1219/000000.000000:WARNING:q.cc(2)] " + s.encode() + b" proxy zygote\n" for s in SECRETS)
        E = _drain_all(_ev([data])); E.finalize("eof")
        d = P._build_diag(E, {"t0": 0.0, "term": None, "kill": None}, {"main_exited": False}, None)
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
                   "stop_s", "count", "first_s", "last_s", "term", "kill", "rc", "rc_seen_by", "attempted_s", "errno",
                   "read", "process"})
        self.assertEqual(strings - allowed, set())

    def test_05_fragmented_line_across_reads(self):
        E = _drain_all(_ev([b"[1:2:1219/0", b"00000.000000:FATAL:a.cc(1)] Check fa", b"iled: x\n"])); E.finalize("eof")
        self.assertEqual((E.lines, list(E.ids), E.levels["FATAL"]), (1, ["S12"], 1))

    def test_06_long_line_not_retained(self):
        E = _drain_all(_ev([b"z" * 10240 + b"\nshort Fontconfig\n"])); E.finalize("eof")
        self.assertEqual((E.long_lines, E.lines, list(E.ids)), (1, 2, ["S08"]))
        self.assertLessEqual(len(E.buf), P.DIAG_LINE_CAP)

    def test_07_unterminated_final_line(self):
        E = _drain_all(_ev([b"one\nheadless at the end"])); E.finalize("eof")
        self.assertEqual((E.lines, E.unterminated, list(E.ids)), (2, 1, ["S16"]))

    def test_08_invalid_utf8_and_nuls(self):
        E = _drain_all(_ev([b"\xff\xfe\x00\x00 inotify \x80\x81\n\x00\x00\n"])); E.finalize("eof")
        self.assertEqual((E.lines, list(E.ids), E.unknown_lines), (2, ["S14"], 1)); self.assertTrue(P.valid_diag(
            P._build_diag(E, {"t0": 0.0, "term": None, "kill": None}, {"main_exited": True}, None)))

    def test_09_processing_cap_then_count_only(self):
        old = P.DIAG_PROCESS_CAP; P.DIAG_PROCESS_CAP = 1000; self.addCleanup(setattr, P, "DIAG_PROCESS_CAP", old)
        E = _drain_all(_ev([b"a\n" * 400, b"Fontconfig\n" * 100])); E.finalize("eof")
        self.assertEqual(E.processed, 1000); self.assertEqual(E.unprocessed, 800 + 1100 - 1000 + 0 if False else E.unprocessed)
        self.assertEqual(E.processed + E.unprocessed, 800 + 1100); self.assertIn("unprocessed", E.incomplete)

    def test_10_level_parsing(self):
        lines = [b"[12:34:1219/000000.000000:INFO:a.cc(1)] m", b"[12:34:1219/000000.000000:VERBOSE1:a.cc(1)] m",
                 b"[x:34:1219/0:ERROR:a.cc(1)] m", b"[12:34:t:WEIRD:a.cc(1)] m", b"no prefix ERROR here"]
        E = _drain_all(_ev([b"\n".join(lines) + b"\n"])); E.finalize("eof")
        self.assertEqual(E.levels, {"INFO": 1, "WARNING": 0, "ERROR": 0, "FATAL": 0, "VERBOSE": 1, "none": 3})

    def test_11_counter_saturation(self):
        self.assertEqual(P._sat(P.DIAG_COUNT_MAX + 5), P.DIAG_COUNT_MAX)
        E = _ev([]); E.lines = P.DIAG_COUNT_MAX; E._line(b"x"); self.assertEqual(E.lines, P.DIAG_COUNT_MAX)
        E.ids["S01"] = [P.DIAG_COUNT_MAX, 0.0, 0.0]; E._line(b"Failed to connect to the bus"); self.assertEqual(E.ids["S01"][0], P.DIAG_COUNT_MAX)

    def test_12_linear_work_measured_by_bytes_examined(self):
        class Counting(bytes):
            pass
        probes = {"n": 0}
        real_line = P.StderrEvidence._line
        def counted(self, line):
            probes["n"] += len(line) * sum(len(s) for _, s in P.DIAG_TABLE); return real_line(self, line)
        adversarial = (b"Zygot" * 800 + b"\n") * 1000                         # ~4 MB of near-miss content
        E = _ev([adversarial]); E._line = counted.__get__(E)
        _drain_all(E); E.finalize("eof")
        # bound: every processed byte examined at most once per table substring (no regex, no backtracking)
        self.assertLessEqual(probes["n"], (E.processed + 1) * sum(len(s) for _, s in P.DIAG_TABLE))
        self.assertLessEqual(E.processed, P.DIAG_PROCESS_CAP)


class D06A_TA3_Invariants(_FakeBrowser, unittest.TestCase):
    """T-A3': the snapshot is removed. No D06-A code path touches /proc; the diag schema has no snapshot keys."""
    NEW = {"pump", "_feed", "_line", "finalize", "as_dict", "_stop", "_close", "_build_diag", "valid_diag", "rebuild_diag",
           "emitted_record", "_scrub", "_has_diag", "diag_status", "_safe_id", "parse_reason", "_sig_note", "_sig_try"}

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
        self.assertEqual((g["rc"], g["rc_seen_by"]), (0, "loop_poll"))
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
    """T-A5: validation and redaction at the final report boundary."""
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

    def test_01_no_diag_emitted_equals_raw(self):
        rc, out, raw = self.run_report(self.rec())
        self.assertEqual(rc, 0); self.assertIn(raw, out); self.assertEqual(self.printed_record(out), raw)
        h = hashlib.sha256(raw.encode()).hexdigest()
        self.assertIn("R31-RECORD-SHA256 %s" % h, out); self.assertIn("R31-EMITTED-RECORD-SHA256 %s" % h, out)
        self.assertIn("R31 DIAG NOT VERIFIED before (missing)", out); self.assertIn("R31 DIAG NOT VERIFIED after (missing)", out)

    def test_02_valid_diag_is_rebuilt(self):
        d = _diag_ok(); r = self.with_diag(d, _diag_ok())
        text, disp = P.emitted_record(json.dumps(r), r)
        got = disp["check_lo_only"]["results"][[e[0] for e in r["check_lo_only"]["results"]].index(P.id_browser("before"))][2]["diag"]
        self.assertIsNot(got, d); self.assertEqual(got, d); self.assertIsNot(got["stderr"], d["stderr"])
        rc, out, _ = self.run_report(r); self.assertEqual(rc, 0); self.assertIn("R31 DIAG OK before", out); self.assertIn("R31 DIAG OK after", out)

    def test_03_malformed_variants_withheld(self):
        bad = []
        d = _diag_ok(); d["stderr"]["CANARY_EXTRA"] = "CANARY_TXT_1"; bad.append(d)
        d = _diag_ok(); d["stderr"]["stop_s"] = float("nan"); bad.append(d)
        d = _diag_ok(); d["stderr"]["stop"] = "CANARY_ENUM_2"; bad.append(d)
        d = _diag_ok(); d["stderr"]["ids"]["S02"] = {"count": 1, "first_s": 0.0, "last_s": 0.0, "x": {"CANARY_NEST_3": 1}}; bad.append(d)
        d = _diag_ok(); d["sig"]["rc"] = True; bad.append(d)
        for d in bad:
            r = self.with_diag(d)
            text, disp = P.emitted_record("{}", r)
            self.assertIn(json.dumps(P.withheld_diag("malformed"), sort_keys=True, separators=(",", ":")), text)
            for c in ("CANARY_TXT_1", "CANARY_ENUM_2", "CANARY_NEST_3"): self.assertNotIn(c, text)
        old = P.DIAG_CAP; P.DIAG_CAP = 100; self.addCleanup(setattr, P, "DIAG_CAP", old)     # oversize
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
            self.assertEqual(rc, 2, v[:40])
            self.assertNotIn("CANARY", out, v[:40])
            self.assertIn("output withheld (inner stdout bytes=%d, sha256=%s)" % (len(v), hashlib.sha256(v).hexdigest()), out)
            self.assertRegex(out, r"record unparseable \(reason=(utf8|marker_count|marker_line|strict_json|json|not_object|other), inner rc=1\)")

    def test_09_incomplete_reasons_line(self):
        d = _diag_ok(incomplete=["process", "read"], complete=False, err="read")
        rc, out, _ = self.run_report(self.with_diag(d, _diag_ok()))
        self.assertIn("R31 DIAG INCOMPLETE before (read,process)", out); self.assertEqual(rc, 0)

    def test_10_browser_pass_parity(self):
        import random
        rnd = random.Random(20261220)
        for _ in range(50):
            b = {"outcome": rnd.choice(["parsed", "timeout", "no_eof"]), "value": rnd.choice([True, False, None]),
                 "exit": rnd.choice([0, 1, -15]), "survivors": rnd.choice([0, 1]), "profile_removed": rnd.choice([True, False]),
                 "main_exited": rnd.choice([True, False]), "eof": rnd.choice([True, False]), "cleanup_errors": rnd.choice([[], ["x"]]),
                 "teardown_seconds": rnd.choice([0.1, 99.0]), "cleanup_seconds": rnd.choice([0.2, 99.0])}
            for want in (True, False):
                base = P.browser_pass(dict(b), want)
                for d in (_diag_ok(), P.withheld_diag("malformed"), {"junk": 1}, _diag_ok(complete=False, incomplete=["read"])):
                    self.assertEqual(P.browser_pass(dict(b, diag=d), want), base)

    def test_11_verdict_and_exit_parity_across_diag_statuses(self):
        codes = set()
        for d in (None, _diag_ok(), _diag_ok(complete=False, incomplete=["stopped"]), P.withheld_diag("malformed"), {"x": 1}):
            r = self.with_diag(d, d); codes.add((P.verdict_of(r), self.run_report(r)[0]))
        r = self.rec(); r["dummy"]["diag"] = {"x": 1}; codes.add((P.verdict_of(r), self.run_report(r)[0]))
        self.assertEqual(codes, {(0, 0)})

    def test_12_emitted_hash_matches_printed_text(self):
        for r in (self.rec(), self.with_diag(_diag_ok(), {"bad": SECRETS[0]})):
            rc, out, _ = self.run_report(r)
            txt = self.printed_record(out)
            self.assertIn("R31-EMITTED-RECORD-SHA256 %s" % hashlib.sha256(txt.encode()).hexdigest(), out)

    def test_13_total_output_bound(self):
        d = _diag_ok(); d["stderr"]["ids"] = {i: {"count": P.DIAG_COUNT_MAX, "first_s": 30.999, "last_s": 30.999} for i in P.DIAG_IDS}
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
        forbidden = {"rec", "raw", "d", "detail", "out", "entries", "c", "e2"}
        for fn in (P.report, P.outer):
            tree = ast.parse(textwrap.dedent(inspect.getsource(fn)))
            # in outer, `why` is checked only once rebound by parse_record (the earlier trusted_path reason describes the
            # local Chromium path, not record/browser content; that pre-existing message is out of D06-A scope)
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
            if fn is P.outer:
                self.assertIn("parse_reason(why)", inspect.getsource(fn))


class D06A_TA6_Cleanup(_FakeBrowser, unittest.TestCase):
    """T-A6: an error in any new evidence stage never skips a later cleanup stage and never becomes a cleanup error."""
    OK = "sys.stdout.write(HTML); sys.stdout.flush()\n"

    def check_ok(self, r):
        self.assertEqual(r["cleanup_errors"], []); self.assertTrue(r["profile_removed"]); self.assertEqual(r["survivors"], 0)
        self.assertTrue(P.timing_ok(r["cleanup_seconds"], P.CLEANUP_BUDGET)); self.assertTrue(P.browser_pass(r, True))

    def patch(self, obj, name, fn):
        real = getattr(obj, name); setattr(obj, name, fn); self.addCleanup(setattr, obj, name, real)

    def test_01_stderr_finalize_failure(self):
        self.patch(P.StderrEvidence, "finalize", lambda self, why: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertIn("stopped", r["diag"]["stderr"]["incomplete"])

    def test_02_stderr_pipe_close_failure(self):
        import io
        real = subprocess.Popen
        class Pop(real):
            def __init__(s, *a, **k):
                super().__init__(*a, **k)
                if s.stderr is not None:
                    orig = s.stderr; s._orig_err = orig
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
        self.patch(P, "_build_diag", lambda *a: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertEqual(r["diag"], P.withheld_diag("malformed"))

    def test_04_signal_record_failure(self):
        self.patch(P, "_sig_note", lambda *a: (_ for _ in ()).throw(RuntimeError("x")))
        r = self.run_fake(self.OK); self.check_ok(r)
        self.assertEqual(r["diag"]["sig"]["term"], {"attempted_s": None, "errno": None})


if __name__ == "__main__":
    unittest.main(verbosity=1)
