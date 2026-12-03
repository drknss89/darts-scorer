#!/usr/bin/env python3
"""Phase B normal rollback, end to end on the emulator (never a real project).

Sequence: transitional (Phase A) -> final (Phase B) -> ROLLBACK to transitional, then the old client's online play
must work again. The rollback target must be byte-for-byte the pinned transitional rules
(release/rules-content.sha256), confirmed by reading the rules back from the emulator.

Client = COMPAT_BASE: f18edd4 is the PERMANENT STAGING build (staging/professional-v2), 0d1af8f is production.
  cd tests && COMPAT_BASE=f18edd4 npx firebase emulators:exec --config firebase.json --project demo-darts \
      --only database,auth "python3 staging/rollback_online.py"
"""
import hashlib, json, os, sys, urllib.request
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "compat"))
import compat_legacy_client as C          # reuses the legacy-client flow (host, join, claim, score, camera link)
from playwright.sync_api import sync_playwright

def canon_rules(raw):
    t, out, i, n, q = raw.decode(), [], 0, len(raw.decode()), False
    while i < n:                               # strip // and /* */ comments outside strings (as staging-rules.sh)
        c = t[i]
        if q:
            out.append(c)
            if c == "\\" and i + 1 < n: out.append(t[i + 1]); i += 2; continue
            if c == '"': q = False
            i += 1; continue
        if c == '"': q = True; out.append(c); i += 1; continue
        if t.startswith("//", i): j = t.find("\n", i); i = n if j < 0 else j; continue
        if t.startswith("/*", i): j = t.find("*/", i + 2); i = n if j < 0 else j + 2; continue
        out.append(c); i += 1
    o = json.loads("".join(out))
    return hashlib.sha256(json.dumps(o, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()).hexdigest()

def live_rules_sha():
    req = urllib.request.Request(f"{C.DBH}/.settings/rules.json?ns={C.NS}", headers={"Authorization": "Bearer owner"})
    with urllib.request.urlopen(req) as r: return canon_rules(r.read())

def main():
    pins = dict(l.split()[::-1] for l in open(os.path.join(C.ROOT, "release", "rules-content.sha256")) if l.strip())
    site = C.prepare(); srv = C.serve(site)
    print(f"client: {C.BASE}")
    with sync_playwright() as p:
        br = p.chromium.launch(executable_path=os.environ.get("CHROME", "/usr/bin/google-chrome"))
        C.set_rules("transitional")
        C.ok("phase A: live rules = pinned transitional", live_rules_sha() == pins["transitional"])
        hosted, _, _ = C.run_flow(br, "A"); C.ok("phase A (transitional): client hosts and plays online", hosted)
        C.set_rules("final")
        C.ok("phase B: live rules = pinned final", live_rules_sha() == pins["final"])
        hosted, _, toast = C.run_flow(br, "B"); C.ok("phase B (final): client's legacy online game is refused (by design)", not hosted, toast)
        C.set_rules("transitional")            # = what `staging-rules.sh rollback` deploys
        C.ok("ROLLBACK: rules read back from the database = pinned transitional checksum " + pins["transitional"][:16] + "…",
             live_rules_sha() == pins["transitional"])
        hosted, _, _ = C.run_flow(br, "R"); C.ok("after ROLLBACK (transitional): client hosts, joins, claims, scores, camera link works again", hosted)
        br.close()
    srv.shutdown()
    fails = [r for r in C.R if r[0] != "PASS"]
    print(f"TOTAL {len(C.R)-len(fails)}/{len(C.R)} PASS"); sys.exit(1 if fails else 0)

if __name__ == "__main__":
    main()
