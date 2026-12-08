#!/usr/bin/env python3
"""Proposed location: .github/ci/hosting_deploy.py on main (run only by trusted-stg-hosting.yml).

Firebase Hosting deploy through the Hosting REST API with the standard library only, so the short-lived token is
never handed to an npm dependency tree (firebase-tools) or to the caller branch's build scripts.

  hosting_deploy.py deploy   --site S --channel C --dir DIR --config firebase.stg.json --message M --out result.json
  hosting_deploy.py rollback --site S --channel C --version sites/S/versions/V --expect-current sites/S/versions/X
  hosting_deploy.py rollback-previous --site S --channel C     (revision 6: re-release the version that was live
      before the current one, found from the channel's own release history; used for the rollback proof H4)
Targets are an explicit allowlist below (site -> channel -> TTL). An existing preview channel is required (it is
updated in place, never created, so the existing channel is preserved); the live channel always exists.
ACCESS_TOKEN comes from the environment and is sent only to *.googleapis.com hosts on the allowlist.
"""
import argparse, gzip, hashlib, io, json, os, re, sys, urllib.error, urllib.parse, urllib.request

TARGETS = {"darts-scorer-staging": {"live": None, "security-v1": "1209600s"}}   # 14 days, as today
API = "https://firebasehosting.googleapis.com/v1beta1"
TOKEN_HOSTS = {"firebasehosting.googleapis.com", "upload-firebasehosting.googleapis.com"}

class Stop(Exception): pass

def _base():
    tb = os.environ.get("HOSTING_TEST_BASE", "")
    if tb:
        if not re.fullmatch(r"http://127\.0\.0\.1:\d+", tb): raise Stop("HOSTING_TEST_BASE must be http://127.0.0.1:<port>")
        return tb
    return API

def call(method, url, body=None, ctype="application/json"):
    host = urllib.parse.urlparse(url).hostname
    test = os.environ.get("HOSTING_TEST_BASE", "")
    if host not in TOKEN_HOSTS and not (test and url.startswith(test)):
        raise Stop("refusing to send the token to %s" % host)
    data = json.dumps(body).encode() if isinstance(body, (dict, list)) else body
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Authorization": "Bearer " + os.environ["ACCESS_TOKEN"], "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read(); return r.status, (json.loads(raw) if raw.strip() else {})
    except urllib.error.HTTPError as e: return e.code, {}
    except ValueError: return -1, {}
    except (urllib.error.URLError, OSError): return 0, {}

def need(code, what, ok=(200,)):
    if code not in ok: raise Stop("%s returned HTTP %s" % (what, code))

def check_target(site, channel):
    if site not in TARGETS or channel not in TARGETS[site]: raise Stop("%s/%s is not an allowed target" % (site, channel))

def headers_from(config_path, site):
    with open(config_path) as f: h = json.load(f)["hosting"]
    if h.get("site") != site: raise Stop("config targets site %r, not %r" % (h.get("site"), site))
    if "predeploy" in h or "rewrites" in h or "redirects" in h: raise Stop("config contains unsupported keys")
    return [{"glob": x["source"], "headers": {y["key"]: y["value"] for y in x["headers"]}} for x in h.get("headers", [])]

def files_of(d):
    out = {}
    for root, dirs, names in os.walk(d):
        for n in names:
            p = os.path.join(root, n)
            if os.path.islink(p): raise Stop("symlink in site folder: %s" % p)
            rel = "/" + os.path.relpath(p, d).replace(os.sep, "/")
            buf = io.BytesIO()
            with gzip.GzipFile(fileobj=buf, mode="wb", mtime=0) as gz, open(p, "rb") as f: gz.write(f.read())
            data = buf.getvalue(); out[rel] = (hashlib.sha256(data).hexdigest(), data)
    if not out: raise Stop("site folder is empty")
    return out

def current_release(site, channel):
    code, ch = call("GET", "%s/sites/%s/channels/%s" % (_base(), site, channel))
    if code == 404: raise Stop("channel %s/%s does not exist; it is never created implicitly" % (site, channel))
    need(code, "reading channel")
    return ch.get("release", {}).get("version", {}).get("name"), ch.get("url")

def deploy(a):
    check_target(a.site, a.channel)
    hdrs = headers_from(a.config, a.site); files = files_of(a.dir)
    prev, url = current_release(a.site, a.channel)
    code, v = call("POST", "%s/sites/%s/versions" % (_base(), a.site), {"config": {"headers": hdrs}, "labels": {"deployed-by": "github-actions"}})
    need(code, "creating version"); vname = v.get("name", "")
    if not vname.startswith("sites/%s/versions/" % a.site): raise Stop("unexpected version name")
    code, pop = call("POST", "%s/%s:populateFiles" % (_base(), vname), {"files": {p: h for p, (h, _) in files.items()}})
    need(code, "populating files")
    up = pop.get("uploadUrl", ""); req = pop.get("uploadRequiredHashes", [])
    byhash = {h: d for h, d in files.values()}
    if any(h not in byhash for h in req): raise Stop("server asked for an unknown file hash")
    for h in req:
        code, _ = call("POST", "%s/%s" % (up, h), byhash[h], "application/octet-stream"); need(code, "uploading a file")
    code, fin = call("PATCH", "%s/%s?updateMask=status" % (_base(), vname), {"status": "FINALIZED"})
    need(code, "finalizing");
    if fin.get("status") != "FINALIZED": raise Stop("version not finalized")
    ttl = TARGETS[a.site][a.channel]
    if ttl:
        code, _ = call("PATCH", "%s/sites/%s/channels/%s?updateMask=ttl" % (_base(), a.site, a.channel), {"ttl": ttl}); need(code, "setting channel TTL")
    code, rel = call("POST", "%s/sites/%s/channels/%s/releases?versionName=%s" % (_base(), a.site, a.channel, urllib.parse.quote(vname, safe="")),
                     {"message": a.message[:500]})
    need(code, "releasing")
    now, url = current_release(a.site, a.channel)
    if now != vname: raise Stop("channel does not serve the new version after release")
    res = {"site": a.site, "channel": a.channel, "previous_version": prev, "version": vname, "url": url, "files": len(files)}
    with open(a.out, "w") as f: json.dump(res, f)
    print(json.dumps(res))

def rollback(a):
    check_target(a.site, a.channel)
    if not a.version.startswith("sites/%s/versions/" % a.site): raise Stop("version belongs to another site")
    now, _ = current_release(a.site, a.channel)
    if a.expect_current and now != a.expect_current: raise Stop("channel now serves %s, not the expected %s" % (now, a.expect_current))
    code, v = call("GET", "%s/%s" % (_base(), a.version)); need(code, "reading version")
    if v.get("status") != "FINALIZED": raise Stop("version is not FINALIZED")
    code, _ = call("POST", "%s/sites/%s/channels/%s/releases?versionName=%s" % (_base(), a.site, a.channel, urllib.parse.quote(a.version, safe="")),
                   {"message": "rollback to %s" % a.version}); need(code, "releasing rollback")
    now, _ = current_release(a.site, a.channel)
    if now != a.version: raise Stop("rollback not effective")
    print("rolled back %s/%s to %s" % (a.site, a.channel, a.version))

def previous_version(site, channel):
    """(current, previous) from the channel's release history (newest first). Needs only firebasehosting.sites.get."""
    now, _ = current_release(site, channel)
    code, d = call("GET", "%s/sites/%s/channels/%s/releases?pageSize=20" % (_base(), site, channel)); need(code, "listing releases")
    for r in d.get("releases", []):
        v = (r.get("version") or {}).get("name")
        if v and v != now and r.get("type", "DEPLOY") in ("DEPLOY", "ROLLBACK"):
            if not v.startswith("sites/%s/versions/" % site): raise Stop("release history names another site")
            return now, v
    raise Stop("no earlier version in the channel's recent release history")

def rollback_previous(a):
    check_target(a.site, a.channel)
    now, prev = previous_version(a.site, a.channel)
    a.version, a.expect_current = prev, now
    rollback(a)
    res = {"site": a.site, "channel": a.channel, "rolled_back_from": now, "version": prev}
    if getattr(a, "out", None):
        with open(a.out, "w") as f: json.dump(res, f)
    print(json.dumps(res))

def main(argv=None):
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("deploy"); r = sub.add_parser("rollback"); rp = sub.add_parser("rollback-previous")
    for p in (d, r, rp): p.add_argument("--site", required=True); p.add_argument("--channel", required=True)
    rp.add_argument("--out")
    d.add_argument("--dir", required=True); d.add_argument("--config", required=True)
    d.add_argument("--message", required=True); d.add_argument("--out", required=True)
    r.add_argument("--version", required=True); r.add_argument("--expect-current", required=True)
    a = ap.parse_args(argv)
    try: {"deploy": deploy, "rollback": rollback, "rollback-previous": rollback_previous}[a.cmd](a); return 0
    except Stop as e: print("STOP:", e); return 1

if __name__ == "__main__":
    sys.exit(main())
