#!/usr/bin/env python3
"""Build dist-sec/ for the isolated SEC Firebase project (darts-scorer-security) from this checkout.

Served files come from an allowlist. index.html and camera.html get the SEC project's public web config (from
sec/firebase-web-config.json), email is switched off (MAILER/EMAILJS null) and pages are marked noindex. The build
refuses if any served file still names the production or staging project, the production mailer, or EmailJS.
Nothing in the repository is modified; only dist-sec/ is written."""
import hashlib, json, os, re, shutil, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
OUT = os.path.join(ROOT, "dist-sec")
PROJECT, NUMBER = "darts-scorer-security", "77242497342"
ALLOW = ["index.html", "camera.html", "sw.js", "manifest.webmanifest", "animation-engine.js", "halveit-anim.js",
         "killer-skull.webp", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png"]
def die(m): sys.exit("ABORT: " + m)
cfg_path = os.path.join(ROOT, "sec", "firebase-web-config.json")
if not os.path.exists(cfg_path): die("sec/firebase-web-config.json is missing (the SEC project's public web config)")
cfg = json.load(open(cfg_path))
need = {"apiKey": r"AIza[0-9A-Za-z_\-]{35}", "authDomain": re.escape(PROJECT) + r"\.firebaseapp\.com",
        "databaseURL": r"https://" + re.escape(PROJECT) + r"(-default-rtdb)?\.(firebaseio\.com|[a-z0-9-]+\.firebasedatabase\.app)",
        "projectId": re.escape(PROJECT), "messagingSenderId": NUMBER, "appId": r"1:" + NUMBER + r":web:[0-9a-f]+"}
for k, pat in need.items():
    if not re.fullmatch(pat, str(cfg.get(k, ""))): die(f"web config field {k} is missing or not for {PROJECT}: {cfg.get(k)!r}")
if "storageBucket" in cfg and not re.fullmatch(re.escape(PROJECT) + r"\.(appspot\.com|firebasestorage\.app)", str(cfg["storageBucket"])):
    die(f"storageBucket is not for {PROJECT}: {cfg['storageBucket']!r}")
# Other fields (measurementId, locationId) are ignored: only the fields above are written into the pages.
CFG = "const FIREBASE_CONFIG = { /* SEC: darts-scorer-security only (public web config) */\n" + \
      ",\n".join(f'  {k}: {json.dumps(cfg[k])}' for k in ["apiKey","authDomain","databaseURL","projectId","storageBucket","messagingSenderId","appId"] if k in cfg) + "\n};"
def one(s, pat, rep, flags=0):
    t, n = re.subn(pat, lambda m: rep, s, count=1, flags=flags)
    if n != 1: die(f"pattern not found: {pat[:60]}")
    return t
shutil.rmtree(OUT, ignore_errors=True); os.makedirs(OUT)
for f in ALLOW: shutil.copy2(os.path.join(ROOT, f), os.path.join(OUT, f))
ROBOTS = '<meta name="robots" content="noindex, nofollow">'
p = os.path.join(OUT, "index.html"); s = open(p, encoding="utf-8").read()
s = one(s, r"const FIREBASE_CONFIG = \{.*?\n\};", CFG, re.S)
s = one(s, r"const EMAILJS = \{[^\n]*", "const EMAILJS = null; /* SEC: email disabled */")
s = one(s, r"const MAILER = \{[^\n]*", "const MAILER = null; /* SEC: production email disabled */")
s = one(s, r"<title>Darts Scorer</title>", "<title>Darts Scorer SEC</title>\n" + ROBOTS)
# SEC banner reduces available game height; match tablet zoom to #app, not full viewport.
s = one(s, r"const W = window\.innerWidth, H = window\.innerHeight;",
        "const W = window.innerWidth, H = app.clientHeight; /* SEC: banner row */")
# Keep dialog height limits synchronized with gameplay zoom.
s = one(s, r'  g\.style\.zoom = z === 1 \? "" : String\(z\);',
        '  g.style.zoom = z === 1 ? "" : String(z);\n  app.style.setProperty("--sec-dialog-zoom", String(z));')
# Keep the environment label outside the dynamically rendered app.
# Reserve a row rather than overlaying gameplay controls.
SEC_BANNER = '<div id="sec-environment-banner">SECURITY</div>'
SEC_STYLE = """<style id="sec-environment-style">
body { --sec-banner-height: 24px; }
#sec-environment-banner {
  height: var(--sec-banner-height); position: sticky;
  top: env(safe-area-inset-top); z-index: 2147483647;
  background: #b91c1c; color: #fff; text-align: center;
  font: 800 13px/24px system-ui, sans-serif; letter-spacing: .12em;
}
#app { height: calc(100% - var(--sec-banner-height)); }
.netbar { top: calc(max(6px, env(safe-area-inset-top)) + var(--sec-banner-height)); }
.ov { top: calc(env(safe-area-inset-top) + var(--sec-banner-height)); }

/* SEC dialog sizing trial */
/* Dialog transforms are independent of gameplay zoom. */
.ov {
  --sec-sheet-scale: 1;
}

@media (min-width:700px) and (min-height:600px) {
  .ov > .sheet:not(.wide):not(.rules) {
    --sec-sheet-scale: 1.1;
  }
}

@media (min-width:700px) and (min-height:900px) {
  .ov > .sheet:not(.wide):not(.rules) {
    --sec-sheet-scale: 1.25;
  }
}

.ov > .sheet,
.ov > .sheet.online-room {
  min-height: 0;
  max-height: calc(
    (100dvh - var(--sec-banner-height)
    - env(safe-area-inset-top) - 32px)
    / var(--sec-sheet-scale, 1)
  );
  overflow-y: auto;
  overscroll-behavior: contain;
}
</style>"""
if "sec-environment-banner" in s: die("duplicate SEC banner")
s = one(s, r"</head>", SEC_STYLE + "\n</head>")
s = one(s, r"<body>", "<body>\n" + SEC_BANNER)
if s.count(SEC_BANNER) != 1: die("SEC banner missing or duplicated")
open(p, "w", encoding="utf-8").write(s)
p = os.path.join(OUT, "camera.html"); s = open(p, encoding="utf-8").read()
s = one(s, r"const FIREBASE_CONFIG = \{.*?\n\};", CFG, re.S)
s = one(s, r"<title>Darts Scorer · Camera</title>", "<title>SEC – Darts Scorer · Camera</title>\n" + ROBOTS)
open(p, "w", encoding="utf-8").write(s)
# SEC app identity: own name, id and red-badged icons, so the installed SEC app is never mistaken for production
man = json.load(open(os.path.join(OUT, "manifest.webmanifest"), encoding="utf-8"))
man.update(name="Darts Scorer SECURITY", short_name="Darts SEC", id="./?app=darts-security",
           description="SECURITY test build of Darts Scorer. Test data only.")
open(os.path.join(OUT, "manifest.webmanifest"), "w", encoding="utf-8").write(json.dumps(man, indent=2) + "\n")
for f in ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png"):
    src = os.path.join(ROOT, "sec", "icons", f)
    if not os.path.exists(src): die(f"sec/icons/{f} is missing")
    shutil.copy2(src, os.path.join(OUT, f))
p = os.path.join(OUT, "sw.js"); s = open(p, encoding="utf-8").read()
s = one(s, r'const CACHE = "[^"]*";', 'const CACHE = "darts-sec-v1"; /* SEC: own cache name */')
open(p, "w", encoding="utf-8").write(s)
# guards over every served file
for f in ALLOW:
    b = open(os.path.join(OUT, f), "rb").read()
    for bad in (b"darts-scorer-c9db4", b"darts-scorer-staging", b"script.google.com/macros", b"service_akr7m1u", b"1060133831533", b"743665199590", b"AIzaSyC8Sr2pECf2HQO8fUOI8vSeaainMrXQUSs"):
        if bad in b: die(f"{f} still contains {bad.decode()}")
for f in ("index.html", "camera.html"):
    s = open(os.path.join(OUT, f), encoding="utf-8").read()
    if s.count(f'projectId: "{PROJECT}"') != 1: die(f"{f}: SEC projectId not present exactly once")
    if s.count(ROBOTS) != 1: die(f"{f}: robots meta not present exactly once")
print(f"dist-sec/ ready for {PROJECT}: {len(ALLOW)} files")
for f in ALLOW: print(hashlib.sha256(open(os.path.join(OUT, f), "rb").read()).hexdigest() + "  " + f)
