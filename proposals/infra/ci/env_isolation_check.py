#!/usr/bin/env python3
"""Proposed location: .github/ci/env_isolation_check.py

Checks a built (or downloaded, served) site folder belongs to exactly one non-production environment:
  - index.html and camera.html name that environment's Firebase project exactly once,
  - no served file names another Darts project (id or number), the production API key, the production mailer
    or EmailJS, or another environment's API key,
  - email is disabled (MAILER and EMAILJS are null),
  - pages carry exactly one robots noindex,nofollow meta tag.
Usage: env_isolation_check.py --env stg|sec [--robots meta|header] <folder>     Exit 1 = stop.
"""
import argparse, os, re, sys

ENVS = {
    "prod": {"id": "darts-scorer-c9db4",    "num": "1060133831533", "key": "AIzaSyC8Sr2pECf2HQO8fUOI8vSeaainMrXQUSs"},
    "stg":  {"id": "darts-scorer-staging",  "num": "743665199590",  "key": "AIzaSyCMNJID6i6ifj1aO7SGrSI_Ne4ium5ryps"},
    "sec":  {"id": "darts-scorer-security", "num": "77242497342",   "key": "AIzaSyC5tVclrrU2KTjJLFK6V4KCho8ju_NNiuA"},
}
ALWAYS_FORBIDDEN = ["script.google.com/macros", "service_akr7m1u"]   # production mailer, production EmailJS service
SERVED = ["index.html", "camera.html", "sw.js", "manifest.webmanifest", "animation-engine.js", "halveit-anim.js"]
ROBOTS = '<meta name="robots" content="noindex, nofollow">'

ap = argparse.ArgumentParser(); ap.add_argument("--env", required=True, choices=["stg", "sec"]); ap.add_argument("folder")
ap.add_argument("--robots", choices=["meta", "header"], default="meta",
                help="header = the build has no robots meta (older staging overlay); the deploy job must then verify the X-Robots-Tag header")
a = ap.parse_args()
me = ENVS[a.env]; fails = []
def fail(m): fails.append(m)

texts = {}
for f in SERVED:
    p = os.path.join(a.folder, f)
    if not os.path.isfile(p): fail(f"{f} missing"); continue
    texts[f] = open(p, encoding="utf-8", errors="replace").read()

for name, other in ENVS.items():
    if name == a.env: continue
    for f, t in texts.items():
        for bad in (other["id"], other["num"], other["key"]):
            if bad and bad in t: fail(f"{f} contains {name} identifier {bad[:12]}…")
for f, t in texts.items():
    for bad in ALWAYS_FORBIDDEN:
        if bad in t: fail(f"{f} contains production email endpoint {bad}")

for f in ("index.html", "camera.html"):
    t = texts.get(f, "")
    if t.count(f'projectId: "{me["id"]}"') != 1: fail(f"{f}: projectId {me['id']} not present exactly once")
    if a.robots == "meta" and t.count(ROBOTS) != 1: fail(f"{f}: robots noindex meta not present exactly once")
    m = re.search(r'apiKey:\s*"([^"]+)"', t)
    if not m: fail(f"{f}: no apiKey")
    elif me["key"] and m.group(1) != me["key"]: fail(f"{f}: apiKey is not the {a.env} key")
idx = texts.get("index.html", "")
if not re.search(r"const MAILER = null;", idx): fail("index.html: MAILER is not null")
if not re.search(r"const EMAILJS = null;", idx): fail("index.html: EMAILJS is not null")

if fails:
    print("STOP: isolation check failed for", a.env); [print("  -", x) for x in fails]; sys.exit(1)
print(f"isolation OK: {a.env} ({me['id']}) only; email disabled; noindex; {len(texts)} files checked")
