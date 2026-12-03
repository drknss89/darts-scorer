#!/usr/bin/env bash
# Darts Scorer – staging-only helper for the owner (Cloud Shell). Copied to scripts/staging-rules.sh on the staging branch.
#
#   bash scripts/staging-rules.sh check                    identity: account, project, database instance, hosting (read-only)
#   bash scripts/staging-rules.sh backup-data              staging database   -> ~/stg-backup/staging-data-<time>.json  (read-only)
#   bash scripts/staging-rules.sh backup-rules             live staging rules -> ~/stg-backup/staging-rules-<time>.json (read-only);
#                                                          the first one is kept (and sealed) as staging-rules-original.json
#   bash scripts/staging-rules.sh seal-original            seal an existing staging-rules-original.json (only if it equals the live rules)
#   bash scripts/staging-rules.sh verify-data  <file>      compare a data backup with the live database: structure + hashes only (read-only)
#   bash scripts/staging-rules.sh verify-rules <file>      compare a rules backup with the live rules: hashes only (read-only)
#   bash scripts/staging-rules.sh status                   which rules are live now: original / transitional / final / UNKNOWN (read-only)
#   bash scripts/staging-rules.sh quarantine <file>        move a bad backup to ~/stg-backup/quarantine/ (600, never deleted, never used)
#   bash scripts/staging-rules.sh publish transitional|final [data-backup]
#        needs: sealed original rules backup; a data backup IDENTICAL to the live database now; live rules in a known state
#   bash scripts/staging-rules.sh rollback [data-backup]   NORMAL PHASE B ROLLBACK: final -> transitional, nothing else.
#        Same checks as publish; only runs when the final rules are live; read back and required to equal the pinned
#        transitional checksum (release/rules-content.sha256). This is the intended state after Phase B.
#   bash scripts/staging-rules.sh restore original         back to the ORIGINAL pre-Security-V1 rules (end of the staging programme,
#                                                          separate approval); only from transitional/final; read back and confirmed
#   bash scripts/staging-rules.sh emergency-restore        original rules back from ANY live state (e.g. a failed read-back after a
#                                                          publish); snapshots the unknown live rules first; typed confirmation phrase
#
# Safety:
#  * The Firebase project and database instance are fixed below; every Firebase command names both explicitly.
#  * GOOGLE_CLOUD_QUOTA_PROJECT is set to the staging project (Cloud Shell's default credentials have none, which made
#    the CLI fail with HTTP 403). If it is already set to anything else the script stops instead of overriding it.
#  * Every Firebase command's exit code is checked. Backup downloads go to a hidden temporary file in the backup folder
#    and are only renamed to their final name after the JSON has been validated; failures leave no file behind.
#  * Backups are created with umask 077 (folder 700, files 600), live outside any git repository, and their contents
#    are never printed: only sizes, SHA-256 hashes, the top-level key names and child counts.
#  * Writes (publish/rollback/restore/emergency-restore) hold a lock (one run at a time), check the sealed original rules backup
#    and the live state, ask for a typed confirmation, check everything AGAIN straight after the confirmation (the
#    pause before typing is the longest gap), deploy, then read the live rules back and require an exact match.
#  * Read-only commands (status, verify-data, verify-rules) never create, change or chmod anything in ~/stg-backup:
#    their temporary downloads go to a private folder under $TMPDIR (700) that is removed on exit.
#  * The transitional and final rules files must match the content checksums pinned in release/rules-content.sha256.
#  * Only backups made by this tool qualify for recovery: regular files (not links) in ~/stg-backup itself, owned by
#    you, mode 600, valid; the original rules must also match their .sha256 seal. Quarantined files never qualify.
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
PIN="$REPO/release/rules-content.sha256"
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

# backup_dir_ro: read-only check of the backup folder (never creates or chmods it). A missing folder is fine here.
backup_dir_ro(){
  [[ -e "$BK" || -L "$BK" ]] || return 0
  [[ -d "$BK" && ! -L "$BK" ]] || die "$BK is not a plain folder"
  [[ "$(stat -c %u -- "$BK")" == "$(id -u)" && "$(stat -c %a -- "$BK")" == "700" ]] || die "$BK must be yours and mode 700 (run: bash scripts/sec-backup-check.sh)"
  if git -C "$BK" rev-parse --is-inside-work-tree >/dev/null 2>&1; then die "$BK is inside a git repository; backups must stay outside any repository"; fi
}
RO_TMP=""
ro_tmp(){ # private temp folder outside the backup folder, for read-only downloads
  if [[ -z "$RO_TMP" ]]; then RO_TMP="$(mktemp -d "${TMPDIR:-/tmp}/stg-ro.XXXXXX")"; chmod 700 -- "$RO_TMP"; TMPS+=("$RO_TMP"); fi
}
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
  if [[ -n "$final" ]]; then tmp="$(mktemp "$BK/.partial.XXXXXX")"; else ro_tmp; tmp="$(mktemp "$RO_TMP/.partial.XXXXXX")"; fi
  TMPS+=("$tmp")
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
stamp(){ date -u +%Y%m%d-%H%M%S; }

# ---- which files may be used for recovery
# safe_file <path>: a regular file (not a link) directly inside the backup folder, owned by this user, mode 600.
safe_file(){
  local f="$1" d
  [[ -f "$f" && ! -L "$f" ]] || return 1
  d="$(cd "$(dirname "$f")" && pwd -P)"; [[ "$d" == "$(cd "$BK" && pwd -P)" ]] || return 1
  [[ "$(stat -c %u -- "$f")" == "$(id -u)" && "$(stat -c %a -- "$f")" == "600" ]] || return 1
}
SEAL_SUFFIX=".sha256"
seal(){ # seal <file>: record its exact bytes (file sha256) next to it, 600
  local f="$1" sum; sum="$(summarise rules "$f")" || die "cannot seal an invalid rules file"
  printf '%s  %s\n' "$(field "$sum" file_sha256)" "$(basename "$f")" > "$f$SEAL_SUFFIX.tmp"; chmod 600 -- "$f$SEAL_SUFFIX.tmp"
  mv -f -- "$f$SEAL_SUFFIX.tmp" "$f$SEAL_SUFFIX"
}
ORIG_SUM=""
original_ok(){ # the original rules backup must be a safe, valid file whose bytes still match its seal
  [[ -e "$ORIG" ]] || die "no original rules backup yet. Run: bash scripts/staging-rules.sh backup-rules"
  safe_file "$ORIG" || die "$(basename "$ORIG") is not a safe backup file (must be a regular file in $BK, yours, mode 600)"
  [[ -f "$ORIG$SEAL_SUFFIX" ]] || die "$(basename "$ORIG") is not sealed yet. Run: bash scripts/staging-rules.sh seal-original (it checks it equals the live rules)"
  ORIG_SUM="$(summarise rules "$ORIG")" || die "$(basename "$ORIG") is not a valid rules file"
  [[ "$(cut -d' ' -f1 < "$ORIG$SEAL_SUFFIX")" == "$(field "$ORIG_SUM" file_sha256)" ]] \
    || die "$(basename "$ORIG") has changed since it was sealed (bytes differ from $(basename "$ORIG")$SEAL_SUFFIX). Do not use it; report on issue #10."
}
# rules_file <transitional|final>: the branch's rules file, which must match its pinned content checksum. Sets RULES_SUM.
RULES_SUM=""
rules_file(){
  local k="$1" f="$REPO/rules/database.rules.$1.json" pin
  [[ -f "$PIN" ]] || die "release/rules-content.sha256 is missing"
  pin="$(awk -v k="$k" 'NF==2 && $2==k {print $1}' "$PIN")"
  [[ "$pin" =~ ^[0-9a-f]{64}$ ]] || die "no pinned checksum for the $k rules in release/rules-content.sha256"
  RULES_SUM="$(summarise rules "$f")" || die "rules/database.rules.$k.json is invalid"
  [[ "$(field "$RULES_SUM" content_sha256)" == "$pin" ]] || die "rules/database.rules.$k.json does not match its pinned checksum (release/rules-content.sha256). Nothing was changed."
}
# live_state: reads the live rules (read-only) -> LIVE_STATE = original | transitional | final | unknown
LIVE_STATE=""; LIVE_SUM=""
live_state(){
  local live k t
  fetch rules /.settings/rules; LIVE_SUM="$FETCHED"; live="$(field "$FETCHED" content_sha256)"; LIVE_STATE="unknown"
  if [[ -n "$ORIG_SUM" && "$live" == "$(field "$ORIG_SUM" content_sha256)" ]]; then LIVE_STATE="original"; fi
  for k in transitional final; do
    rules_file "$k"
    if [[ "$live" == "$(field "$RULES_SUM" content_sha256)" ]]; then LIVE_STATE="$k"; fi
  done
  return 0
}
# data_gate [file]: a valid data backup that is IDENTICAL to the live database right now (default: newest usable one)
data_gate(){
  local f="${1:-}" c rc=0
  if [[ -z "$f" ]]; then
    for c in $(ls -1t "$BK"/staging-data-*.json 2>/dev/null || true); do
      if safe_file "$c" && summarise data "$c" >/dev/null; then f="$c"; break; fi
      echo "  skipping $(basename "$c") (not a usable backup; quarantine it)"
    done
    [[ -n "$f" ]] || die "no usable database backup. Run: bash scripts/staging-rules.sh backup-data"
  fi
  safe_file "$f" || die "$(basename "$f") is not a safe backup file (must be a regular file in $BK, yours, mode 600)"
  echo "Database backup check: $(basename "$f") against the live database…"
  compare data "$f" / || rc=$?
  [[ $rc -eq 0 ]] || die "the live database has changed since $(basename "$f"). Take a fresh one (backup-data) and run this again. Nothing was changed."
}
LOCKED=""
lock(){ # one write at a time (a second terminal or a double-tap can't publish/restore concurrently)
  exec 9>"$BK/.lock"; chmod 600 -- "$BK/.lock"
  if command -v flock >/dev/null 2>&1; then flock -n 9 || die "another staging-rules.sh write is running; wait for it to finish"; fi
  LOCKED=1
}
EMERGENCY_HINT="Run: bash scripts/staging-rules.sh emergency-restore"
# deploy_rules <file> <expected-states...>: re-check after the confirmation, deploy, read back, require an exact match
deploy_rules(){
  local f="$1"; shift; local tmp cfg rc=0 want ok_state=""
  want="$(summarise rules "$f")" || die "$f is not a valid rules file (${want#INVALID: })"
  # straight after the typed confirmation: the original and the live state again (closes the long human pause)
  original_ok; live_state
  for s in "$@"; do if [[ "$LIVE_STATE" == "$s" ]]; then ok_state=1; fi; done
  [[ -n "$ok_state" ]] || die "the live rules changed while you were confirming (now: $LIVE_STATE). Nothing was changed. Run 'status'."
  tmp="$(mktemp -d)"; TMPS+=("$tmp"); cfg="$tmp/firebase.json"
  "${PY[@]}" -c 'import json,sys; json.dump({"database":[{"instance":sys.argv[1],"rules":sys.argv[2]}]}, open(sys.argv[3],"w"))' "$INSTANCE" "$f" "$cfg"
  "$FB" deploy --only database --project "$PROJECT" --config "$cfg" --non-interactive </dev/null || rc=$?
  if [[ $rc -ne 0 ]]; then
    echo "Firebase CLI deploy failed (exit $rc). Checking what is live now…" >&2
    live_state; die "deploy failed; live rules are now: $LIVE_STATE. If that is not what you expect: $EMERGENCY_HINT"
  fi
  fetch rules /.settings/rules
  [[ "$(field "$want" content_sha256)" == "$(field "$FETCHED" content_sha256)" ]] \
    || die "the live rules do NOT match $(basename "$f") after the deploy (post-publication check failed). $EMERGENCY_HINT"
  echo "OK: live rules on $PROJECT now match $(basename "$f") exactly."
}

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
    backup_dir; lock; f="$BK/staging-rules-$(stamp).json"; fetch rules /.settings/rules "$f"
    echo "Saved $f (600)"; show "$FETCHED"
    if [[ ! -e "$ORIG" ]]; then
      cp -p -- "$f" "$ORIG.tmp"; chmod 600 -- "$ORIG.tmp"; mv -n -- "$ORIG.tmp" "$ORIG"; seal "$ORIG"
      echo "This is the first rules backup: also kept and sealed as $(basename "$ORIG") (restored at the end; never overwritten)."
    else
      safe_file "$ORIG" || die "$(basename "$ORIG") is not a safe backup file (must be a regular file in $BK, yours, mode 600)"
      o="$(summarise rules "$ORIG")" || die "$(basename "$ORIG") is not a valid rules file: quarantine it (bash scripts/staging-rules.sh quarantine \"$ORIG\") and run backup-rules again"
      if [[ "$(field "$o" content_sha256)" == "$(field "$FETCHED" content_sha256)" ]]; then
        if [[ ! -f "$ORIG$SEAL_SUFFIX" ]]; then seal "$ORIG"; echo "Matches $(basename "$ORIG") (now sealed)."; else original_ok; echo "Matches $(basename "$ORIG") (seal OK)."; fi
      else echo "Note: the live rules differ from $(basename "$ORIG") (expected after a publish). $(basename "$ORIG") is kept unchanged."; fi
    fi ;;
  seal-original)
    backup_dir; lock; safe_file "$ORIG" || die "$(basename "$ORIG") missing or not a safe backup file"
    [[ -f "$ORIG$SEAL_SUFFIX" ]] && { original_ok; echo "Already sealed; seal OK."; exit 0; }
    ORIG_SUM="$(summarise rules "$ORIG")" || die "$(basename "$ORIG") is not a valid rules file"
    live_state; [[ "$LIVE_STATE" == "original" ]] || die "the live rules are not identical to $(basename "$ORIG"), so it can't be confirmed as the original. Nothing was changed."
    seal "$ORIG"; echo "Sealed $(basename "$ORIG") (identical to the live rules now)." ;;
  verify-data)
    backup_dir_ro; [[ -n "${2:-}" ]] || die "usage: verify-data <backup file>"; rc=0; compare data "$2" / || rc=$?; exit $rc ;;
  verify-rules)
    backup_dir_ro; [[ -n "${2:-}" ]] || die "usage: verify-rules <backup file>"; rc=0; compare rules "$2" /.settings/rules || rc=$?; exit $rc ;;
  status)
    backup_dir_ro; if [[ -e "$ORIG" ]]; then original_ok; fi; live_state
    echo "Live rules on $PROJECT/$INSTANCE: $LIVE_STATE"; show "$LIVE_SUM"
    case "$LIVE_STATE" in
      final) echo "Phase B rules are live. Normal rollback to transitional: bash scripts/staging-rules.sh backup-data && bash scripts/staging-rules.sh rollback";;
      unknown) echo "UNKNOWN rules are live. To return to the original: $EMERGENCY_HINT";;
    esac ;;
  quarantine)
    backup_dir; lock; f="${2:-}"; [[ -n "$f" ]] || die "usage: quarantine <file in $BK>"
    [[ -f "$f" && ! -L "$f" ]] || die "$f is not a regular file"
    [[ "$(cd "$(dirname "$f")" && pwd -P)" == "$(cd "$BK" && pwd -P)" ]] || die "$f is not directly inside $BK"
    b="$(basename "$f")"
    [[ "$b" == staging-data-*.json || "$b" == staging-rules-*.json ]] || die "only staging-data-*.json / staging-rules-*.json files can be quarantined"
    [[ "$b" != "$(basename "$ORIG")" ]] || die "the original rules backup is never quarantined by this tool"
    q="$BK/quarantine"; mkdir -p -- "$q"; chmod 700 -- "$q"
    dest="$q/$b.quarantined-$(stamp)"; [[ -e "$dest" ]] && die "$dest already exists"
    mv -n -- "$f" "$dest"; [[ -e "$f" ]] && die "could not move $b"; chmod 600 -- "$dest"
    echo "Quarantined: $b -> quarantine/$(basename "$dest") (600). Not deleted; never selected for recovery." ;;
  publish)
    backup_dir; lock
    case "${2:-}" in transitional|final) ;; *) die "usage: publish transitional|final [data-backup]";; esac
    original_ok; echo "Original rules backup: sealed and intact."
    data_gate "${3:-}"
    live_state; echo "Live rules now: $LIVE_STATE."
    [[ "$LIVE_STATE" != "unknown" ]] || die "the live rules are neither your original backup nor this branch's transitional/final rules. Nothing was changed. Report on issue #10 ($EMERGENCY_HINT if you need the original back)."
    [[ "$LIVE_STATE" != "$2" ]] || { echo "The $2 rules are already live. Nothing to do."; exit 0; }
    [[ ! ( "$LIVE_STATE" == "final" && "$2" == "transitional" ) ]] || die "the final rules are live. The normal Phase B rollback is: bash scripts/staging-rules.sh rollback. Nothing was changed."
    target="$REPO/rules/database.rules.$2.json"; rules_file "$2"; want="$RULES_SUM"
    echo "About to publish database.rules.$2.json (content sha256 $(field "$want" content_sha256 | cut -c1-16)…) to $PROJECT / $INSTANCE (replacing: $LIVE_STATE)."
    confirm
    deploy_rules "$target" original transitional final ;;
  rollback)
    backup_dir; lock
    original_ok; echo "Original rules backup: sealed and intact."
    rules_file transitional; want="$RULES_SUM"; target="$REPO/rules/database.rules.transitional.json"
    data_gate "${2:-}"
    live_state; echo "Live rules now: $LIVE_STATE."
    case "$LIVE_STATE" in
      final) ;;
      transitional) echo "The transitional rules are already live (content sha256 $(field "$want" content_sha256 | cut -c1-16)…). Nothing to do."; exit 0;;
      original) die "the ORIGINAL rules are live, not the final rules: there is no Phase B to roll back. Nothing was changed. Run 'status'.";;
      *) die "UNKNOWN rules are live. The normal rollback refuses; use: $EMERGENCY_HINT";;
    esac
    echo "PHASE B ROLLBACK: final -> transitional (database.rules.transitional.json, pinned content sha256 $(field "$want" content_sha256 | cut -c1-16)…) on $PROJECT / $INSTANCE."
    confirm
    deploy_rules "$target" final
    echo "Phase B rollback complete: transitional rules live (content sha256 $(field "$want" content_sha256)). Next: the permanent-site online check (B5) on issue #10." ;;
  restore)
    [[ "${2:-}" == "original" ]] || die "usage: restore original   (returns to the ORIGINAL pre-Security-V1 rules; separate approval). The normal Phase B rollback is: rollback"
    backup_dir; lock; original_ok; live_state
    [[ "$LIVE_STATE" != "original" ]] || { echo "The original rules are already live. Nothing to do."; exit 0; }
    [[ "$LIVE_STATE" != "unknown" ]] || die "UNKNOWN rules are live (not transitional/final). Normal restore refuses; use: $EMERGENCY_HINT"
    echo "About to restore $(basename "$ORIG") (content sha256 $(field "$ORIG_SUM" content_sha256 | cut -c1-16)…) to $PROJECT / $INSTANCE (replacing: $LIVE_STATE)."
    confirm
    deploy_rules "$ORIG" transitional final ;;
  emergency-restore)
    backup_dir; lock; original_ok
    live_state      # stops here if the live rules can't be read at all (then the console route in SECURITY-V1-RELEASE.md §2)
    echo "EMERGENCY: put $(basename "$ORIG") (sealed, content sha256 $(field "$ORIG_SUM" content_sha256 | cut -c1-16)…) back on $PROJECT / $INSTANCE."
    echo "Live state now: $LIVE_STATE."
    read -r -p "Type exactly: RESTORE ORIGINAL $PROJECT : " x || true
    [[ "$x" == "RESTORE ORIGINAL $PROJECT" ]] || die "cancelled (confirmation phrase not typed). Nothing was changed."
    snap="$BK/incident-rules-$(stamp)-$$.json"; fetch rules /.settings/rules "$snap"
    echo "Saved the live rules as they were just before the restore: $(basename "$snap") (600), for the report."
    deploy_rules "$ORIG" original transitional final unknown
    echo "Emergency restore complete. Post the time and $(basename "${snap}") name (not its contents) on issue #10." ;;
  *) sed -n '2,21p' "$0"; exit 1 ;;
esac
