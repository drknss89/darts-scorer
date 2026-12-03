#!/usr/bin/env bash
# Resolve the authoritative URL of a Firebase Hosting preview channel of darts-scorer-staging (read-only).
#   bash scripts/preview-url.sh [channel]        (default channel: security-v1)
# Prints exactly one URL on success. Never guess or type the URL by hand: preview hosts contain a random hash
# (e.g. "baol9ycz", where the 4th character is a lower-case L), which is easy to mistranscribe.
# Fails (exit 1, nothing on stdout) unless Firebase returns exactly one channel with that id on the
# darts-scorer-staging site of the darts-scorer-staging project, with a URL of the expected form, not expired.
set -euo pipefail
PROJECT="darts-scorer-staging"; SITE="darts-scorer-staging"; PROJECT_NUMBER="743665199590"
CHANNEL="${1:-security-v1}"
FB="${FIREBASE_BIN:-firebase}"
die(){ echo "preview-url: $*" >&2; exit 1; }
[[ "$CHANNEL" =~ ^[a-z0-9][a-z0-9-]{0,62}$ && "$CHANNEL" != "live" ]] || die "invalid preview channel id '$CHANNEL'"
if [[ -n "${GOOGLE_CLOUD_QUOTA_PROJECT:-}" && "$GOOGLE_CLOUD_QUOTA_PROJECT" != "$PROJECT" ]]; then
  die "GOOGLE_CLOUD_QUOTA_PROJECT is '$GOOGLE_CLOUD_QUOTA_PROJECT', not '$PROJECT' (run: unset GOOGLE_CLOUD_QUOTA_PROJECT)"
fi
export GOOGLE_CLOUD_QUOTA_PROJECT="$PROJECT"
command -v "$FB" >/dev/null 2>&1 || die "Firebase CLI not found"
rc=0; out="$("$FB" hosting:channel:list --project "$PROJECT" --site "$SITE" --json </dev/null 2>/dev/null)" || rc=$?
[[ $rc -eq 0 ]] || die "Firebase CLI hosting:channel:list failed (exit $rc)"
printf '%s' "$out" | python3 -I -c '
import json, re, sys, datetime
project, site, number, channel = sys.argv[1:5]
raw = sys.stdin.read()
try: data = json.loads(raw[raw.index("{"):])
except Exception: sys.exit("preview-url: Firebase CLI did not return JSON")
if data.get("status") != "success": sys.exit("preview-url: Firebase CLI reported status %r" % data.get("status"))
chans = ((data.get("result") or {}).get("channels")) or []
if not isinstance(chans, list): sys.exit("preview-url: unexpected channel list")
hits = [c for c in chans if isinstance(c, dict) and str(c.get("name", "")).rsplit("/", 1)[-1] == channel]
if len(hits) != 1: sys.exit("preview-url: expected exactly one channel %r on site %s, found %d" % (channel, site, len(hits)))
c = hits[0]; name = str(c.get("name", "")); url = str(c.get("url", ""))
m = re.fullmatch(r"(?:projects/([^/]+)/)?sites/([^/]+)/channels/([^/]+)", name)
if not m: sys.exit("preview-url: unexpected channel name %r" % name)
if m.group(1) not in (None, project, number): sys.exit("preview-url: channel belongs to project %r" % m.group(1))
if m.group(2) != site: sys.exit("preview-url: channel belongs to site %r" % m.group(2))
if not re.fullmatch(r"https://" + re.escape(site) + "--" + re.escape(channel) + r"-[a-z0-9]{4,16}\.web\.app/?", url):
    sys.exit("preview-url: unexpected URL form %r" % url)
exp = c.get("expireTime")
if exp:
    t = datetime.datetime.fromisoformat(exp.replace("Z", "+00:00"))
    if t <= datetime.datetime.now(datetime.timezone.utc): sys.exit("preview-url: channel %r expired at %s" % (channel, exp))
print(url.rstrip("/"))
' "$PROJECT" "$SITE" "$PROJECT_NUMBER" "$CHANNEL"
