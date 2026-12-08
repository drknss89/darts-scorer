#!/usr/bin/env python3
"""Owner-only, READ-ONLY count of user-managed keys on EVERY service account in STG, SEC and LIVE (revision 20).
Safe to paste.

  python3 proposals/infra/inspect/sa_key_counts.py
  python3 proposals/infra/inspect/sa_key_counts.py --help

For each project: list all service accounts, then list each account's user-managed keys. Fail closed:
  * if the account list, or ANY account's key list, cannot be read (permission, API, malformed output), the project
    is UNVERIFIED and its count is printed as UNKNOWN - never as 0;
  * a listing that is not a JSON list, or an entry without a name, is malformed (UNVERIFIED).
Accounts are shown only as labels: github-* names (this plan's own), "Firebase Admin SDK", the Google default accounts
("App Engine default", "Compute Engine default") or "other account #n". Key ids and e-mail addresses are never printed.
Exit 0: every project complete and 0 keys; 1: complete, at least one user-managed key (listed by label, count and
age); 2: at least one project UNVERIFIED. Changes nothing.
"""
import argparse, datetime, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(HERE, "..", "setup"), HERE]
import darts_infra as D, checks_lib as CL

TARGETS = [("STG", D.PROJECTS["stg"][0]), ("SEC", D.PROJECTS["sec"][0]), ("LIVE", D.PROD[0])]

def label(email, i):
    local = email.split("@")[0]
    if local.startswith("github-"): return local
    if local.startswith("firebase-adminsdk-"): return "Firebase Admin SDK"
    if email.endswith("@appspot.gserviceaccount.com"): return "App Engine default"
    if re.match(r"^\d+-compute@developer\.gserviceaccount\.com$", email): return "Compute Engine default"
    return "other account #%d" % i

def age_days(ts, now):
    try: return (now - datetime.datetime.fromisoformat((ts or "").replace("Z", "+00:00"))).days
    except ValueError: return None

def count(g, now=None):
    now = now or datetime.datetime.now(datetime.timezone.utc)
    lines, any_key, incomplete = [], False, False
    for name, pid in TARGETS:
        r = g.read("iam", "service-accounts", "list", "--project", pid, kind="list")
        if not r.ok or any(not isinstance(x, dict) or not isinstance(x.get("email"), str) for x in r.data):
            lines.append("%s: UNVERIFIED - service-account list not readable (%s); keys UNKNOWN" % (name, r.status if not r.ok else "malformed"))
            incomplete = True; continue
        total, bad, found = 0, [], []
        others = 0
        for x in sorted(r.data, key=lambda y: y["email"]):
            e = x["email"]
            lab = label(e, others + 1)
            if lab.startswith("other account"): others += 1
            k = g.read("iam", "service-accounts", "keys", "list", "--iam-account", e, "--project", pid, "--managed-by=user", kind="list")
            if not k.ok or any(not isinstance(y, dict) or not isinstance(y.get("name"), str) for y in k.data):
                bad.append(lab); continue
            if k.data:
                total += len(k.data)
                ages = sorted(a for a in (age_days(y.get("validAfterTime"), now) for y in k.data) if a is not None)
                dis = sum(1 for y in k.data if y.get("disabled") is True)
                found.append("%s: %d key(s)%s%s" % (lab, len(k.data), (", %d disabled" % dis) if dis else "",
                                                    (", ages in days %s" % ages) if ages else ""))
        if bad:
            incomplete = True
            lines.append("%s: UNVERIFIED - %d of %d accounts' key lists not readable (%s); keys UNKNOWN (at least %d)"
                         % (name, len(bad), len(r.data), ", ".join(bad), total))
        else:
            lines.append("%s: %d service accounts, user-managed keys: %d" % (name, len(r.data), total))
        if total: any_key = True
        lines += ["  " + f for f in found]
    code = 2 if incomplete else (1 if any_key else 0)
    lines.append("RESULT: %s" % {0: "complete, no user-managed keys", 1: "complete, user-managed keys present (see above)",
                                 2: "INCOMPLETE - some counts UNKNOWN (never treated as 0)"}[code])
    return CL.sanitize("\n".join(lines)), code

def main(argv=None, g=None):
    argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                            epilog="Read-only. Full description: the module documentation.").parse_args(argv)
    if g is None:
        def real(args):
            p = subprocess.run(["gcloud"] + args, capture_output=True, text=True, timeout=180)
            return p.returncode, p.stdout, p.stderr
        g = D.Gcloud(real)
    try: text, code = count(g)
    except (OSError, subprocess.SubprocessError) as e:
        print("RESULT: INCOMPLETE - gcloud could not be run (%s)" % e.__class__.__name__); return 2
    print(text); return code

if __name__ == "__main__":
    sys.exit(main())
