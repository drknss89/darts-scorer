#!/usr/bin/env python3
"""Turn a checkout of security-hardening-v1 into the isolated STAGING candidate (run on a staging branch only).

  git checkout -b staging/security-hardening-v1 <tested commit>
  python3 tools/make_staging.py && git add -A && git commit

What it changes (served files):
  index.html / camera.html  Firebase config -> darts-scorer-staging; email off (MAILER/EMAILJS null);
                            "STAGING" titles, banner and loading label
  manifest.webmanifest      own name / short name / id, so it installs separately from production
  sw.js                     own cache name
  icons                     the owner-approved staging icons (from staging/professional-v2, commit f18edd4)
New, not served: firebase.json (Hosting only, no database section), .firebaserc, scripts/build-staging.sh,
STAGING.md. The script refuses to run on main or on security-hardening-v1 itself.
"""
import json, os, re, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
def git(*a): return subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, check=True).stdout
branch = git("rev-parse", "--abbrev-ref", "HEAD").decode().strip()
if not branch.startswith("staging/"): sys.exit(f"Refusing: run this on a staging/ branch (now on {branch}).")
base = git("rev-parse", "HEAD").decode().strip()

STAGING_CFG = '''const FIREBASE_CONFIG = { /* STAGING: darts-scorer-staging only (public web config) */
  apiKey: "AIzaSyCMNJID6i6ifj1aO7SGrSI_Ne4ium5ryps",
  authDomain: "darts-scorer-staging.firebaseapp.com",
  databaseURL: "https://darts-scorer-staging-default-rtdb.firebaseio.com",
  projectId: "darts-scorer-staging",
  storageBucket: "darts-scorer-staging.firebasestorage.app",
  messagingSenderId: "743665199590",
  appId: "1:743665199590:web:9bb497fc244512ef2d8e27"
};'''
def rw(path, fn):
    p = os.path.join(ROOT, path); s = open(p, encoding="utf-8").read(); t = fn(s)
    open(p, "w", encoding="utf-8").write(t)
def one(s, pat, rep, flags=0):
    t, n = re.subn(pat, rep, s, count=1, flags=flags)
    if n != 1: sys.exit(f"pattern not found: {pat[:60]}")
    return t

def index(s):
    s = one(s, r"const FIREBASE_CONFIG = \{.*?\n\};", lambda m: STAGING_CFG, re.S)
    s = one(s, r"const EMAILJS = \{[^\n]*", lambda m: "const EMAILJS = null; /* STAGING: email disabled */")
    s = one(s, r"const MAILER = \{[^\n]*", lambda m: "const MAILER = null; /* STAGING: production email disabled */")
    s = one(s, r"<title>Darts Scorer</title>", lambda m: "<title>Darts Scorer STAGING</title>")
    banner = ('<!-- STAGING: test banner (pointer-events:none; thin stripe during play so gameplay layout is unchanged) -->\n'
              '<style>#stg-banner{position:fixed;left:0;right:0;top:0;z-index:2147483647;pointer-events:none;background:#ffb300;color:#111;font:700 12px/20px system-ui,sans-serif;text-align:center;letter-spacing:.02em;white-space:nowrap;overflow:hidden}\n'
              'body:not(.stg-game){padding-top:20px}body.stg-game #stg-banner{height:4px;font-size:0;background:repeating-linear-gradient(45deg,#ffb300 0 8px,#111 8px 16px)}</style>\n'
              f'<div id="stg-banner" role="note">STAGING · security hardening {base[:7]} · test data only · email off</div>\n'
              '<script>new MutationObserver(()=>document.body.classList.toggle("stg-game",!!document.querySelector("#app .game"))).observe(document.documentElement,{subtree:true,childList:true});</script>\n')
    s = one(s, r"<body>\n", lambda m: "<body>\n" + banner)
    s = s.replace('<div class="gp-kicker">GAME ON</div>', '<div class="gp-kicker">STAGING</div>')
    return s

def camera(s):
    s = one(s, r"const FIREBASE_CONFIG = \{.*?\n\};", lambda m: STAGING_CFG, re.S)
    return one(s, r"<title>Darts Scorer · Camera</title>", lambda m: "<title>STAGING – Darts Scorer · Camera</title>")

rw("index.html", index)
rw("camera.html", camera)
rw("sw.js", lambda s: one(s, r'const CACHE = "[^"]*";', lambda m: 'const CACHE = "darts-staging-sec-v1"; /* STAGING: separate cache name */'))
man = json.loads(open(os.path.join(ROOT, "manifest.webmanifest")).read())
man.update(name="Darts Scorer STAGING (security)", short_name="Darts STG", id="./?app=darts-staging-security",
           description="STAGING test build of Darts Scorer (security hardening). Test data only.")
open(os.path.join(ROOT, "manifest.webmanifest"), "w").write(json.dumps(man, indent=2) + "\n")
for f in ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png"):
    open(os.path.join(ROOT, f), "wb").write(git("show", f"f18edd496a745c0f35bd238299ad5796e63aa2ac:{f}"))

open(os.path.join(ROOT, ".firebaserc"), "w").write(json.dumps({"projects": {"staging": "darts-scorer-staging"}}, indent=2) + "\n")
open(os.path.join(ROOT, "firebase.json"), "w").write(json.dumps({"hosting": {
    "public": "dist", "predeploy": ["bash scripts/build-staging.sh"], "cleanUrls": False,
    "headers": [
        {"source": "**/*.@(html|js|webmanifest)", "headers": [{"key": "Cache-Control", "value": "no-cache"}]},
        {"source": "**/*.@(png|webp)", "headers": [{"key": "Cache-Control", "value": "public, max-age=3600"}]},
        {"source": "**", "headers": [{"key": "X-Robots-Tag", "value": "noindex, nofollow"}]}]}}, indent=2) + "\n")
os.makedirs(os.path.join(ROOT, "scripts"), exist_ok=True)
open(os.path.join(ROOT, "scripts", "build-staging.sh"), "w").write(r'''#!/usr/bin/env bash
# Builds dist/ for Firebase Hosting from an explicit allowlist (nothing else is published), refusing to build
# unless every served file points at the staging Firebase project only, then prints each file's SHA-256.
set -euo pipefail
cd "$(dirname "$0")/.."
ALLOW=(index.html camera.html sw.js manifest.webmanifest animation-engine.js halveit-anim.js
       killer-skull.webp icon-192.png icon-512.png icon-maskable-512.png apple-touch-icon.png)
for f in index.html camera.html; do
  grep -q 'projectId: "darts-scorer-staging"' "$f" || { echo "ABORT: $f is not on the staging Firebase project"; exit 1; }
done
if grep -nE 'darts-scorer-c9db4|script\.google\.com/macros|service_akr7m1u' "${ALLOW[@]}" 2>/dev/null; then
  echo "ABORT: production endpoint found in an allowlisted file"; exit 1
fi
grep -q 'const MAILER = null;' index.html && grep -q 'const EMAILJS = null;' index.html || { echo "ABORT: email is not disabled"; exit 1; }
rm -rf dist && mkdir dist
for f in "${ALLOW[@]}"; do cp "$f" dist/; done
echo "dist/ ready: ${#ALLOW[@]} files"; (cd dist && sha256sum "${ALLOW[@]}")
''')
os.chmod(os.path.join(ROOT, "scripts", "build-staging.sh"), 0o755)
gi = os.path.join(ROOT, ".gitignore"); g = open(gi).read()
for line in ("dist/", ".firebase/"):
    if line not in g.split("\n"): g += line + "\n"
open(gi, "w").write(g)
open(os.path.join(ROOT, "STAGING.md"), "w").write(f'''# Staging candidate: security hardening V1 (branch `staging/security-hardening-v1`)

Built from tested commit `{base}` by `tools/make_staging.py`. **Never merge this branch into `main`.**
Nothing here is deployed automatically. Deploying staging, publishing staging rules and every production step
need the owner's explicit approval (issue #10). Full plan, device checklist, backup, rollback and the 48-hour
transition plan: `SECURITY-V1-RELEASE.md`.

## What differs from `{base[:7]}`
- `index.html`, `camera.html`: `FIREBASE_CONFIG` = darts-scorer-staging; `MAILER = null`, `EMAILJS = null` (no email).
- Amber "STAGING · security hardening {base[:7]}" banner (thin stripe during play; taps pass through), STAGING titles.
- `manifest.webmanifest`: "Darts Scorer STAGING (security)", own `id` (installs separately). `sw.js`: cache `darts-staging-sec-v1`.
- Icons: the owner-approved staging icons from `staging/professional-v2` (f18edd4).
- Not served: `firebase.json` (Hosting only: no `database` section, so a deploy can never touch rules), `.firebaserc`,
  `scripts/build-staging.sh` (11-file allowlist, safety checks, SHA-256 list), this file.

## Isolation
- Separate origin: deploy to a **preview channel** (`security-v1`), not the live staging site, so the earlier
  staging build at https://darts-scorer-staging.web.app stays as it is.
- Separate data: the darts-scorer-staging database and accounts. No production project in any served file.
- Shared caveat: the preview channel uses the same staging **database** as the earlier staging build. Publishing the
  transitional rules there (step 2) retires the `players` grant for that older staging build too.

## Deploy (Cloud Shell, owner only, after approval)
```bash
cd ~/darts-scorer && git fetch origin && git checkout staging/security-hardening-v1 && git pull --ff-only
git log -1 --format=%H                     # must equal the staging commit reported on issue #10
bash scripts/build-staging.sh              # safety checks + dist/ + SHA-256 list (compare with issue #10)
firebase hosting:channel:deploy security-v1 --project darts-scorer-staging --expires 14d
```
Firebase prints the channel URL (`https://darts-scorer-staging--security-v1-….web.app`). If sign-in says the domain
isn't authorised: Firebase console (darts-scorer-staging) → Authentication → Settings → Authorized domains → add it.

## Staging database rules (owner only, after approval, staging project only)
1. Console → darts-scorer-staging → Realtime Database → Rules → copy the current rules into a private note (rollback).
2. Paste `rules/database.rules.transitional.json` from this branch → Publish. (Final rules later, after the
   transition test; see SECURITY-V1-RELEASE.md.)
''')
print("staging overlay applied on", branch, "from", base)
