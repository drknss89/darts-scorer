#!/usr/bin/env python3
"""Owner-only, READ-ONLY diagnosis of the IAM deny-policy listing (revision 7). Safe to paste: e-mail addresses are
masked and no policy content is printed (only counts).

  python3 proposals/infra/inspect/diagnose_deny.py

For each Darts project it tries the documented gcloud form with the project NUMBER, plus the project-ID form and the
URL-encoded form (the REST API's notation), and classifies each answer:
  OK(n policies) | EMPTY_UNCONFIRMED | MALFORMED | API_DISABLED | PERMISSION_DENIED | SYNTAX |
  UNSUPPORTED_RESOURCE | UNAUTHENTICATED | OTHER
It also reports whether iam.googleapis.com is enabled in that project (services list, read-only).
No form is treated as a pass unless gcloud exits 0 with a JSON list or with its explicit 'Listed 0 items.' notice.
"""
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "setup"))
import darts_infra as D

TARGETS = [("STG", D.PROJECTS["stg"]), ("SEC", D.PROJECTS["sec"]), ("LIVE", D.PROD)]
MASK = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+")

def classify(code, out, err):
    if code != 0:
        last = (err or "").strip().splitlines()[-1] if (err or "").strip() else "exit %d" % code
        return D.deny_category(err), MASK.sub("<email>", last)[:180]
    if not (out or "").strip():
        return ("OK(0 policies)", "empty output with 'Listed 0 items.'") if re.search(r"Listed 0 items", err or "") else ("EMPTY_UNCONFIRMED", "exit 0, no output, no notice")
    try: d = json.loads(out)
    except ValueError: return "MALFORMED", "unparseable output"
    return ("OK(%d policies)" % len(d), "") if isinstance(d, list) else ("MALFORMED", "not a JSON list")

def run(runner):
    lines = []
    for name, (pid, num) in TARGETS:
        code, out, err = runner(["services", "list", "--enabled", "--project", pid, "--filter=config.name=iam.googleapis.com", "--format=value(config.name)"])
        api = "unknown (exit %d)" % code if code else ("enabled" if "iam.googleapis.com" in out else "NOT enabled")
        lines.append("%s (%s): iam.googleapis.com %s" % (name, pid, api))
        for form, ap in (("number", "cloudresourcemanager.googleapis.com/projects/%s" % num),
                         ("project id", "cloudresourcemanager.googleapis.com/projects/%s" % pid),
                         ("url-encoded", "cloudresourcemanager.googleapis.com%%2Fprojects%%2F%s" % num)):
            c, o, e = runner(["iam", "policies", "list", "--attachment-point=" + ap, "--kind=denypolicies", "--format=json"])
            cat, why = classify(c, o, e)
            lines.append("  %-12s exit=%d  %-20s %s" % (form, c, cat, why))
    return "\n".join(lines)

def main(runner=None):
    def real(args):
        p = subprocess.run(["gcloud"] + args, capture_output=True, text=True, timeout=120)
        return p.returncode, p.stdout, p.stderr
    print(run(runner or real)); return 0

if __name__ == "__main__":
    sys.exit(main())
