#!/usr/bin/env bash
# Darts Scorer – read-only check of the staging backup folder (Batch 0 / before Phase B). Issue #10.
#
#   bash sec-backup-check.sh [--expect-seal <64 hex>]
#
# Local files only: no Firebase or network call, and NOTHING is created, changed, moved, re-permissioned or sealed.
# It never prints file contents: only names, modes and SHA-256 hashes. Exit 0 = "BACKUPS OK", anything else = STOP.
# Checks:
#  BK1  ~/stg-backup is a plain folder (not a link), yours, mode 700, not inside a git repository
#  BK2  staging-rules-original.json exists: regular file, yours, 600, a valid rules document
#  BK3  its seal staging-rules-original.json.sha256 ALREADY exists (this script never creates one): regular, yours, 600,
#      exactly one line "<sha256>  staging-rules-original.json", and the hash equals the file's bytes
#      (and equals --expect-seal when given, i.e. the value recorded on issue #10 in Batch 0)
#  BK4  every entry inside, hidden ones (.lock …) and quarantine/ included: no links; folders 700; files 600; all yours
#  BK5  no leftovers of an interrupted run (.partial.*, *.tmp); the lock is not held by a running write
#  BK6  the two failed backups are quarantined (quarantine/staging-data-20261203-184302.json.quarantined-*, …184325…)
#      and NOT in the main folder, where they could be selected
#  BK7  every selectable backup in the main folder (staging-data-*.json, staging-rules-*.json, incident-rules-*.json)
#      is valid JSON (data: an object or null; rules: has a "rules" object); no unexpected names
set -uo pipefail
BK="${STG_BACKUP_DIR:-$HOME/stg-backup}"
ORIG="$BK/staging-rules-original.json"; SEAL="$ORIG.sha256"
QUARANTINED=(staging-data-20261203-184302.json staging-data-20261203-184325.json)
EXPECT=""
case "${1:-}" in
  "") ;;
  --expect-seal) EXPECT="${2:-}"; [[ "$EXPECT" =~ ^[0-9a-f]{64}$ ]] || { echo "STOP: --expect-seal needs a 64-character lower-case hex value" >&2; exit 2; } ;;
  *) sed -n '2,22p' "$0"; exit 2 ;;
esac
FAILS=0
pass(){ echo "PASS $*"; }
fail(){ echo "FAIL $*"; FAILS=$((FAILS+1)); }
me="$(id -u)"
mode(){ stat -c %a -- "$1"; }
own(){ stat -c %u -- "$1"; }

# BK1
if [[ -L "$BK" || ! -d "$BK" ]]; then echo "FAIL BK1 $BK is missing or not a plain folder"; echo "STOP: backup check failed (1 problem)"; exit 1; fi
if [[ "$(own "$BK")" == "$me" && "$(mode "$BK")" == "700" ]]; then pass "BK1 $BK: folder, yours, 700"; else fail "BK1 $BK: owner $(own "$BK") mode $(mode "$BK") (must be yours, 700)"; fi
if git -C "$BK" rev-parse --is-inside-work-tree >/dev/null 2>&1; then fail "BK1 $BK is inside a git repository"; else pass "BK1 not inside a git repository"; fi

# BK2 / BK3
valid(){ python3 -I - "$1" "$2" <<'PY'
import json, sys
kind, path = sys.argv[1], sys.argv[2]
t = open(path, "rb").read().decode("utf-8")
def strip(t):
    out, i, n, q = [], 0, len(t), False
    while i < n:
        c = t[i]
        if q:
            out.append(c)
            if c == "\\" and i + 1 < n: out.append(t[i+1]); i += 2; continue
            if c == '"': q = False
            i += 1; continue
        if c == '"': q = True; out.append(c); i += 1; continue
        if t.startswith("//", i): j = t.find("\n", i); i = n if j < 0 else j; continue
        if t.startswith("/*", i): j = t.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        out.append(c); i += 1
    return "".join(out)
try:
    o = json.loads(strip(t) if kind == "rules" else t)
except Exception:
    sys.exit(1)
if kind == "rules" and not (isinstance(o, dict) and isinstance(o.get("rules"), dict)): sys.exit(1)
if kind == "data" and not (o is None or isinstance(o, dict)): sys.exit(1)
PY
}
if [[ -f "$ORIG" && ! -L "$ORIG" && "$(own "$ORIG")" == "$me" && "$(mode "$ORIG")" == "600" ]] && valid rules "$ORIG" 2>/dev/null; then
  pass "BK2 staging-rules-original.json: regular, yours, 600, valid rules document"
else fail "BK2 staging-rules-original.json missing, not a regular file, not yours/600, or not a valid rules document"; fi
if [[ ! -e "$SEAL" && ! -L "$SEAL" ]]; then
  fail "BK3 seal staging-rules-original.json.sha256 is MISSING (not created here; report on issue #10, do not seal it again without approval)"
elif [[ -L "$SEAL" || ! -f "$SEAL" || "$(own "$SEAL")" != "$me" || "$(mode "$SEAL")" != "600" ]]; then
  fail "BK3 seal is not a regular file, not yours, or not 600"
else
  lines="$(wc -l < "$SEAL")"; content="$(cat -- "$SEAL")"
  if [[ "$lines" != "1" || ! "$content" =~ ^([0-9a-f]{64})\ \ staging-rules-original\.json$ ]]; then
    fail "BK3 seal has an unexpected format (must be one line: <sha256>  staging-rules-original.json)"
  else
    sealed="${BASH_REMATCH[1]}"; actual="$(sha256sum -- "$ORIG" 2>/dev/null | cut -d' ' -f1)"
    if [[ "$sealed" == "$actual" ]]; then pass "BK3 seal matches the original's bytes: $sealed"; else fail "BK3 seal MISMATCH: the original changed since it was sealed (do not use it; report on issue #10)"; fi
    if [[ -n "$EXPECT" ]]; then
      if [[ "$sealed" == "$EXPECT" ]]; then pass "BK3 seal equals the value recorded on issue #10"; else fail "BK3 seal $sealed differs from the recorded $EXPECT"; fi
    fi
  fi
fi

# BK4 / BK5 (hidden entries included: find lists dot-files)
n=0
while IFS= read -r -d '' e; do
  n=$((n+1)); rel="${e#"$BK"/}"
  if [[ -L "$e" ]]; then fail "BK4 $rel is a symbolic link"; continue; fi
  if [[ "$(own "$e")" != "$me" ]]; then fail "BK4 $rel is not yours"; fi
  if [[ -d "$e" ]]; then [[ "$(mode "$e")" == "700" ]] || fail "BK4 folder $rel is $(mode "$e") (must be 700)"
  elif [[ -f "$e" ]]; then [[ "$(mode "$e")" == "600" ]] || fail "BK4 file $rel is $(mode "$e") (must be 600)"
  else fail "BK4 $rel is not a regular file or folder"; fi
  case "$(basename "$e")" in .partial.*|*.tmp) fail "BK5 leftover of an interrupted run: $rel (report it; don't delete it yourself)";; esac
done < <(find "$BK" -mindepth 1 -print0)
pass "BK4 checked $n entries (hidden files and quarantine/ included)"
if [[ -e "$BK/.lock" ]]; then
  if command -v flock >/dev/null 2>&1; then
    if ( exec 9<"$BK/.lock"; flock -n -s 9 ); then pass "BK5 .lock present and not held (no write running)"; else fail "BK5 .lock is held: a staging-rules.sh write is running"; fi
  else pass "BK5 .lock present (flock not installed: holder not checked)"; fi
else pass "BK5 no .lock yet"; fi

# BK6
q="$BK/quarantine"
for b in "${QUARANTINED[@]}"; do
  if [[ -e "$BK/$b" ]]; then fail "BK6 $b is still in the main folder (selectable)"; fi
  found=( "$q/$b".quarantined-* )
  if [[ -d "$q" && -e "${found[0]}" ]]; then pass "BK6 $b quarantined (${#found[@]} file)"; else fail "BK6 $b not found in quarantine/"; fi
done

# BK7
while IFS= read -r -d '' e; do
  b="$(basename "$e")"
  case "$b" in
    staging-rules-original.json|staging-rules-original.json.sha256|.lock|quarantine) continue;;
    staging-data-*.json) valid data "$e" 2>/dev/null && pass "BK7 $b valid" || fail "BK7 $b is not a valid data backup (would be skipped; quarantine it)";;
    staging-rules-*.json|incident-rules-*.json) valid rules "$e" 2>/dev/null && pass "BK7 $b valid" || fail "BK7 $b is not a valid rules file";;
    .partial.*|*.tmp) ;;   # reported in BK5
    *) fail "BK7 unexpected entry in the backup folder: $b";;
  esac
done < <(find "$BK" -mindepth 1 -maxdepth 1 -print0)

if [[ $FAILS -eq 0 ]]; then echo "BACKUPS OK: $BK (nothing was changed)"; exit 0; fi
echo "STOP: backup check failed ($FAILS problem(s)); nothing was changed. Post the FAIL lines on issue #10."; exit 1
