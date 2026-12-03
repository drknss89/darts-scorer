#!/usr/bin/env bash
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
