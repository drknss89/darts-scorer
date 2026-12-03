#!/usr/bin/env bash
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
