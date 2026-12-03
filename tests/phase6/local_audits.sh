#!/usr/bin/env bash
# Phase 6 local audits (no Firebase): contrast and layout/accessibility for the branch and for production main.
# Builds offline test pages (Firebase/email off, a T() test hook) and serves them on :8777.
set -euo pipefail
cd "$(dirname "$0")"; OUTD=out/pages; mkdir -p "$OUTD"
build(){ python3 - "$1" "$2" <<'PY'
import re, sys
s = open(sys.argv[1]).read()
s = re.sub(r'const FIREBASE_CONFIG = \{.*?\n\};?', 'const FIREBASE_CONFIG = null;', s, count=1, flags=re.S)
s = re.sub(r'const EMAILJS = \{[^\n]*', 'const EMAILJS = null;', s, count=1)
s = re.sub(r'const MAILER = \{[^\n]*', 'const MAILER = null;', s, count=1)
i = s.rfind('})();\n</script>'); s = s[:i] + 'window.T=(c)=>eval(c);\n' + s[i:]
open(sys.argv[2], 'w').write(s)
PY
}
build ../../index.html "$OUTD/branch.html"
git -C ../.. show "${BASE:-main}":index.html > "$OUTD/main_src.html"; build "$OUTD/main_src.html" "$OUTD/production.html"
for f in animation-engine.js halveit-anim.js killer-skull.webp icon-192.png; do cp "../../$f" "$OUTD/"; done
(cd "$OUTD" && python3 -m http.server 8777 >/dev/null 2>&1) & SRV=$!; trap 'kill $SRV' EXIT; sleep 1
for p in branch production; do python3 contrast_audit.py "http://localhost:8777/$p.html" "$p"; python3 a11y_audit.py "http://localhost:8777/$p.html" "$p"; done
