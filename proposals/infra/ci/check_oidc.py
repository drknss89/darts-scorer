#!/usr/bin/env python3
"""Proposed location: .github/ci/check_oidc.py (STG/SEC rules/verify workflows; the SEC Hosting workflow keeps its own
.github/sec/check_oidc.py unchanged).

Before any credential exchange: fetch this job's GitHub OIDC token and check that its claims are exactly the context
the Workload Identity provider will accept. Prints the claims (no secrets), never the token. Exit 1 = stop.

Environment variables:
  EXPECT_REPOSITORY_ID, EXPECT_REPOSITORY   required
  EXPECT_EVENTS        comma list, e.g. "push" or "workflow_dispatch,schedule"
  EXPECT_REF           exact ref, or a prefix ending in "/*" (e.g. "refs/heads/staging/*")
  EXPECT_ENVIRONMENT   GitHub environment name the job runs in (required: every new provider keys on it)
"""
import base64, json, os, sys, urllib.request

url, tok = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
if not url or not tok:
    sys.exit("STOP: no OIDC token available (job needs permissions: id-token: write)")
req = urllib.request.Request(url + "&audience=darts-claims-check", headers={"Authorization": "Bearer " + tok})
jwt = json.load(urllib.request.urlopen(req, timeout=20))["value"]
part = jwt.split(".")[1]
c = json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))
del jwt, tok

show = {k: c.get(k) for k in ("iss", "sub", "repository", "repository_id", "ref", "event_name", "environment",
                              "sha", "workflow_ref", "runner_environment")}
print(json.dumps(show, indent=1))

E = os.environ
problems = []
def need(cond, msg):
    if not cond: problems.append(msg)

need(c.get("iss") == "https://token.actions.githubusercontent.com", f"iss {c.get('iss')!r}")
need(str(c.get("repository_id")) == E["EXPECT_REPOSITORY_ID"], f"repository_id {c.get('repository_id')!r}")
need(c.get("repository") == E["EXPECT_REPOSITORY"], f"repository {c.get('repository')!r}")
need(c.get("event_name") in [x.strip() for x in E["EXPECT_EVENTS"].split(",")], f"event_name {c.get('event_name')!r}")
ref = E["EXPECT_REF"]
need(c.get("ref", "").startswith(ref[:-1]) if ref.endswith("/*") else c.get("ref") == ref, f"ref {c.get('ref')!r} vs {ref!r}")
need(c.get("environment") == E["EXPECT_ENVIRONMENT"], f"environment {c.get('environment')!r} vs {E['EXPECT_ENVIRONMENT']!r}")
need(c.get("runner_environment") == "github-hosted", f"runner_environment {c.get('runner_environment')!r}")

if problems:
    print("STOP: OIDC claims do not match the expected context:\n  " + "\n  ".join(problems))
    sys.exit(1)
print("OIDC claims match (issuer, repository id, event, ref, environment, GitHub-hosted runner).")
