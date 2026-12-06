#!/usr/bin/env python3
"""Proposed location: .github/ci/rules_marker.py on main (shared helper).

Credential-free rules attestation. Every rules file we deploy carries a VERSION MARKER:

    "rules": { ..., "_rulesver": { "<version id>": { ".read": true } } }

version id = first 32 hex chars of sha256(canonical JSON of the rules WITHOUT the "_rulesver" subtree).
The marker path holds no data. An unauthenticated GET of /_rulesver/<id>.json returns 200 (null) exactly when the
live rules carry that id, and 401 otherwise. A random control id must be refused, which proves the answer comes
from the marker and not from a broad read rule. Nobody needs IAM access or database data to attest the live rules.
The marker is part of the rules text, so it can never go stale: a manual Cloud Shell publish of a marked file
attests correctly, and a publish of an unmarked file attests as UNKNOWN.

Proposed change to rules/build_rules.py (Security V1 branch; separate approval; emulator tests extended):
    from rules_marker import add_marker            # or inline the 6 lines below
    return add_marker({"rules": {...}})
"""
import hashlib, json, os, re, secrets, sys, urllib.error, urllib.request

MARK = "_rulesver"
ID_RE = re.compile(r"^[0-9a-f]{32}$")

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
    """The file's own marker id if it is present and self-consistent, else None."""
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

def probe(base, vid):
    """'allowed' | 'denied' | 'error'. Allowed only if 200 with body exactly 'null' (the marker path holds no data)."""
    code, body = _get("%s/%s/%s.json" % (base, MARK, vid))
    if code == 200 and body.strip() == b"null": return "allowed"
    if code in (401, 403): return "denied"
    return "error"

def attest(base, candidates):
    """candidates: {name: (version_id, class)}. Returns (status, name, class, vid).
    status: OK | UNKNOWN (no candidate allowed) | AMBIGUOUS (control or >1 allowed) | ERROR (unclear answers)."""
    control = probe(base, secrets.token_hex(16))
    if control == "error": return ("ERROR", None, None, None)
    if control == "allowed": return ("AMBIGUOUS", None, None, None)      # broad read rule: markers prove nothing
    hits, errors = [], 0
    for name, (vid, cls) in candidates.items():
        r = probe(base, vid)
        if r == "allowed": hits.append((name, cls, vid))
        elif r == "error": errors += 1
    if errors: return ("ERROR", None, None, None)
    if len(hits) > 1: return ("AMBIGUOUS", None, None, None)
    if not hits: return ("UNKNOWN", None, None, None)
    return ("OK",) + hits[0]

if __name__ == "__main__":   # helper for building: python3 rules_marker.py rules.json > rules.marked.json
    t = json.load(open(sys.argv[1])); print(json.dumps(add_marker(t), indent=2))
