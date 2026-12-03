#!/usr/bin/env bash
# Security V1 preview: PREPARE (no deploy). Stops at the first failed check; nothing is pushed or deployed.
set -euo pipefail
APPROVED=3740b23b61111d0247ea5cf28811c95da500605e
BRANCH=staging/security-hardening-v1
stop(){ echo "STOP: $*" >&2; exit 1; }
cd ~/darts-security || stop "~/darts-security not found"
[[ "$(git rev-parse --abbrev-ref HEAD)" == "$BRANCH" ]] || stop "current branch is $(git rev-parse --abbrev-ref HEAD), expected $BRANCH"
[[ -z "$(git status --porcelain)" ]] || { git status --short; stop "working tree is not clean (see above)"; }
git fetch origin "$BRANCH" </dev/null || stop "git fetch failed"
[[ "$(git rev-parse FETCH_HEAD)" == "$APPROVED" ]] || stop "origin/$BRANCH is $(git rev-parse FETCH_HEAD), not the approved $APPROVED"
git merge-base --is-ancestor HEAD "$APPROVED" || stop "local HEAD $(git rev-parse HEAD) is not an ancestor of the approved commit (no fast-forward possible)"
git merge --ff-only "$APPROVED" </dev/null || stop "fast-forward merge failed"
[[ "$(git rev-parse HEAD)" == "$APPROVED" ]] || stop "HEAD is $(git rev-parse HEAD) after the merge"
[[ -z "$(git status --porcelain)" ]] || stop "working tree changed during the merge"
bash scripts/build-staging.sh </dev/null >/dev/null || stop "build-staging.sh failed"
[[ "$(ls dist | wc -l)" == 11 ]] || stop "dist/ does not hold exactly the 11 allowlisted files"
(cd dist && sha256sum -c --quiet -) <<'SUMS' || stop "a built file does not match the approved checksum"
781ab1b76e11d1ecbccccc3063884c9757b6b622c625781cf1ca25f530a81f7c  index.html
55b5a73b0801c46c537d2c7666dd83bcfdbaf75dccdcef335a5e1558b0887b15  camera.html
57dceed3a2f82aef0df5c46b50e3f30b195beb819426f767508e3c8f012f0d8c  sw.js
36dcd79c64346dbe5c7c6267eddec15f24edf5ed8d1456a21d112d609a4f2741  manifest.webmanifest
ff3e8b1fc2c2533fabf8540ad1f7379b90dd1c202a9a2a32afc51c05ac02a0e3  animation-engine.js
3807e241d3ddeb80b6b52b5a6a9af2e908a802821eacd30f063c6984b54cbaf8  halveit-anim.js
0bb496361ed8eb1df29da1293205f93516b367bdba25ff14d7fab44211c26bb4  killer-skull.webp
9441d28cedb45b80c90615da6ab083caf7910ffd82a5aed258f963ec255f005f  icon-192.png
252b7a2823ac4cdf55028f119b84016bb9ecc28a539b35ea20adbb15641db3fd  icon-512.png
52004c9a119879246ccbe1f30380e11025ae106f62c78bba420223924fb986e3  icon-maskable-512.png
2a685f1ec238611a5de5e8cc99ed5705c88c0eaff4aa2fc04bf84f898cfed9c2  apple-touch-icon.png
SUMS
echo "PREPARED: HEAD $APPROVED, dist/ = 11 files, every SHA-256 matches. Nothing deployed."
