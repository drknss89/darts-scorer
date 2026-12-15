#!/usr/bin/env python3
"""Synthetic mount topologies for phase2_preflight.classify (review 7667900970). python3 -I test_phase2_mounts.py"""
import os, sys, unittest
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import phase2_preflight as P

def m(i, parent, mp, typ="ext4", root="/", opts="rw"):
    return {"id": i, "parent": parent, "root": root, "mp": mp, "opts": opts.split(","), "type": typ}

BASE = [m(1, 0, "/"), m(2, 1, "/proc", "proc"), m(3, 1, "/sys", "sysfs"), m(4, 1, "/dev", "devtmpfs")]

def run(extra, covers=None, visible=None, empty=None):
    ms = BASE + extra
    vis = {x["mp"]: x["id"] for x in ms}               # default: each mount is the top at its mount point
    vis.update(visible or {})
    cov = covers or {}
    return P.classify(ms, vis, cov, empty or {d: True for d in cov})

class Mounts(unittest.TestCase):
    def test_clean(self): self.assertEqual(run([])[2], [])
    def test_lower_id_cover_hides_higher_id_mount(self):     # ids are not chronology: cover id 5 < hidden id 50
        extra = [m(5, 1, "/mnt", "tmpfs"), m(50, 1, "/mnt/data", "ext4")]
        ok, hidden, probs = run(extra, covers={"/mnt": 5}, visible={"/mnt/data": None})
        self.assertEqual((probs, hidden), ([], 1))
    def test_higher_id_cover_hides_lower_id_mount(self):
        extra = [m(9, 1, "/mnt/data", "ext4"), m(90, 1, "/mnt", "tmpfs")]
        self.assertEqual(run(extra, covers={"/mnt": 90}, visible={"/mnt/data": None})[2], [])
    def test_mount_inside_cover_subtree_rejected(self):
        extra = [m(5, 1, "/mnt", "tmpfs"), m(6, 5, "/mnt/x", "ext4")]     # parent = the cover: reachable through it
        self.assertTrue(run(extra, covers={"/mnt": 5})[2])
        self.assertTrue(run(extra, covers={"/mnt": 5}, visible={"/mnt/x": None})[2])   # even if not visible right now
    def test_cover_not_tmpfs_or_not_empty(self):
        self.assertTrue(run([m(5, 1, "/mnt", "ext4")], covers={"/mnt": 5})[2])
        self.assertTrue(run([m(5, 1, "/mnt", "tmpfs")], covers={"/mnt": 5}, empty={"/mnt": False})[2])
    def test_cover_id_must_be_the_visible_tmpfs(self):
        extra = [m(5, 1, "/mnt", "tmpfs"), m(7, 1, "/mnt", "tmpfs")]
        self.assertTrue(run(extra, covers={"/mnt": 6})[2])               # opened mnt_id isn't a tmpfs at /mnt
    def test_unexpected_visible_mount(self):
        self.assertEqual(run([m(5, 1, "/opt/tools", "ext4")])[2], ["ext4 on /opt"])
    def test_writable_boot_hidden_by_cover(self):          # rev 6: hosted image (rw ext4 /boot + vfat /boot/efi)
        extra = [m(30, 1, "/boot", "ext4"), m(31, 30, "/boot/efi", "vfat"), m(90, 1, "/boot", "tmpfs")]
        ok, hidden, probs = run(extra, covers={"/boot": 90}, visible={"/boot": 90, "/boot/efi": None})
        self.assertEqual((probs, hidden), ([], 2))
        self.assertTrue(run([m(30, 1, "/boot", "ext4"), m(31, 30, "/boot/efi", "vfat")])[2])   # no cover: rejected
    def test_old_proc_submounts_rejected(self):          # run 49136262285: binfmt_misc under an over-mounted host /proc
        extra = [m(20, 2, "/proc/sys/fs/binfmt_misc", "autofs"), m(21, 20, "/proc/sys/fs/binfmt_misc", "binfmt_misc"),
                 m(22, 1, "/proc", "proc")]
        probs = run(extra, visible={"/proc": 22, "/proc/sys/fs/binfmt_misc": 22})[2]
        self.assertEqual(sorted(set(probs)), ["ambiguous autofs mount at /proc", "ambiguous binfmt_misc mount at /proc"])
    def test_conda_pkgs_hidden_by_readonly_cover(self):   # rev 11
        extra = [m(40, 1, "/usr/share/miniconda/pkgs", "tmpfs", opts="ro,nosuid,nodev,noexec")]
        ok, hidden, probs = run(extra, covers={"/usr/share/miniconda/pkgs": 40})
        self.assertEqual(probs, [])
        self.assertTrue(run(extra, covers={"/usr/share/miniconda/pkgs": 40}, empty={"/usr/share/miniconda/pkgs": False})[2])
        self.assertIn("/usr/share/miniconda/pkgs", P.HIDE)
    def test_conda_cover_requires_each_readonly_option(self):   # rev 12, F14
        full = ["ro", "nosuid", "nodev", "noexec", "relatime"]
        for missing in ("ro", "nosuid", "nodev", "noexec"):
            opts = ",".join(["rw"] if missing == "ro" else []) + ("," if missing == "ro" else "") + ",".join(o for o in full if o != missing)
            probs = run([m(40, 1, "/usr/share/miniconda/pkgs", "tmpfs", opts=opts)], covers={"/usr/share/miniconda/pkgs": 40})[2]
            self.assertEqual(probs, ["cover /usr/share/miniconda/pkgs lacks %s" % missing], missing)
        self.assertEqual(run([m(40, 1, "/usr/share/miniconda/pkgs", "tmpfs", opts=",".join(full))],
                             covers={"/usr/share/miniconda/pkgs": 40})[2], [])
        self.assertTrue(run([m(40, 1, "/usr/share/miniconda/pkgs", "tmpfs", opts="rw")], covers={"/usr/share/miniconda/pkgs": 40})[2])
        self.assertEqual(run([m(5, 1, "/mnt", "tmpfs", opts="rw")], covers={"/mnt": 5})[2], [])   # other covers unchanged
    def test_bind_mount_rejected(self):
        self.assertTrue(run([m(5, 1, "/etc/hosts", "ext4", root="/some/dir/hosts")])[2])
        self.assertTrue(run([m(5, 1, "/boot", "ext4", root="/x", opts="ro")])[2])
    def test_boot_and_snap_must_be_read_only(self):
        self.assertEqual(run([m(5, 1, "/boot", "ext4", opts="ro"), m(6, 1, "/snap/core/1", "squashfs", opts="ro")])[2], [])
        self.assertTrue(run([m(5, 1, "/boot", "ext4", opts="rw")])[2])
        self.assertTrue(run([m(6, 1, "/snap/core/1", "squashfs", opts="rw")])[2])
    def test_stacked_virtual_ok_stacked_disk_rejected(self):
        self.assertEqual(run([m(5, 4, "/dev/pts", "devpts"), m(6, 4, "/dev/pts", "devpts")], visible={"/dev/pts": 6})[2], [])
        self.assertTrue(run([m(5, 1, "/opt", "ext4"), m(6, 1, "/opt", "ext4")], visible={"/opt": 6})[2])
    def test_unidentifiable_mount_rejected(self):
        self.assertTrue(run([m(5, 1, "/var/lib/x", "ext4")], visible={"/var/lib/x": None})[2])
    def test_fuse_and_network_rejected(self):
        self.assertTrue(run([m(5, 1, "/data", "fuse.rclone")])[2]); self.assertTrue(run([m(5, 1, "/net", "nfs4")])[2])

class Describe(unittest.TestCase):          # rev 9, F13: predeclared strings + integers only, bounded
    REG = 0o100644
    def check(self, line, *absent):
        self.assertRegex(line, P.MATCH_LINE); self.assertLessEqual(len(line), P.MAX_LINE)
        self.assertNotIn("\n", line); self.assertNotIn("\r", line); self.assertNotIn("chain", line)
        for x in absent: self.assertNotIn(x, line)
    def test_known_area_and_class(self):
        line = P.describe("name", "/opt/hostedtoolcache/x/y/.docker", 0o040755, 0, 4096)
        self.check(line, "/x", "y/"); self.assertTrue(line.endswith(
            "area=/opt/hostedtoolcache class=.docker depth=5 type=dir uid=0 size=4096 known=none"))
    def test_known_candidate_id(self):
        self.check(P.describe("name", "/etc/skel/.docker", 0o040755, 0, 4096)); self.assertIn("known=skel-docker",
                   P.describe("name", "/etc/skel/.docker", 0o040755, 0, 4096))
    def test_unlisted_component_never_printed(self):   # /opt/<anything> not predeclared -> area=/opt, never its name
        self.check(P.describe("name", "/opt/acme-secret-tool/.netrc", self.REG, 0, 1), "acme", "secret")
    def test_hostile_newline_and_workflow_command(self):
        p = "/var/tmp/a\n::add-mask::x\n::set-env name=X::y\r\x1b[31m/.netrc"
        self.check(P.describe("name", p, self.REG, 0, 1), "::", "add-mask", "set-env", "\x1b", "/a")
    def test_secret_like_components(self):
        line = P.describe("name", "/home/runner/ghp_AAAABBBBCCCCDDDDEEEE/.credentials-ghp_FFFF", self.REG, 1001, 9)
        self.check(line, "ghp_", "runner"); self.assertIn("area=other class=.credentials* ", line)
    def test_unknown_top_and_socket_name(self):
        line = P.describe("socket", "/weird dir/evil\nname.sock", 0o140777, 0, 0)
        self.check(line, "weird", "evil", "sock "); self.assertIn("area=other class=socket", line)
    def test_non_utf8_path(self):
        self.check(P.describe("name", "/usr/\udcff\udcfe/.netrc", self.REG, 0, 0), "\udcff")
    def test_deep_path_capped(self):
        line = P.describe("name", "/usr/share/" + "d/" * 500 + ".netrc", self.REG, 4294967295, 10 ** 15)
        self.check(line); self.assertIn("depth=32+ ", line); self.assertIn("area=/usr/share ", line)
    def test_area_is_whole_component(self):            # /optx is not /opt; /usr/local-evil is not /usr/local
        self.assertIn("area=other ", P.describe("name", "/optx/.netrc", self.REG, 0, 0))
        self.assertIn("area=/usr ", P.describe("name", "/usr/local-evil/.netrc", self.REG, 0, 0))
    def test_usr_share_subtrees(self):                # rev 10
        d = lambda p: P.describe("name", p, self.REG, 0, 73)
        self.assertIn("area=/usr/share/dotnet/sdk ", d("/usr/share/dotnet/sdk/8.0.1/a/b/c/d/.netrc"))
        line = d("/usr/share/az_12.0.0/lib/python3.12/site-packages/x/y/.netrc"); self.check(line, "12.0.0", "x/y")
        self.assertIn("area=/usr/share/az_* ", line)
        line = d("/usr/share/miniconda/lib/python3.12/site-packages/pkgname/tests/.netrc")
        self.check(line, "pkgname", "tests", "3.12"); self.assertIn("area=/usr/share/miniconda/lib/python3.*/site-packages ", line)
        self.assertIn("area=/usr/share ", d("/usr/share/az_evil/.netrc"))        # pattern needs a version
        self.assertIn("area=/usr/share ", d("/usr/share/gradle-8.1x/.netrc"))
        self.check(d("/usr/share/gradle-8.14.3/lib/.netrc")); self.assertIn("area=/usr/share/gradle-* ", d("/usr/share/gradle-8.14.3/lib/.netrc"))
    def test_refusal_kept(self):          # describing never replaces the refusal: main() still calls fail() afterwards
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "phase2_preflight.py")) as f: src = f.read()
        self.assertLess(src.index("print(describe(kind, pth, st.st_mode"), src.index('if creds: fail("%d credential-named'))
        self.assertNotIn("hashlib", src)

if __name__ == "__main__":
    unittest.main(verbosity=1)
