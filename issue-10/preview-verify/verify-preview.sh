#!/usr/bin/env bash
# Read-only check of the deployed Security V1 staging preview (Cloud Shell). Expected files: staging candidate 295a42f (base 05cace6). Downloads only public files; writes nothing remote.
# Usage: bash verify-preview.sh [URL] [--headers-only]
#   X-Robots-Tag: on the LIVE channel (e.g. https://darts-scorer-staging.web.app) the exact configured value
#   "noindex, nofollow" is required. On a PREVIEW channel (host contains "--") Firebase Hosting serves its own
#   "X-Robots-Tag: noindex" instead of the configured value (observed 2026-12-03: identical firebase.json gives
#   "noindex, nofollow" on live, "noindex" on the preview); there the noindex directive is required and the missing
#   nofollow is reported as a NOTE, not a pass.
#   --headers-only: only the header checks (e.g. for the permanent live site, which is a different build). There, the
#   / no-cache rule (added in staging candidate 295a42f) is reported as a NOTE, because that older build never had it.
set -uo pipefail
U="${1:-https://darts-scorer-staging--security-v1-bao19ycz.web.app}"; U="${U%/}"; MODE="${2:-}"
HOST="${U#*://}"; HOST="${HOST%%/*}"; [[ "$HOST" == *--* ]] && CHAN=preview || CHAN=live; echo "Channel: $CHAN ($HOST)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; F=0
pass(){ echo "PASS $*"; }; fail(){ echo "FAIL $*"; F=$((F+1)); }
while read -r sum f; do
  code="$(curl -sS -o "$T/$f" -D "$T/$f.h" -w '%{http_code}' "$U/$f")" || code="curl-error"
  got="$(sha256sum "$T/$f" 2>/dev/null | cut -d' ' -f1)"
  if [[ "$MODE" == "--headers-only" ]]; then [[ "$code" == 200 ]] || fail "$f HTTP $code"; continue; fi
  [[ "$code" == 200 && "$got" == "$sum" ]] && pass "$f sha256 matches staging candidate 295a42f" || fail "$f HTTP $code sha256 ${got:-none} (want $sum)"
done <<'SUMS'
8a7616933e28ff72cf9a3fc3c05c603c4ead7ad5be48ccba9d50ee307f2bc620 index.html
2feb32dfafac154240fccdfbf4b61cb5f851f4d2b061892f2cd881e762111859 camera.html
65cde6cb01fd93432558d6e3e22720a17d8f67b0cc63d1e2c46d31797086c49d sw.js
98db8681dab79d0ea965b8e3492cf54f085c015d5f25851e3fd6b0a0746bdd61 manifest.webmanifest
ff3e8b1fc2c2533fabf8540ad1f7379b90dd1c202a9a2a32afc51c05ac02a0e3 animation-engine.js
3807e241d3ddeb80b6b52b5a6a9af2e908a802821eacd30f063c6984b54cbaf8 halveit-anim.js
0bb496361ed8eb1df29da1293205f93516b367bdba25ff14d7fab44211c26bb4 killer-skull.webp
e583c176208ab5a37ca3c1b669ae33ef5a8679f2ab4060b90007493bcfaef861 icon-192.png
f119d66838fb90dd7e8a3dc8fbeff175f6be62f0bd5071be1a159cd766a8278f icon-512.png
7b778fdd740d5b67f4018618e32c5abe3139d9e5679bf92fc6b1f1e7806931c2 icon-maskable-512.png
e35fb181e7508564e39bfd4846304f717ec3596bbd76ac5f6a65a56a5ff0cfe3 apple-touch-icon.png
SUMS
code="$(curl -sS -o "$T/root" -w '%{http_code}' "$U/")"; [[ "$code" == 200 ]] && cmp -s "$T/root" "$T/index.html" && pass "/ serves index.html" || fail "/ HTTP $code or differs from index.html"
hdrr(){ tr -d '\r' < "$T/root.h" | grep -i "^$1:" | head -1 | cut -d' ' -f2-; }
curl -sS -o /dev/null -D "$T/root.h" "$U/" || true
if [[ "$(hdrr cache-control)" == "no-cache" ]]; then pass "/ Cache-Control no-cache"
elif [[ "$MODE" == "--headers-only" ]]; then echo "NOTE / Cache-Control '$(hdrr cache-control)': this site's build predates the / no-cache rule (expected for the permanent staging site, which is not changed)"
else fail "/ Cache-Control '$(hdrr cache-control)' (want no-cache)"; fi
[[ "$MODE" == "--headers-only" ]] && echo "(headers-only: file checksums and content checks skipped)"
hdr(){ tr -d '\r' < "$T/$1.h" | grep -i "^$2:" | head -1 | cut -d' ' -f2-; }
for f in index.html camera.html sw.js manifest.webmanifest animation-engine.js halveit-anim.js; do [[ "$(hdr $f cache-control)" == "no-cache" ]] && pass "$f Cache-Control no-cache" || fail "$f Cache-Control '$(hdr $f cache-control)'"; done
for f in icon-192.png icon-512.png killer-skull.webp; do [[ "$(hdr $f cache-control)" == "public, max-age=3600" ]] && pass "$f Cache-Control max-age=3600" || fail "$f Cache-Control '$(hdr $f cache-control)'"; done
robots(){ tr -d '\r' < "$T/$1.h" | grep -i '^x-robots-tag:' | cut -d: -f2- | tr ',' '\n' | sed 's/^ *//;s/ *$//' | tr 'A-Z' 'a-z' | grep -v '^$' | sort -u | paste -sd, -; }
cp "$T/root.h" "$T/root.html.h"
for f in root.html index.html sw.js icon-192.png; do
  r="$(robots $f)"; n="$(tr -d '\r' < "$T/$f.h" | grep -ci '^x-robots-tag:')"
  if [[ "$CHAN" == live ]]; then [[ "$(hdr $f x-robots-tag)" == "noindex, nofollow" && "$n" == 1 ]] && pass "$f X-Robots-Tag exactly 'noindex, nofollow' (live channel)" || fail "$f X-Robots-Tag '$(hdr $f x-robots-tag)' ($n header(s))"
  else
    [[ ",$r," == *,noindex,* ]] && pass "$f X-Robots-Tag has noindex (preview channel; directives: $r)" || fail "$f X-Robots-Tag has no noindex: '$r'"
    [[ ",$r," == *,nofollow,* ]] || echo "NOTE $f nofollow not served on the preview channel (Firebase preview-channel header; firebase.json value is 'noindex, nofollow')"
  fi
done
[[ "$(hdr index.html content-type)" == text/html* ]] && pass "index.html is text/html" || fail "index.html content-type $(hdr index.html content-type)"
[[ "$(hdr sw.js content-type)" == *javascript* ]] && pass "sw.js is JavaScript" || fail "sw.js content-type $(hdr sw.js content-type)"
if [[ "$MODE" == "--headers-only" ]]; then echo "RESULT: $F failure(s) (headers only)"; exit $(( F > 0 )); fi
for f in index.html camera.html; do
  grep -q 'projectId: "darts-scorer-staging"' "$T/$f" && pass "$f uses darts-scorer-staging" || fail "$f staging projectId missing"
  grep -qE 'darts-scorer-c9db4|script\.google\.com/macros|service_akr7m1u' "$T/$f" && fail "$f mentions production/email endpoints" || pass "$f has no production project or email endpoints"
done
grep -q 'const MAILER = null;' "$T/index.html" && grep -q 'const EMAILJS = null;' "$T/index.html" && pass "email disabled (MAILER/EMAILJS null)" || fail "email not disabled"
grep -q 'security 05cace6' "$T/index.html" && pass "banner names security 05cace6" || fail "banner text"
for f in index.html camera.html; do
  [[ "$(grep -c '<meta name="robots" content="noindex, nofollow">' "$T/$f")" == 1 ]] && pass "$f has the robots noindex, nofollow meta tag" || fail "$f robots meta tag missing or repeated"
done
grep -q 'const CACHE = "darts-staging-sec-v1"' "$T/sw.js" && pass "service worker cache darts-staging-sec-v1 (separate from production/permanent)" || fail "sw.js cache name"
python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); assert m["id"]=="./?app=darts-staging-security" and "STAGING" in m["name"]; [open(sys.argv[2]+"/"+i["src"],"rb") for i in m["icons"]]' "$T/manifest.webmanifest" "$T" 2>/dev/null && pass "manifest: own id, STAGING name, every icon present" || fail "manifest"
for p in firebase.json .firebaserc STAGING.md scripts/staging-rules.sh scripts/build-staging.sh rules/database.rules.final.json tools/make_staging.py .git/config SECURITY-V1-RELEASE.md tests/package.json; do
  code="$(curl -sS -o "$T/x" -w '%{http_code}' "$U/$p")"
  if [[ "$code" == 404 ]]; then pass "/$p not published (404)"
  elif [[ "$code" == 200 ]] && cmp -s "$T/x" "$T/index.html"; then pass "/$p not published (falls back to index.html)"
  else fail "/$p HTTP $code"; fi
done
echo "RESULT: $F failure(s)"; exit $(( F > 0 ))
