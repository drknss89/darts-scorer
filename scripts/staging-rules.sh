#!/usr/bin/env bash
# Darts Scorer – staging-only helper for the owner (Cloud Shell). Copied to scripts/staging-rules.sh on the staging branch.
#
#   bash scripts/staging-rules.sh check                    identity: account, project, database instance, hosting (read-only)
#   bash scripts/staging-rules.sh backup-data              staging database   -> ~/stg-backup/staging-data-<time>.json  (read-only)
#   bash scripts/staging-rules.sh backup-rules             live staging rules -> ~/stg-backup/staging-rules-<time>.json (read-only);
#                                                          the first one is also kept as staging-rules-original.json
#   bash scripts/staging-rules.sh verify-data  <file>      compare a data backup with the live database: structure + hashes only (read-only)
#   bash scripts/staging-rules.sh verify-rules <file>      compare a rules backup with the live rules: hashes only (read-only)
#   bash scripts/staging-rules.sh publish transitional|final   only from a known state (original / transitional / final)
#   bash scripts/staging-rules.sh restore [rules-backup]       default: staging-rules-original.json; read back and confirmed
#
# Safety:
#  * The Firebase project and database instance are fixed below; every Firebase command names both explicitly.
#  * GOOGLE_CLOUD_QUOTA_PROJECT is set to the staging project (Cloud Shell's default credentials have none, which made
#    the CLI fail with HTTP 403). If it is already set to anything else the script stops instead of overriding it.
#  * Every Firebase command's exit code is checked. Downloads go to a hidden temporary file in the backup folder and
#    are only renamed to their final name after the JSON has been validated; failures leave no file behind.
#  * Backups are created with umask 077 (folder 700, files 600), live outside any git repository, and their contents
#    are never printed: only sizes, SHA-256 hashes, the top-level key names and child counts.
#  * Writes (publish/restore) require you to type the project id, check the live rules against your backup first,
#    and read the live rules back afterwards to confirm exactly what is now published.
set -euo pipefail
umask 077

PROJECT="darts-scorer-staging"
INSTANCE="darts-scorer-staging-default-rtdb"
# Tests only: an emulator-only demo- project (never reaches a real project). Ignored unless both conditions hold.
if [[ -n "${STG_TEST_PROJECT:-}" ]]; then
  if [[ "$STG_TEST_PROJECT" == demo-* && -n "${FIREBASE_DATABASE_EMULATOR_HOST:-}" ]]; then
    PROJECT="$STG_TEST_PROJECT"; INSTANCE="$STG_TEST_PROJECT"
  else
    echo "ABORT: STG_TEST_PROJECT is for emulator tests only (demo- project + FIREBASE_DATABASE_EMULATOR_HOST)." >&2; exit 2
  fi
fi
FB="${FIREBASE_BIN:-firebase}"
BK="${STG_BACKUP_DIR:-$HOME/stg-backup}"
ORIG="$BK/staging-rules-original.json"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
PY=(python3 -I)

die(){ echo "ABORT: $*" >&2; exit 1; }
if [[ -n "${GOOGLE_CLOUD_QUOTA_PROJECT:-}" && "$GOOGLE_CLOUD_QUOTA_PROJECT" != "$PROJECT" ]]; then
  die "GOOGLE_CLOUD_QUOTA_PROJECT is set to '$GOOGLE_CLOUD_QUOTA_PROJECT', not '$PROJECT'. Run: unset GOOGLE_CLOUD_QUOTA_PROJECT"
fi
export GOOGLE_CLOUD_QUOTA_PROJECT="$PROJECT"
command -v "$FB" >/dev/null 2>&1 || die "Firebase CLI not found ($FB)"

TMPS=()
cleanup(){ local f; for f in "${TMPS[@]:-}"; do [[ -n "$f" && -e "$f" ]] && rm -rf -- "$f"; done; return 0; }
trap cleanup EXIT
trap 'cleanup; exit 130' INT TERM

backup_dir(){
  mkdir -p -- "$BK"; chmod 700 -- "$BK"
  if git -C "$BK" rev-parse --is-inside-work-tree >/dev/null 2>&1; then die "$BK is inside a git repository; backups must stay outside any repository"; fi
  case "$(cd "$BK" && pwd)/" in "$REPO"/*) die "$BK is inside this repository";; esac
}

# fb_get <path> <outfile>: read-only download with the project + instance named explicitly; exit code checked.
fb_get(){
  local path="$1" out="$2" rc=0
  "$FB" database:get "$path" --project "$PROJECT" --instance "$INSTANCE" --output "$out" </dev/null >/dev/null || rc=$?
  [[ $rc -eq 0 ]] || die "Firebase CLI failed (exit $rc) reading $path from $PROJECT/$INSTANCE. Nothing was saved."
  [[ -s "$out" ]] || die "Firebase CLI returned nothing for $path. Nothing was saved."
}

# summarise <kind> <file>: validates and prints only structure + hashes. kind = data | rules. Exit 1 if invalid.
summarise(){
  "${PY[@]}" - "$1" "$2" <<'PY'
import hashlib, json, re, sys
kind, path = sys.argv[1], sys.argv[2]
raw = open(path, "rb").read()
def strip_comments(t):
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
    text = raw.decode("utf-8")
    obj = json.loads(strip_comments(text) if kind == "rules" else text)
except Exception as e:
    print(f"INVALID: not valid JSON ({type(e).__name__})"); sys.exit(1)
if kind == "rules" and not (isinstance(obj, dict) and isinstance(obj.get("rules"), dict)):
    print("INVALID: not a rules document (no top-level \"rules\" object)"); sys.exit(1)
if kind == "data" and not (obj is None or isinstance(obj, dict)):
    print("INVALID: database root is not an object"); sys.exit(1)
canon = hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()
top = obj if isinstance(obj, dict) else {}
if kind == "rules": top = obj["rules"]
keys = {k: (len(v) if isinstance(v, (dict, list)) else 0) for k, v in sorted(top.items())}
per = {k: hashlib.sha256(json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()[:16] for k, v in sorted(top.items())}
print(json.dumps({"bytes": len(raw), "file_sha256": hashlib.sha256(raw).hexdigest(), "content_sha256": canon,
                  "root": "null" if obj is None else type(obj).__name__, "keys": keys, "key_hashes": per}))
PY
}
field(){ "${PY[@]}" -c 'import json,sys; d=json.loads(sys.argv[1]); v=d[sys.argv[2]]; print(v if isinstance(v,str) else json.dumps(v))' "$1" "$2"; }
show(){ "${PY[@]}" -c '
import json,sys; d=json.loads(sys.argv[1]); b, r, h, k = d["bytes"], d["root"], d["content_sha256"][:16], d["keys"]
print("  size %s bytes · root %s · content sha256 %s…" % (b, r, h))
print("  top-level keys (child count): " + (", ".join("%s (%s)" % (x, n) for x, n in k.items()) or "none"))' "$1"; }

# fetch <kind> <path> [final]: download to a hidden temp file, validate, then atomically rename to <final>.
# Runs in the main shell (never inside $(...)) so the EXIT trap always removes the temp file on any failure.
# Sets FETCHED (summary JSON). Without <final> the temp file is removed straight after validation.
FETCHED=""
fetch(){
  local kind="$1" path="$2" final="${3:-}" tmp sum
  tmp="$(mktemp "$BK/.partial.XXXXXX")"; TMPS+=("$tmp")
  fb_get "$path" "$tmp"
  if ! sum="$(summarise "$kind" "$tmp")"; then die "the download is not a valid $kind backup (${sum#INVALID: }). Nothing was saved."; fi
  if [[ -n "$final" ]]; then
    if [[ -e "$final" ]]; then die "$final already exists"; fi
    chmod 600 -- "$tmp"; mv -n -- "$tmp" "$final"
    if [[ -e "$tmp" || ! -s "$final" ]]; then die "could not move the backup into place"; fi
  else rm -f -- "$tmp"; fi
  FETCHED="$sum"
}
compare(){ # compare <kind> <backup-file> <live-path> -> exit 0 identical, 3 differs
  local kind="$1" file="$2" path="$3" a b
  [[ -f "$file" ]] || die "$file not found"
  a="$(summarise "$kind" "$file")" || die "$file is not a valid $kind backup (${a#INVALID: })"
  fetch "$kind" "$path"; b="$FETCHED"
  echo "Backup:"; show "$a"; echo "Live $PROJECT/$INSTANCE now:"; show "$b"
  if [[ "$(field "$a" content_sha256)" == "$(field "$b" content_sha256)" ]]; then echo "RESULT: IDENTICAL"; return 0; fi
  "${PY[@]}" -c '
import json,sys; a=json.loads(sys.argv[1])["key_hashes"]; b=json.loads(sys.argv[2])["key_hashes"]
for k in sorted(set(a)|set(b)):
    s = "only in backup" if k not in b else "only live" if k not in a else "same" if a[k]==b[k] else "different"
    print(f"  {k}: {s}")' "$a" "$b"
  echo "RESULT: DIFFERENT (values are not shown)"; return 3
}
confirm(){ local x; read -r -p "Type the project id to confirm ($PROJECT): " x || true; [[ "$x" == "$PROJECT" ]] || die "cancelled (project id not typed)"; }
deploy_rules(){ # deploy_rules <rules-file>: publish, then read the live rules back and require an exact match
  local f="$1" tmp cfg rc=0 want
  want="$(summarise rules "$f")" || die "$f is not a valid rules file (${want#INVALID: })"
  echo "About to publish $(basename "$f") (content sha256 $(field "$want" content_sha256 | cut -c1-16)…) to $PROJECT / $INSTANCE."
  confirm
  tmp="$(mktemp -d)"; TMPS+=("$tmp"); cfg="$tmp/firebase.json"
  "${PY[@]}" -c 'import json,sys; json.dump({"database":[{"instance":sys.argv[1],"rules":sys.argv[2]}]}, open(sys.argv[3],"w"))' "$INSTANCE" "$f" "$cfg"
  "$FB" deploy --only database --project "$PROJECT" --config "$cfg" --non-interactive </dev/null || rc=$?
  [[ $rc -eq 0 ]] || die "Firebase CLI deploy failed (exit $rc). Run 'verify-rules' with your backup to see what is live."
  fetch rules /.settings/rules
  [[ "$(field "$want" content_sha256)" == "$(field "$FETCHED" content_sha256)" ]] \
    || die "the live rules do NOT match $(basename "$f") after the deploy. Restore with: bash scripts/staging-rules.sh restore <your rules backup>"
  echo "OK: live rules on $PROJECT now match $(basename "$f") exactly."
}
stamp(){ date -u +%Y%m%d-%H%M%S; }

case "${1:-}" in
  check)
    echo "Project: $PROJECT · instance: $INSTANCE · quota project: $GOOGLE_CLOUD_QUOTA_PROJECT"
    "$FB" login:list </dev/null || die "Firebase CLI login:list failed"
    out="$("$FB" projects:list </dev/null)" || die "Firebase CLI projects:list failed"
    grep -qE -- "(^|[^A-Za-z0-9_-])$PROJECT([^A-Za-z0-9_-]|\$)" <<<"$out" || die "$PROJECT is not visible to this account"
    out="$("$FB" database:instances:list --project "$PROJECT" </dev/null)" || die "Firebase CLI database:instances:list failed"
    grep -qE -- "(^|[^A-Za-z0-9_-])$INSTANCE([^A-Za-z0-9_-]|\$)" <<<"$out" || die "database instance $INSTANCE not found in $PROJECT"
    "$FB" hosting:channel:list --project "$PROJECT" </dev/null || die "Firebase CLI hosting:channel:list failed"
    echo "OK: $PROJECT and $INSTANCE confirmed." ;;
  backup-data)
    backup_dir; f="$BK/staging-data-$(stamp).json"; fetch data / "$f"
    echo "Saved $f (600)"; show "$FETCHED"; echo "Private: never upload, paste or commit it." ;;
  backup-rules)
    backup_dir; f="$BK/staging-rules-$(stamp).json"; fetch rules /.settings/rules "$f"
    echo "Saved $f (600)"; show "$FETCHED"
    if [[ ! -e "$ORIG" ]]; then
      cp -p -- "$f" "$ORIG.tmp" && mv -n -- "$ORIG.tmp" "$ORIG"; chmod 600 -- "$ORIG"
      echo "This is the first rules backup: also kept as $(basename "$ORIG") (the rules to restore at the end; never overwritten)."
    else
      o="$(summarise rules "$ORIG")" || die "$ORIG exists but is not a valid rules file: move it aside (mv \"$ORIG\" \"$ORIG.bad\") and run backup-rules again"
      if [[ "$(field "$o" content_sha256)" == "$(field "$FETCHED" content_sha256)" ]]; then echo "Matches $(basename "$ORIG")."
      else echo "Note: the live rules differ from $(basename "$ORIG") (expected after a publish). $(basename "$ORIG") is kept unchanged."; fi
    fi ;;
  verify-data)
    backup_dir; [[ -n "${2:-}" ]] || die "usage: verify-data <backup file>"; rc=0; compare data "$2" / || rc=$?; exit $rc ;;
  verify-rules)
    backup_dir; [[ -n "${2:-}" ]] || die "usage: verify-rules <backup file>"; rc=0; compare rules "$2" /.settings/rules || rc=$?; exit $rc ;;
  publish)
    backup_dir
    case "${2:-}" in transitional|final) ;; *) die "usage: publish transitional|final";; esac
    [[ -e "$ORIG" ]] || die "no original rules backup yet. Run: bash scripts/staging-rules.sh backup-rules"
    o="$(summarise rules "$ORIG")" || die "$ORIG is not a valid rules file"
    echo "Checking the live rules before changing anything…"
    fetch rules /.settings/rules; live="$(field "$FETCHED" content_sha256)"; known=""
    if [[ "$live" == "$(field "$o" content_sha256)" ]]; then known="the original staging rules ($(basename "$ORIG"))"; fi
    for k in transitional final; do
      t="$(summarise rules "$REPO/rules/database.rules.$k.json")" || die "rules/database.rules.$k.json is invalid"
      if [[ "$live" == "$(field "$t" content_sha256)" ]]; then known="the $k rules from this branch"; fi
    done
    [[ -n "$known" ]] || die "the live rules are neither your original backup nor this branch's transitional/final rules. Stop and report on issue #10; nothing was changed."
    echo "Live now: $known."
    deploy_rules "$REPO/rules/database.rules.$2.json" ;;
  restore)
    backup_dir; r="${2:-$ORIG}"; [[ -f "$r" ]] || die "$r not found (run backup-rules before the first publish)"
    deploy_rules "$(cd "$(dirname "$r")" && pwd)/$(basename "$r")" ;;
  *) sed -n '2,13p' "$0"; exit 1 ;;
esac
