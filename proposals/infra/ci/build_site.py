#!/usr/bin/env python3
"""Proposed location: .github/ci/build_site.py on main. Run by the trusted STG Hosting workflow in a job with NO
id-token permission and NO cloud credential. The caller branch supplies DATA only (its files at github.sha); no
caller script, package or workflow output is used.

  build_site.py --src caller --out out          -> out/site/<allowlisted files>, out/manifest.txt; prints sha=<hex>

Every check happens here, before any credential exists anywhere in the run:
  * exactly the ALLOW list, each a regular file (no symlink, no directory, no device) directly in the caller root;
  * the resolved path stays inside the caller checkout; size cap per file;
  * the files are copied byte for byte, then hashed; the manifest (sorted "sha256  name" lines) and its own hash are
    produced HERE, so nothing the caller says about hashes, names or tests is trusted.
The Hosting config (headers) is NOT taken from the caller: the trusted workflow uses ci/firebase.stg.json on main.
"""
import argparse, hashlib, os, shutil, stat, sys

ALLOW = ("index.html", "camera.html", "sw.js", "manifest.webmanifest", "animation-engine.js", "halveit-anim.js",
         "killer-skull.webp", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png")
MAX_BYTES = 8 * 1024 * 1024

class Stop(Exception): pass

def build(src, out):
    root = os.path.realpath(src)
    site = os.path.join(out, "site")
    if os.path.exists(out) and os.listdir(out): raise Stop("output directory must be empty")
    os.makedirs(site)
    lines = []
    for name in ALLOW:
        p = os.path.join(root, name)
        try: st = os.lstat(p)
        except FileNotFoundError: raise Stop("missing %s" % name)
        if stat.S_ISLNK(st.st_mode): raise Stop("%s is a symlink" % name)
        if not stat.S_ISREG(st.st_mode): raise Stop("%s is not a regular file" % name)
        if os.path.dirname(os.path.realpath(p)) != root: raise Stop("%s resolves outside the checkout" % name)
        if st.st_size > MAX_BYTES: raise Stop("%s is larger than %d bytes" % (name, MAX_BYTES))
        with open(p, "rb") as f: data = f.read(MAX_BYTES + 1)
        if len(data) != st.st_size: raise Stop("%s changed while reading" % name)
        with open(os.path.join(site, name), "xb") as f: f.write(data)
        lines.append("%s  %s" % (hashlib.sha256(data).hexdigest(), name))
    lines.sort(key=lambda l: l.split("  ", 1)[1])
    text = "\n".join(lines) + "\n"
    with open(os.path.join(out, "manifest.txt"), "w") as f: f.write(text)
    return hashlib.sha256(text.encode()).hexdigest()

def verify(site, manifest, want):
    """Re-check a downloaded build in the deploy job against the hash the trusted build job emitted."""
    text = open(manifest).read()
    if hashlib.sha256(text.encode()).hexdigest() != want: raise Stop("manifest hash differs from the trusted build job's")
    listed = {}
    for l in text.splitlines():
        h, _, n = l.partition("  ")
        if n not in ALLOW or n in listed or len(h) != 64: raise Stop("malformed manifest line")
        listed[n] = h
    if set(listed) != set(ALLOW): raise Stop("manifest does not list exactly the allowlist")
    found = set()
    for r, ds, fs in os.walk(site):
        for d in ds: raise Stop("unexpected directory %s" % d)
        for n in fs:
            p = os.path.join(r, n)
            if os.path.islink(p) or not os.path.isfile(p): raise Stop("%s is not a regular file" % n)
            found.add(n)
    if found != set(ALLOW): raise Stop("site files differ from the allowlist: %s" % sorted(found ^ set(ALLOW)))
    for n, h in listed.items():
        if hashlib.sha256(open(os.path.join(site, n), "rb").read()).hexdigest() != h: raise Stop("%s hash mismatch" % n)

def main(argv=None):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build"); b.add_argument("--src", required=True); b.add_argument("--out", required=True)
    v = sub.add_parser("verify"); v.add_argument("--site", required=True); v.add_argument("--manifest", required=True); v.add_argument("--sha", required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == "build":
            h = build(a.src, a.out); print("sha=" + h)
            o = os.environ.get("GITHUB_OUTPUT")
            if o:
                with open(o, "a") as f: f.write("sha=%s\n" % h)
        else:
            verify(a.site, a.manifest, a.sha); print("build verified: %d files" % len(ALLOW))
        return 0
    except Stop as e:
        print("STOP:", e); return 1

if __name__ == "__main__":
    sys.exit(main())
