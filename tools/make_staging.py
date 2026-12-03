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
base = git("rev-parse", os.environ.get("STAGING_BASE") or "HEAD").decode().strip()   # the tested commit whose files this tree holds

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
    banner = ('<!-- STAGING: test banner (pointer-events:none; thin stripe during play so gameplay layout is unchanged).\n'
              '     Shows the Firebase project actually in use and the connection timings the app measures (window.dartsNetStats). -->\n'
              '<style>#stg-banner{position:fixed;left:0;right:0;top:0;z-index:2147483647;pointer-events:none;background:#ffb300;color:#111;font:700 11px/15px system-ui,sans-serif;text-align:center;padding:2px 4px}\n'
              'body.stg-game #stg-banner{height:4px;padding:0;font-size:0;overflow:hidden;background:repeating-linear-gradient(45deg,#ffb300 0 8px,#111 8px 16px)}</style>\n'
              f'<div id="stg-banner" role="note">STAGING · security {base[:7]} · test data only · email off</div>\n'
              '<script>(()=>{const b=document.getElementById("stg-banner"),med=a=>{if(!a||!a.length)return"–";const s=[...a].sort((x,y)=>x-y);return s[Math.floor(s.length/2)]+" ms"};let last="";\n'
              'const tick=()=>{const g=!!document.querySelector("#app .game");document.body.classList.toggle("stg-game",g);\n'
              ' let pid="?";try{pid=firebase.apps.length?firebase.app().options.projectId:"not loaded"}catch(e){}\n'
              ' const n=window.dartsNetStats||{};\n'
              f' const h="STAGING · security {base[:7]} · project <u>"+pid+"</u> · email off<br>board saves "+med(n.save)+" · phone moves "+med(n.move)+" (median of last "+Math.max((n.save||[]).length,(n.move||[]).length)+")";if(h!==last){{last=h;b.innerHTML=h;}}\n'
              ' document.body.style.paddingTop=g?"":b.offsetHeight+"px";};\n'
              'new MutationObserver(tick).observe(document.documentElement,{subtree:true,childList:true});setInterval(tick,2000);tick();})();</script>\n')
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
open(os.path.join(ROOT, "scripts", "staging-rules.sh"), "w").write(r"""#!/usr/bin/env bash
# Staging-only helper for the owner (Cloud Shell). Every action names darts-scorer-staging explicitly and asks you to
# type the project id before anything is written. It cannot target production: the id is fixed below.
#   bash scripts/staging-rules.sh check                 # who am I, which projects, staging hosting channels (read-only)
#   bash scripts/staging-rules.sh backup-data           # staging database -> ~/stg-backup/ (read-only, private)
#   bash scripts/staging-rules.sh publish transitional  # needs ~/stg-backup/staging-rules-original.json first
#   bash scripts/staging-rules.sh publish final
#   bash scripts/staging-rules.sh restore               # puts ~/stg-backup/staging-rules-original.json back
set -euo pipefail
cd "$(dirname "$0")/.."
PROJECT=darts-scorer-staging
BK="$HOME/stg-backup"; ORIG="$BK/staging-rules-original.json"
confirm(){ read -r -p "Type the project id to confirm ($PROJECT): " x; [ "$x" = "$PROJECT" ] || { echo "Cancelled."; exit 1; }; }
pub(){
  local f="$1"; python3 -m json.tool "$f" >/dev/null || { echo "ABORT: $f is not valid JSON"; exit 1; }
  local tmp; tmp="$(mktemp -d)"; printf '{"database":{"rules":"%s"}}\n' "$f" > "$tmp/firebase.json"
  echo "Publishing $(basename "$f") ($(wc -c < "$f") bytes, sha256 $(sha256sum "$f" | cut -c1-12)) to Realtime Database rules of $PROJECT."
  confirm
  firebase deploy --only database --project "$PROJECT" --config "$tmp/firebase.json"
  rm -rf "$tmp"
}
case "${1:-}" in
  check)
    firebase login:list || true
    firebase projects:list | grep -E "Project ID|$PROJECT" || { echo "ABORT: $PROJECT not visible to this account"; exit 1; }
    firebase hosting:channel:list --project "$PROJECT" ;;
  backup-data)
    mkdir -p "$BK"; chmod 700 "$BK"; out="$BK/staging-data-$(date +%Y%m%d-%H%M%S).json"
    firebase database:get / --project "$PROJECT" > "$out"; chmod 600 "$out"
    echo "Saved $out ($(wc -c < "$out") bytes). Private: never upload it." ;;
  publish)
    [ -s "$ORIG" ] || { echo "ABORT: back up the current staging rules first: console -> darts-scorer-staging -> Realtime Database -> Rules -> copy all, then:  nano $ORIG  (paste, save)"; exit 1; }
    python3 -m json.tool "$ORIG" >/dev/null || { echo "ABORT: $ORIG is not valid JSON"; exit 1; }
    case "${2:-}" in transitional|final) pub "$PWD/rules/database.rules.$2.json" ;; *) echo "publish transitional|final"; exit 1 ;; esac ;;
  restore)
    [ -s "$ORIG" ] || { echo "ABORT: $ORIG not found"; exit 1; }
    pub "$ORIG" ;;
  *) sed -n '2,8p' "$0"; exit 1 ;;
esac
""")
os.chmod(os.path.join(ROOT, "scripts", "staging-rules.sh"), 0o755)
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
- Own origin: a **preview channel** (`security-v1`), so the permanent staging site https://darts-scorer-staging.web.app
  (the graphical build) is not changed.
- Own data: the darts-scorer-staging database and accounts; no production project in any served file (checked by
  `scripts/build-staging.sh`). The banner shows the Firebase project actually in use and the measured connection times.
- Shared: the preview and the permanent staging site use the **same staging database**, so rule changes affect both
  (see SECURITY-V1-RELEASE.md §2 for the restore step).

## Owner steps (Cloud Shell), after approval: SECURITY-V1-RELEASE.md §2
```bash
cd ~/darts-scorer && git fetch origin && git checkout staging/security-hardening-v1 && git pull --ff-only
git log -1 --format=%H                         # must equal the staging commit on issue #10
bash scripts/staging-rules.sh check            # identity: account, project list, hosting channels (read-only)
bash scripts/staging-rules.sh backup-data      # private copy of the staging database (read-only)
# console: copy the current staging rules into ~/stg-backup/staging-rules-original.json (nano)
bash scripts/build-staging.sh                  # safety checks + SHA-256 list (compare with issue #10)
firebase hosting:channel:deploy security-v1 --project darts-scorer-staging --expires 14d
bash scripts/staging-rules.sh publish transitional   # phase A
bash scripts/staging-rules.sh publish final          # phase B
bash scripts/staging-rules.sh restore                # end: the original staging rules back
```
''')
print("staging overlay applied on", branch, "from", base)
