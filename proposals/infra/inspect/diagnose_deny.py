#!/usr/bin/env python3
"""Owner-only, READ-ONLY diagnosis of the IAM deny-policy listing (revision 9). Safe to paste.

  python3 proposals/infra/inspect/diagnose_deny.py           # diagnosis + verdict
  python3 proposals/infra/inspect/diagnose_deny.py --help

For STG, SEC and LIVE it runs `gcloud iam policies list --kind=denypolicies --format=json` with the project-NUMBER
attachment point (the required form, used by `inspect`) and, as diagnostic alternatives only, the project-ID and
URL-encoded forms. For each answer it prints:
  * exit code and classification (the SAME parser as `inspect`: darts_infra.parse_deny_listing);
  * the response STRUCTURE only: JSON type, top-level key names and value types, list lengths, and the key names
    found in list items - never any value (no policy names, rules, principals or etags);
  * the masked last error line, if any.
It also reports, without changing anything:
  * whether iam.googleapis.com is enabled in each project, from the full enabled-service list and from the filtered
    query (so a filter problem shows up as a disagreement);
  * which project gcloud bills/quotas the calls to (active project and billing/quota_project), shown only as
    STG / SEC / LIVE / another project / unset. Listing deny policies of project X is an IAM API call charged to the
    CALLER's quota project, so it can succeed even where the IAM API is not enabled in X.
Verdict: PASS only if the required form classifies OK for all three projects; alternative forms never turn a failure
into a pass. Exit 0 PASS, 1 FAIL, 2 gcloud could not be run. Output is masked (e-mails, token-like strings).
"""
import argparse, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
import darts_infra as D, checks_lib as CL

TARGETS = [("STG", D.PROJECTS["stg"]), ("SEC", D.PROJECTS["sec"]), ("LIVE", D.PROD)]
LABEL = {D.PROJECTS["stg"][0]: "STG", D.PROJECTS["sec"][0]: "SEC", D.PROD[0]: "LIVE"}
SAFE_KEY = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,40}$")

def k(name): return name if SAFE_KEY.match(name) else "<non-standard key>"

def tname(v):
    return {dict: "object", list: "list", str: "string", bool: "boolean", int: "number", float: "number", type(None): "null"}.get(type(v), "other")

def structure(text):
    """Shape of a JSON answer without any values."""
    if not (text or "").strip(): return "no output"
    try: d = json.loads(text)
    except ValueError: return "not JSON (%d bytes)" % len(text.encode())
    def lst(v):
        items = {tname(x) for x in v}
        keys = sorted({k(kk) for x in v if isinstance(x, dict) for kk in x})
        return "list[%d] of %s%s" % (len(v), "/".join(sorted(items)) or "nothing", (" with keys {%s}" % ",".join(keys)) if keys else "")
    if isinstance(d, dict):
        return "object{%s}" % ", ".join("%s: %s" % (k(kk), lst(vv) if isinstance(vv, list) else tname(vv)) for kk, vv in sorted(d.items())) if d else "object{} (empty)"
    if isinstance(d, list): return lst(d)
    return tname(d)

def project_label(v):
    v = (v or "").strip()
    return "unset" if not v or v == "(unset)" else LABEL.get(v, "another project")

def run(runner):
    lines, results = [], {}
    code, out, _ = runner(["config", "get-value", "project"]); active = project_label(out) if code == 0 else "UNKNOWN"
    code, out, _ = runner(["config", "get-value", "billing/quota_project"]); quota = project_label(out) if code == 0 else "UNKNOWN"
    lines.append("gcloud active project: %s; billing/quota_project: %s (API calls are charged to the quota project, else to the active project)" % (active, quota))
    for name, (pid, num) in TARGETS:
        c1, all_out, _ = runner(["services", "list", "--enabled", "--project", pid, "--format=value(config.name)"])
        c2, f_out, _ = runner(["services", "list", "--enabled", "--project", pid, "--filter=config.name=iam.googleapis.com", "--format=value(config.name)"])
        full = "UNKNOWN (exit %d)" % c1 if c1 else ("enabled" if "iam.googleapis.com" in all_out.split() else "not enabled")
        filt = "UNKNOWN (exit %d)" % c2 if c2 else ("enabled" if "iam.googleapis.com" in f_out.split() else "not enabled")
        lines.append("%s: iam.googleapis.com %s (full list) / %s (filtered query)%s" % (name, full, filt, "" if full == filt else "  <- DISAGREE"))
        for form, ap in (("number*", "cloudresourcemanager.googleapis.com/projects/%s" % num),
                         ("project id", "cloudresourcemanager.googleapis.com/projects/%s" % pid),
                         ("url-encoded", "cloudresourcemanager.googleapis.com%%2Fprojects%%2F%s" % num)):
            c, o, e = runner(["iam", "policies", "list", "--attachment-point=" + ap, "--kind=denypolicies", "--format=json"])
            r = D.parse_deny_listing(c, o, e)
            st = "OK(%d policies)" % len(r.data) if r.status == "OK" else r.status
            if form == "number*": results[name] = r.status
            lines.append("  %-12s exit=%d  %-20s structure: %s%s" % (form, c, st, structure(o),
                         ("  error: " + r.detail) if r.status != "OK" and r.detail and c != 0 else ""))
    lines.append("(* = required form used by inspect; the other forms are diagnostic only)")
    ok = all(v == "OK" for v in results.values())
    lines.append("VERDICT %s: %s" % ("PASS" if ok else "FAIL", ", ".join("%s %s" % kv for kv in results.items())))
    return CL.sanitize("\n".join(lines)), (0 if ok else 1)

def main(argv=None, runner=None):
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0], epilog="Read-only. See the module documentation (this --help) for details.",
                            formatter_class=argparse.RawDescriptionHelpFormatter).parse_args(argv)
    def real(args):
        p = subprocess.run(["gcloud"] + args, capture_output=True, text=True, timeout=120)
        return p.returncode, p.stdout, p.stderr
    try: text, code = run(runner or real)
    except (OSError, subprocess.SubprocessError) as e:
        print("VERDICT FAIL: gcloud could not be run (%s)" % e.__class__.__name__); return 2
    print(text); return code

if __name__ == "__main__":
    sys.exit(main())
