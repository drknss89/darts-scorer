#!/usr/bin/env python3
"""Security V1 preview branding (staging/security-hardening-v1 only). Approved on issue #10 (comment 7393178646).

Manifest: name "Darts Scorer SECURITY", short_name "Darts SEC", icon URLs versioned (?v=sec2); id, start_url and scope
unchanged. Service worker: only the cache version name (darts-staging-sec-v1 -> v2) so installed copies drop the old
cached manifest/icons. Page: red environment banner with white text, "SECURITY TESTING · V1 · build <commit>"; the
project id, email-off note and timing diagnostics are kept. Page titles: "Darts Scorer SECURITY" and
"SECURITY – Darts Scorer · Camera" (approved on issue #10 after review).

Icons: start from the owner-approved Precision V3 staging icons (exact bytes from commit f18edd4) and replace only the
yellow STAGING badge with a red SECURITY badge of the same position and size. The dartboard artwork is untouched; the
maskable icon's badge stays where it was (inside the 80% safe-zone circle, checked below).
Run from the repo root on the staging branch:  python3 tools/brand_security_preview.py
"""
import io, math, os, re, subprocess, sys
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = "f18edd496a745c0f35bd238299ad5796e63aa2ac"           # approved staging icons (Precision V3, yellow STAGING)
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
RED, WHITE = (198, 40, 40), (255, 255, 255)                # #C62828 with white text: contrast 5.6:1
FILES = ["icon-192.png", "icon-512.png", "icon-maskable-512.png", "apple-touch-icon.png"]

def badge_box(im):
    px = im.load(); W, H = im.size; xs = []; ys = []
    for y in range(H):
        for x in range(W):
            r, g, b = px[x, y]
            if r > 200 and g > 140 and b < 90: xs.append(x); ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)

def brand(name):
    raw = subprocess.check_output(["git", "-C", ROOT, "show", f"{SRC}:{name}"])
    im = Image.open(io.BytesIO(raw)).convert("RGB"); W, H = im.size
    x0, y0, x1, y1 = badge_box(im)
    bg = im.getpixel((max(0, x0 - 3), (y0 + y1) // 2))
    d = ImageDraw.Draw(im)
    d.rectangle((x0 - 2, y0 - 2, x1 + 2, y1 + 2), fill=bg)          # remove the yellow badge and its soft edge
    h = y1 - y0 + 1; rad = max(3, round(h * 0.22))
    # draw at 4x and scale down for smooth edges
    S = 4; layer = Image.new("RGBA", ((x1 - x0 + 1) * S, h * S), (0, 0, 0, 0)); ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle((0, 0, layer.width - 1, layer.height - 1), radius=rad * S, fill=RED + (255,))
    size = int(h * S * 0.74)
    while True:
        f = ImageFont.truetype(FONT, size); bb = ld.textbbox((0, 0), "SECURITY", font=f)
        if bb[2] - bb[0] <= layer.width * 0.86: break
        size -= 2
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    ld.text(((layer.width - tw) / 2 - bb[0], (layer.height - th) / 2 - bb[1]), "SECURITY", font=f, fill=WHITE + (255,))
    layer = layer.resize((x1 - x0 + 1, h), Image.LANCZOS)
    im.paste(layer, (x0, y0), layer)
    if name == "icon-maskable-512.png":                               # safe zone: circle of radius 0.4 * size
        far = max(math.hypot(x - W / 2, y - H / 2) for x in (x0, x1) for y in (y0, y1)) / W
        assert far <= 0.40, f"badge outside maskable safe zone ({far:.3f})"
        print(f"maskable safe zone: badge corners at {far:.3f} of size (limit 0.400)")
    im.save(os.path.join(ROOT, name), optimize=True)
    print(f"{name}: {W}x{H}, badge {x0},{y0}-{x1},{y1}")

def rw(path, fn):
    p = os.path.join(ROOT, path); t = open(p, encoding="utf-8").read(); u = fn(t)
    open(p, "w", encoding="utf-8").write(u)
def once(t, a, b):
    if b in t and a not in t: return t                                  # already applied
    assert t.count(a) == 1, (a[:60], t.count(a)); return t.replace(a, b)

ICON_V = "sec2"        # new icon URLs: Chrome treats icon URLs as immutable, so changed artwork needs a changed URL
def text_branding():
    import json
    def man(t):
        m = json.loads(t)
        assert m["id"] == "./?app=darts-staging-security" and m["start_url"] == "./" and m["scope"] == "./", "identity must not change"
        m["name"] = "Darts Scorer SECURITY"; m["short_name"] = "Darts SEC"
        m["description"] = "SECURITY TESTING build (V1) of Darts Scorer on the staging project. Test data only."
        for i in m["icons"]: i["src"] = i["src"].split("?")[0] + "?v=" + ICON_V
        return json.dumps(m, indent=2, ensure_ascii=False) + "\n"
    rw("manifest.webmanifest", man)
    # new cache version: the service worker serves the manifest and icons cache-first, so the old ones would stick
    rw("sw.js", lambda t: once(t, 'const CACHE = "darts-staging-sec-v1";', 'const CACHE = "darts-staging-sec-v2";'))
    def page(t):
        t = once(t, '<link rel="apple-touch-icon" href="apple-touch-icon.png">', f'<link rel="apple-touch-icon" href="apple-touch-icon.png?v={ICON_V}">')
        t = once(t, "background:#ffb300;color:#111;font:700 11px/15px", "background:#c62828;color:#fff;font:700 11px/15px")
        t = once(t, "background:repeating-linear-gradient(45deg,#ffb300 0 8px,#111 8px 16px)", "background:repeating-linear-gradient(45deg,#c62828 0 8px,#fff 8px 16px)")
        t = re.sub(r'<div id="stg-banner" role="note">STAGING · security ([0-9a-f]{7}) · test data only · email off</div>',
                   r'<div id="stg-banner" role="note">SECURITY TESTING · V1 · build \1 · test data only · email off</div>', t)
        t = re.sub(r'const h="STAGING · security ([0-9a-f]{7}) · project <u>', r'const h="SECURITY TESTING · V1 · build \1 · project <u>', t)
        assert t.count("SECURITY TESTING · V1 · build ") == 2, "banner text not applied"
        t = once(t, "<title>Darts Scorer STAGING</title>", "<title>Darts Scorer SECURITY</title>")
        return t
    rw("index.html", page)
    rw("camera.html", lambda t: once(t, "<title>STAGING – Darts Scorer · Camera</title>", "<title>SECURITY – Darts Scorer · Camera</title>"))

if __name__ == "__main__":
    if subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--abbrev-ref", "HEAD"]).decode().strip() != "staging/security-hardening-v1":
        sys.exit("Refusing: staging/security-hardening-v1 only")
    for n in FILES: brand(n)
    text_branding()
