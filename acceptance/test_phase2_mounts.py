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

if __name__ == "__main__":
    unittest.main(verbosity=1)
