#!/usr/bin/env python3
"""Before any credential exchange: fetch a GitHub OIDC token for this job and check its claims match the only context
the SEC Workload Identity provider accepts. Prints the claims, never the token. Exit 1 = stop."""
import base64, json, os, sys, urllib.request
url, tok = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
if not url or not tok: sys.exit("STOP: no OIDC token available (id-token: write missing?)")
req = urllib.request.Request(url + "&audience=sec-claims-check", headers={"Authorization": "Bearer " + tok})
jwt = json.load(urllib.request.urlopen(req, timeout=20))["value"]
p = jwt.split(".")[1]; c = json.loads(base64.urlsafe_b64decode(p + "=" * (-len(p) % 4)))
want = {"iss": "https://token.actions.githubusercontent.com", "repository_id": os.environ["EXPECT_REPOSITORY_ID"],
        "repository": os.environ["EXPECT_REPOSITORY"], "ref": os.environ["EXPECT_REF"], "event_name": os.environ["EXPECT_EVENT"]}
show = {k: c.get(k) for k in ("iss", "aud", "sub", "repository", "repository_id", "ref", "event_name", "sha", "workflow_ref", "runner_environment")}
print(json.dumps(show, indent=1))
bad = [f"{k}: got {c.get(k)!r}, expected {v!r}" for k, v in want.items() if str(c.get(k)) != v]
if bad: print("STOP: OIDC claims do not match the SEC deploy context:\n  " + "\n  ".join(bad)); sys.exit(1)
print("OIDC claims match the SEC deploy context (issuer, repository id, branch, event).")
