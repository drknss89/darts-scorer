#!/usr/bin/env python3
"""Proposed location: .github/ci/check_oidc.py on main (used only by the trusted reusable workflows).

Runs BEFORE any credential exchange. Fetches this job's GitHub OIDC token and checks that its claims are exactly the
context the Workload Identity provider will accept, including the trusted workflow definition that is running
(job_workflow_ref) and that the tools checked out next to it are the same commit (job_workflow_sha == TRUSTED_SHA).
Prints the claims (no secrets), never the token. Exit 1 = stop.

Required environment variables (all must be set; a missing one is a failure, not a pass):
  EXPECT_REPOSITORY_ID, EXPECT_REPOSITORY, EXPECT_EVENTS (comma list), EXPECT_REF (exact),
  EXPECT_ENVIRONMENT, EXPECT_JOB_WORKFLOW_REF, TRUSTED_SHA (git rev-parse HEAD of the trusted checkout)
"""
import base64, json, os, sys, urllib.request

REQUIRED = ["EXPECT_REPOSITORY_ID", "EXPECT_REPOSITORY", "EXPECT_EVENTS", "EXPECT_REF", "EXPECT_ENVIRONMENT",
            "EXPECT_JOB_WORKFLOW_REF", "TRUSTED_SHA"]

def fetch_claims():
    url, tok = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL"), os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
    if not url or not tok: raise SystemExit("STOP: no OIDC token available (job needs permissions: id-token: write)")
    req = urllib.request.Request(url + "&audience=darts-claims-check", headers={"Authorization": "Bearer " + tok})
    jwt = json.load(urllib.request.urlopen(req, timeout=20))["value"]
    part = jwt.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))

def check(c, E):
    missing = [k for k in REQUIRED if not E.get(k)]
    if missing: return ["missing expectation(s): %s" % missing]
    p = []
    def need(ok, msg):
        if not ok: p.append(msg)
    need(c.get("iss") == "https://token.actions.githubusercontent.com", "iss %r" % c.get("iss"))
    need(str(c.get("repository_id")) == E["EXPECT_REPOSITORY_ID"], "repository_id %r" % c.get("repository_id"))
    need(c.get("repository") == E["EXPECT_REPOSITORY"], "repository %r" % c.get("repository"))
    need(c.get("event_name") in [x.strip() for x in E["EXPECT_EVENTS"].split(",")], "event_name %r" % c.get("event_name"))
    need(c.get("ref") == E["EXPECT_REF"], "ref %r vs %r" % (c.get("ref"), E["EXPECT_REF"]))
    need(c.get("environment") == E["EXPECT_ENVIRONMENT"], "environment %r vs %r" % (c.get("environment"), E["EXPECT_ENVIRONMENT"]))
    need(c.get("job_workflow_ref") == E["EXPECT_JOB_WORKFLOW_REF"], "job_workflow_ref %r" % c.get("job_workflow_ref"))
    need(c.get("job_workflow_sha") == E["TRUSTED_SHA"], "job_workflow_sha %r != trusted tools %r" % (c.get("job_workflow_sha"), E["TRUSTED_SHA"]))
    need(c.get("runner_environment") == "github-hosted", "runner_environment %r" % c.get("runner_environment"))
    return p

if __name__ == "__main__":
    claims = fetch_claims()
    print(json.dumps({k: claims.get(k) for k in ("iss", "repository", "repository_id", "ref", "event_name", "environment",
                                                 "job_workflow_ref", "job_workflow_sha", "sha", "run_id", "runner_environment")}, indent=1))
    problems = check(claims, os.environ)
    if problems:
        print("STOP: OIDC claims do not match the expected context:\n  " + "\n  ".join(problems)); sys.exit(1)
    print("OIDC claims match (issuer, repository, event, ref, environment, trusted workflow definition and commit).")
