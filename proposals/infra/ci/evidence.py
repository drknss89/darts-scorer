#!/usr/bin/env python3
"""Proposed location: .github/ci/evidence.py on main. Remote, signed, verifiable recovery evidence for rules writes.

WHY: a job summary or a file on the runner does not survive cancellation or runner loss. Before the rules credential
exists, the trusted deploy job therefore:
  1. `rules_deploy.py prepare` writes evidence.json (canonical JSON, no rules text, no data, no token):
       kind, env, run_id, run_attempt, trusted_sha (job_workflow_sha), commit, target_file, target_sha256,
       before_candidates = [{name, sha256, provenance}]: the ONLY live states the write may start from. The live rules
       can only be read WITH the credential, which must not exist yet, so the record names the permitted states
       (normally exactly one: the last authoritative deployment) and release refuses any other live state.
  2. actions/attest (pinned) signs it with the job's GitHub OIDC identity (Sigstore) and stores the attestation in
     GitHub (subject = evidence.json, predicate = the same JSON, type PREDICATE_TYPE).
  3. `evidence.py publish` proves it is retrievable AND correctly signed - downloads it again by digest from the GitHub
     attestation API, rebuilds the file from the signed predicate, and runs `gh attestation verify` requiring the
     signer workflow trusted-rules-deploy.yml on refs/heads/main, the GitHub OIDC issuer and a GitHub-hosted runner -
     then creates a commit status `darts-rules-evidence/<env>/<run>/<attempt>` on the commit (the pointer later runs
     use to FIND it) and reads that back. Any failure: exit 1, and the credential step never runs.
After the write, the same happens for outcome.json (kind "outcome", state ok | unchanged | rejected | unresolved |
unknown). If the runner is lost, the signed pre-write record remains and the next run treats the write as UNRESOLVED.

INTEGRITY: anyone with write access can add commit statuses, and caller workflows can create attestations, but only
the trusted workflow on main can produce an attestation that `gh attestation verify --signer-workflow` accepts. A
status pointing at anything else fails verification and STOPS the next run (fail closed; it cannot hide a record:
statuses cannot be deleted, and every status with our context is checked).
"""
import argparse, base64, hashlib, json, os, re, subprocess, sys, tempfile, urllib.error, urllib.request

API = os.environ.get("GITHUB_API_URL", "https://api.github.com")
REPO_FULL = "drknss89/darts-scorer"
SIGNER = REPO_FULL + "/.github/workflows/trusted-rules-deploy.yml"
PREDICATE_TYPE = "https://github.com/drknss89/darts-scorer/rules-evidence/v1"
CTX = "darts-rules-evidence/%s/%s/%s"          # env, run id, attempt
PRE_KEYS = {"kind", "env", "run_id", "run_attempt", "trusted_sha", "commit", "target_file", "target_sha256", "before_candidates"}
OUT_KEYS = {"kind", "env", "run_id", "run_attempt", "trusted_sha", "commit", "pre_digest", "state", "after_sha256", "write_status"}
OUT_STATES = {"ok", "unchanged", "rejected", "unresolved", "unknown"}
HEX64 = re.compile(r"^[0-9a-f]{64}$")

class Stop(Exception): pass

def canonical(d): return json.dumps(d, sort_keys=True, separators=(",", ":")).encode()
def digest(b): return hashlib.sha256(b).hexdigest()

def validate(d):
    if not isinstance(d, dict): raise Stop("evidence is not an object")
    want = PRE_KEYS if d.get("kind") == "pre-write" else OUT_KEYS if d.get("kind") == "outcome" else None
    if want is None or set(d) != want: raise Stop("evidence has unexpected fields")
    if d["env"] not in ("sec", "stg") or not str(d["run_id"]).isdigit() or not isinstance(d["run_attempt"], int): raise Stop("evidence identity malformed")
    if d["kind"] == "pre-write":
        c = d["before_candidates"]
        if not isinstance(c, list) or not c or any(not isinstance(x, dict) or set(x) != {"name", "sha256", "provenance"}
                                                   or not HEX64.match(str(x["sha256"])) for x in c): raise Stop("before candidates malformed")
        if not re.fullmatch(r"[0-9a-f]{40}", str(d["trusted_sha"])) or not re.fullmatch(r"[0-9a-f]{40}", str(d["commit"])): raise Stop("evidence commit malformed")
    for k in ("target_sha256", "pre_digest", "after_sha256"):
        if k in d and d[k] is not None and not HEX64.match(str(d[k])): raise Stop("evidence %s malformed" % k)
    if d["kind"] == "outcome" and d["state"] not in OUT_STATES: raise Stop("evidence state malformed")
    return d

def write(path, d):
    validate(d); b = canonical(d)
    with open(path, "wb") as f: f.write(b)
    return digest(b)

def http(method, path, token, body=None):
    h = {"Accept": "application/vnd.github+json"}
    if token: h["Authorization"] = "Bearer " + token
    if body is not None: h["Content-Type"] = "application/json"
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e: return e.code, None
    except (urllib.error.URLError, OSError, ValueError): return 0, None

def verify_signature(path):
    """`gh attestation verify` (Sigstore + GitHub) with the trusted signer. Tests may substitute a fake verifier, but
    only together with the local-mock switch, which production code paths never set."""
    cmd = ["gh", "attestation", "verify", path, "--repo", REPO_FULL, "--signer-workflow", SIGNER,
           "--cert-oidc-issuer", "https://token.actions.githubusercontent.com", "--predicate-type", PREDICATE_TYPE,
           "--deny-self-hosted-runners", "--format", "json"]
    fake = os.environ.get("EVIDENCE_TEST_VERIFIER")
    if fake:
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", os.environ.get("RULES_TEST_BASE", "")): raise Stop("test verifier outside tests")
        cmd = [sys.executable, fake, path]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if r.returncode != 0: raise Stop("signature verification failed for %s" % os.path.basename(path))

def fetch(dg, token):
    """Download by digest, rebuild the canonical file from the signed predicate, verify the signature. -> dict"""
    code, d = http("GET", "/repos/%s/attestations/sha256:%s" % (REPO_FULL, dg), token)
    if code != 200 or not isinstance(d, dict) or not d.get("attestations"): raise Stop("evidence %s not retrievable (HTTP %s)" % (dg[:12], code))
    for a in d["attestations"]:
        try:
            st = json.loads(base64.b64decode(a["bundle"]["dsseEnvelope"]["payload"]))
            if st.get("predicateType") != PREDICATE_TYPE: continue
            if [s.get("digest", {}).get("sha256") for s in st.get("subject", [])] != [dg]: continue
            pred = validate(st["predicate"]); b = canonical(pred)
        except (KeyError, TypeError, ValueError, Stop): continue
        if digest(b) != dg: continue
        with tempfile.TemporaryDirectory() as t:
            p = os.path.join(t, "evidence.json")
            with open(p, "wb") as f: f.write(b)
            verify_signature(p)
        return pred
    raise Stop("no valid signed evidence for %s" % dg[:12])

def statuses(sha, token):
    out, page = [], 1
    while True:
        code, d = http("GET", "/repos/%s/commits/%s/statuses?per_page=100&page=%d" % (REPO_FULL, sha, page), token)
        if code != 200 or not isinstance(d, list): raise Stop("commit statuses of %s unavailable (HTTP %s)" % (sha[:12], code))
        out += d
        if len(d) < 100: return out
        page += 1

def records(env, run_id, attempt, sha, token):
    """Every signed record (pre-write / outcome) for one run attempt, verified. Bad pointers STOP (fail closed)."""
    ctx = CTX % (env, run_id, attempt); recs = {}
    for s in statuses(sha, token):
        if s.get("context") != ctx: continue
        m = re.fullmatch(r"(pre-write|outcome) sha256:([0-9a-f]{64})", s.get("description") or "")
        if not m: raise Stop("malformed evidence pointer on %s" % sha[:12])
        pred = fetch(m.group(2), token)
        if (pred["kind"], pred["env"], str(pred["run_id"]), pred["run_attempt"], pred["commit"]) != (m.group(1), env, str(run_id), int(attempt), sha):
            raise Stop("evidence %s does not belong to run %s/%s" % (m.group(2)[:12], run_id, attempt))
        if m.group(1) in recs and recs[m.group(1)][1] != m.group(2): raise Stop("two different %s records for run %s/%s" % (m.group(1), run_id, attempt))
        recs[m.group(1)] = (pred, m.group(2))
    if "outcome" in recs and recs["outcome"][0]["pre_digest"] != (recs.get("pre-write") or (None, None))[1]:
        raise Stop("outcome record of run %s/%s does not reference its pre-write record" % (run_id, attempt))
    return {k: v[0] for k, v in recs.items()}

def publish(path, token):
    b = open(path, "rb").read(); pred = validate(json.loads(b))
    if canonical(pred) != b: raise Stop("evidence file is not canonical")
    dg = digest(b)
    got = fetch(dg, token)                        # retrievable from GitHub AND signed by the trusted workflow
    if canonical(got) != b: raise Stop("retrieved evidence differs")
    if str(pred["run_id"]) != os.environ.get("GITHUB_RUN_ID") or str(pred["run_attempt"]) != os.environ.get("GITHUB_RUN_ATTEMPT"):
        raise Stop("evidence is not for this run")
    ctx = CTX % (pred["env"], pred["run_id"], pred["run_attempt"]); desc = "%s sha256:%s" % (pred["kind"], dg)
    code, _ = http("POST", "/repos/%s/statuses/%s" % (REPO_FULL, pred["commit"]), token,
                   {"state": "success" if pred["kind"] == "pre-write" or pred["state"] == "ok" else "failure", "context": ctx, "description": desc})
    if code != 201: raise Stop("evidence pointer not created (HTTP %s)" % code)
    if not any(s.get("context") == ctx and s.get("description") == desc for s in statuses(pred["commit"], token)):
        raise Stop("evidence pointer not readable back")
    return dg

def main(argv=None):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("publish"); p.add_argument("--file", required=True)
    a = ap.parse_args(argv)
    try:
        dg = publish(a.file, os.environ.get("GITHUB_TOKEN", ""))
    except Stop as e:
        print("STOP: evidence not persisted/verified: %s. No credential is requested." % e); return 1
    print("evidence persisted, signed and verified: sha256:%s" % dg)
    o = os.environ.get("GITHUB_OUTPUT")
    if o:
        with open(o, "a") as f: f.write("digest=%s\n" % dg)
    return 0

if __name__ == "__main__":
    sys.exit(main())
