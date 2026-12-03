#!/usr/bin/env bash
# Read-only check of the deployed Security V1 staging preview (Cloud Shell). Expected files: staging candidate 3740b23 (base 039f04e, Security V1 branding). Downloads only public files; writes nothing remote.
# Usage: see below (--resolve or an explicit URL; there is deliberately no default URL).
#   X-Robots-Tag: on the LIVE channel (e.g. https://darts-scorer-staging.web.app) the exact configured value
#   "noindex, nofollow" is required. On a PREVIEW channel (host contains "--") Firebase Hosting serves its own
#   "X-Robots-Tag: noindex" instead of the configured value (observed 2026-12-03: identical firebase.json gives
#   "noindex, nofollow" on live, "noindex" on the preview); there the noindex directive is required and the missing
#   nofollow is reported as a NOTE, not a pass.
#   --headers-only: only the header checks (e.g. for the permanent live site, which is a different build). There, the
#   / no-cache rule (added in staging candidate 878b990) is reported as a NOTE, because that older build never had it.
#
# Which URL: never type a preview URL by hand (the random hash is easy to mistranscribe: "baol9ycz" has a lower-case L).
#   bash scripts/verify-preview.sh --resolve [channel] [--headers-only]   resolve via Firebase (scripts/preview-url.sh)
#   bash scripts/verify-preview.sh https://darts-scorer-staging.web.app --headers-only   the permanent (live) site
# An explicit URL must be the permanent site or a darts-scorer-staging preview-channel URL, and must answer HTTP 200
# at / before any check runs; otherwise the script stops (exit 2) instead of reporting dozens of failures.
set -uo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
usage(){ echo "usage: verify-preview.sh --resolve [channel] [--headers-only] | <URL> [--headers-only]" >&2; exit 2; }
testhost(){ [[ "${VERIFY_ALLOW_TEST_HOST:-}" == 1 && "$1" =~ ^http://(127\.0\.0\.1|localhost|[a-z0-9.-]+\.localhost)(:[0-9]+)?$ ]]; }
[[ $# -ge 1 ]] || usage
if [[ "$1" == "--resolve" ]]; then
  shift; CH="security-v1"; if [[ $# -ge 1 && "$1" != --* ]]; then CH="$1"; shift; fi
  RES="$DIR/preview-url.sh"; [[ "${VERIFY_ALLOW_TEST_HOST:-}" == 1 && -n "${PREVIEW_RESOLVER:-}" ]] && RES="$PREVIEW_RESOLVER"
  U="$(bash "$RES" "$CH")" || { echo "STOP: could not resolve the URL of preview channel '$CH' from Firebase (see above)" >&2; exit 2; }
  echo "Resolved preview channel '$CH' via Firebase: $U"
else
  U="$1"; shift
fi
U="${U%/}"; MODE="${1:-}"
[[ -z "$MODE" || "$MODE" == "--headers-only" ]] || usage
if ! testhost "$U" && ! [[ "$U" =~ ^https://darts-scorer-staging(--[a-z0-9][a-z0-9-]{0,62}-[a-z0-9]{4,16})?\.web\.app$ ]]; then
  echo "STOP: '$U' is not the permanent staging site or a darts-scorer-staging preview-channel URL. Use --resolve." >&2; exit 2
fi
pre="$(curl -sS -o /dev/null -w '%{http_code}' "$U/" 2>/dev/null)" || pre="unreachable"
if [[ "$pre" != 200 ]]; then
  [[ "$pre" == 000 || "$pre" == unreachable ]] && pre="no answer (DNS/network/blocked)" || pre="HTTP $pre"
  echo "STOP: $U/ gave $pre. Wrong, mistyped or expired preview URL? Resolve it with: bash scripts/verify-preview.sh --resolve" >&2; exit 2
fi
HOST="${U#*://}"; HOST="${HOST%%/*}"; [[ "$HOST" == *--* ]] && CHAN=preview || CHAN=live; echo "Channel: $CHAN ($HOST)"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT; F=0
pass(){ echo "PASS $*"; }; fail(){ echo "FAIL $*"; F=$((F+1)); }
while read -r sum f; do
  code="$(curl -sS -o "$T/$f" -D "$T/$f.h" -w '%{http_code}' "$U/$f")" || code="curl-error"
  got="$(sha256sum "$T/$f" 2>/dev/null | cut -d' ' -f1)"
  if [[ "$MODE" == "--headers-only" ]]; then [[ "$code" == 200 ]] || fail "$f HTTP $code"; continue; fi
  [[ "$code" == 200 && "$got" == "$sum" ]] && pass "$f sha256 matches staging candidate 3740b23" || fail "$f HTTP $code sha256 ${got:-none} (want $sum)"
done <<'SUMS'
781ab1b76e11d1ecbccccc3063884c9757b6b622c625781cf1ca25f530a81f7c index.html
55b5a73b0801c46c537d2c7666dd83bcfdbaf75dccdcef335a5e1558b0887b15 camera.html
57dceed3a2f82aef0df5c46b50e3f30b195beb819426f767508e3c8f012f0d8c sw.js
36dcd79c64346dbe5c7c6267eddec15f24edf5ed8d1456a21d112d609a4f2741 manifest.webmanifest
ff3e8b1fc2c2533fabf8540ad1f7379b90dd1c202a9a2a32afc51c05ac02a0e3 animation-engine.js
3807e241d3ddeb80b6b52b5a6a9af2e908a802821eacd30f063c6984b54cbaf8 halveit-anim.js
0bb496361ed8eb1df29da1293205f93516b367bdba25ff14d7fab44211c26bb4 killer-skull.webp
9441d28cedb45b80c90615da6ab083caf7910ffd82a5aed258f963ec255f005f icon-192.png
252b7a2823ac4cdf55028f119b84016bb9ecc28a539b35ea20adbb15641db3fd icon-512.png
52004c9a119879246ccbe1f30380e11025ae106f62c78bba420223924fb986e3 icon-maskable-512.png
2a685f1ec238611a5de5e8cc99ed5705c88c0eaff4aa2fc04bf84f898cfed9c2 apple-touch-icon.png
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
ftitle(){ grep -o -m1 '<title>[^<]*</title>' "$T/$1" | head -1; }   # the page's own (first) title; later ones are SVG labels / the camera log
[[ "$(ftitle index.html)" == "<title>Darts Scorer SECURITY</title>" ]] && ! grep -q '<title>Darts Scorer STAGING' "$T/index.html" && pass "index.html title: Darts Scorer SECURITY" || fail "index.html title '$(ftitle index.html)'"
[[ "$(ftitle camera.html)" == "<title>SECURITY – Darts Scorer · Camera</title>" ]] && ! grep -q '<title>STAGING' "$T/camera.html" && pass "camera.html title: SECURITY – Darts Scorer · Camera" || fail "camera.html title '$(ftitle camera.html)'"
[[ "$(grep -c 'SECURITY TESTING · V1 · build 039f04e' "$T/index.html")" == 2 ]] && pass "banner: SECURITY TESTING · V1 · build 039f04e (static and live text)" || fail "banner text"
grep -q 'project <u>"+pid+"</u> · email off<br>board saves "+med(n.save)+" · phone moves "+med(n.move)' "$T/index.html" && pass "banner keeps live project id, email-off and timing diagnostics" || fail "banner diagnostics"
grep -q 'background:#c62828;color:#fff;font:700 11px/15px' "$T/index.html" && grep -q 'repeating-linear-gradient(45deg,#c62828 0 8px,#fff 8px 16px)' "$T/index.html" && pass "banner red with white text (and red/white play stripe)" || fail "banner colours"
grep -q '<link rel="apple-touch-icon" href="apple-touch-icon.png?v=sec2">' "$T/index.html" && pass "apple-touch-icon link versioned ?v=sec2" || fail "apple-touch-icon link"
for f in index.html camera.html; do
  [[ "$(grep -c '<meta name="robots" content="noindex, nofollow">' "$T/$f")" == 1 ]] && pass "$f has the robots noindex, nofollow meta tag" || fail "$f robots meta tag missing or repeated"
done
grep -q 'const CACHE = "darts-staging-sec-v2"' "$T/sw.js" && pass "service worker cache darts-staging-sec-v2 (separate from production/permanent)" || fail "sw.js cache name"
python3 -c 'import json,sys; m=json.load(open(sys.argv[1])); assert m["id"]=="./?app=darts-staging-security" and m["start_url"]=="./" and m["scope"]=="./" and m["display"]=="standalone" and m["name"]=="Darts Scorer SECURITY" and m["short_name"]=="Darts SEC"; assert [i["src"] for i in m["icons"]]==["icon-192.png?v=sec2","icon-512.png?v=sec2","icon-maskable-512.png?v=sec2"] and m["icons"][2].get("purpose")=="maskable"' "$T/manifest.webmanifest" 2>/dev/null && pass "manifest: id/start_url/scope unchanged; name Darts Scorer SECURITY; short_name Darts SEC; icons ?v=sec2 (maskable kept)" || fail "manifest"
for f in icon-192.png icon-512.png icon-maskable-512.png apple-touch-icon.png; do
  code="$(curl -sS -o "$T/v-$f" -w '%{http_code}' "$U/$f?v=sec2")"
  [[ "$code" == 200 ]] && cmp -s "$T/v-$f" "$T/$f" && pass "$f?v=sec2 serves the same verified icon" || fail "$f?v=sec2 HTTP $code or differs"
done
for p in firebase.json .firebaserc STAGING.md scripts/staging-rules.sh scripts/build-staging.sh rules/database.rules.final.json tools/make_staging.py .git/config SECURITY-V1-RELEASE.md tests/package.json; do
  code="$(curl -sS -o "$T/x" -w '%{http_code}' "$U/$p")"
  if [[ "$code" == 404 ]]; then pass "/$p not published (404)"
  elif [[ "$code" == 200 ]] && cmp -s "$T/x" "$T/index.html"; then pass "/$p not published (falls back to index.html)"
  else fail "/$p HTTP $code"; fi
done
echo "RESULT: $F failure(s)"; exit $(( F > 0 ))
