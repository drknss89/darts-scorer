#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_marker.py on main (shared helper).

Credential-free rules PRESENCE check (revision 4: claims corrected). Every rules file we deploy carries a marker:

    "rules": { ..., "_rulesver": { "<version id>": { ".read": true } } }

version id = first 32 hex chars of sha256(canonical JSON of the rules WITHOUT the "_rulesver" subtree).

WHAT A PROBE ESTABLISHES, AND WHAT IT DOES NOT
  An unauthenticated GET of /_rulesver/<id>.json answering exactly `null` (200) establishes only that the LIVE rules
  grant public read at that one path. It does NOT prove that the rest of the live document equals the file the id
  was computed from: anybody able to publish rules could change other rules and keep an old marker. Complete
  integrity is established only by a CREDENTIALED read of /.settings/rules.json by the approval-gated rules identity:
  at every deployment (before and after the write) and in the approval-gated integrity check. Routine Hosting
  attestation combines this presence check with that latest complete, signed record, under the trust assumptions in
  IMPLEMENTATION-PLAN.md ("Trust assumptions").

To keep the presence check as tight as a credential-free check can be, attest() also answers AMBIGUOUS when:
  * a random control id is readable (wildcard such as "_rulesver/$v/.read": true, or broad read above it);
  * the root, /_rulesver, /games, /cams or /users is readable without authentication;
  * more than one candidate id is readable;
and ERROR for anything that is not a clean 200-null or 401/403 (e.g. data stored under the marker path).
"""
import hashlib, json, re, secrets, sys, urllib.error, urllib.request

MARK = "_rulesver"
ID_RE = re.compile(r"^[0-9a-f]{32}$")
DENY_PATHS = ("", MARK, "games", "cams", "users")   # each must refuse an unauthenticated shallow read

def _canon(tree):
    return json.dumps(tree, sort_keys=True, separators=(",", ":"))

def version_id(tree):
    """Id of a rules document {"rules": {...}} ignoring any existing marker."""
    t = json.loads(json.dumps(tree)); t["rules"].pop(MARK, None)
    return hashlib.sha256(_canon(t).encode()).hexdigest()[:32]

def add_marker(tree):
    vid = version_id(tree)
    t = json.loads(json.dumps(tree)); t["rules"][MARK] = {vid: {".read": True}}
    return t

def marker_of(tree):
    """The FILE's own marker id if present and self-consistent (exactly one id, exactly {".read": true}), else None.
    For LIVE rules a readable marker says nothing about the rest of the document (see module docstring)."""
    m = tree.get("rules", {}).get(MARK)
    if not isinstance(m, dict) or len(m) != 1: return None
    (vid, rule), = m.items()
    if not ID_RE.match(vid) or rule != {".read": True}: return None
    return vid if vid == version_id(tree) else None

def _get(url):
    req = urllib.request.Request(url, method="GET")            # deliberately NO credentials
    try:
        with urllib.request.urlopen(req, timeout=20) as r: return r.status, r.read()
    except urllib.error.HTTPError as e: return e.code, b""
    except (urllib.error.URLError, OSError): return 0, b""

def probe(base, path):
    """'allowed' (200 + exactly null) | 'denied' (401/403) | 'error' (anything else, incl. data at the path)."""
    code, body = _get("%s/%s.json?shallow=true" % (base, path))
    if code == 200 and body.strip() == b"null": return "allowed"
    if code in (401, 403): return "denied"
    return "error"

def attest(base, candidates):
    """candidates: {name: (version_id, class)}. Returns (status, name, class, vid).
    status: OK (the marker of exactly one candidate is PRESENT; this is NOT full integrity) | UNKNOWN | AMBIGUOUS | ERROR."""
    for p in DENY_PATHS:
        r = probe(base, p)
        if r == "allowed": return ("AMBIGUOUS", None, None, None)
        if r == "error": return ("ERROR", None, None, None)
    control = probe(base, MARK + "/" + secrets.token_hex(16))
    if control == "error": return ("ERROR", None, None, None)
    if control == "allowed": return ("AMBIGUOUS", None, None, None)
    hits, errors = [], 0
    for name, (vid, cls) in candidates.items():
        if not ID_RE.match(vid or ""): return ("ERROR", None, None, None)
        r = probe(base, MARK + "/" + vid)
        if r == "allowed": hits.append((name, cls, vid))
        elif r == "error": errors += 1
    if errors: return ("ERROR", None, None, None)
    if len(hits) > 1: return ("AMBIGUOUS", None, None, None)
    if not hits: return ("UNKNOWN", None, None, None)
    return ("OK",) + hits[0]

if __name__ == "__main__":   # helper for building: python3 rules_marker.py rules.json > rules.marked.json
    t = json.load(open(sys.argv[1])); print(json.dumps(add_marker(t), indent=2))
