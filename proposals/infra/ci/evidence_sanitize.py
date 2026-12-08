#!/usr/bin/env python3
"""Proposed location: .github/ci/evidence_sanitize.py on main (revision 23). Run by the RUNNER user (trusted code)
after every sandbox process has been killed. Copies only text evidence (logs, summary.json, the prepare outputs) into
<out>, redacting e-mail addresses outside example.com and web API keys; any credential-like value (tokens, private
keys, JWTs, OAuth access tokens) is redacted AND fails the step, because it means isolation leaked.

  evidence_sanitize.py <src-dir> <out-dir> [--max-bytes N]     exit 0 clean, 1 credential-like content found, 2 error
"""
import os, re, sys

HARD = [("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})")),
        ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
        ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
        ("google-oauth", re.compile(r"\bya29\.[A-Za-z0-9_-]{20,}")),
        ("npm-token", re.compile(r"\bnpm_[A-Za-z0-9]{30,}"))]
SOFT = [("api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b")),
        ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@(?!example\.com\b|example\.org\b|test\.invalid\b)[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"))]
TEXT = (".log", ".json", ".txt", ".md")
VERBATIM = ("package-lock.json", "requirements.txt")   # reviewed byte-for-byte: never altered, only scanned

def sanitize(text):
    hard, soft = 0, 0
    for kind, rx in HARD:
        text, n = rx.subn("[REDACTED:%s]" % kind, text); hard += n
    for kind, rx in SOFT:
        text, n = rx.subn("[REDACTED:%s]" % kind, text); soft += n
    return text, hard, soft

def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) < 2: print(__doc__); return 2
    src, out = argv[0], argv[1]; mx = int(argv[argv.index("--max-bytes") + 1]) if "--max-bytes" in argv else 2_000_000
    if os.path.exists(out): print("STOP: output exists"); return 2
    os.makedirs(out)
    H = S = files = 0
    for root, dirs, names in os.walk(src):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]
        for n in sorted(names):
            if not n.endswith(TEXT): continue
            p = os.path.join(root, n)
            if os.path.islink(p): continue
            with open(p, "rb") as f: raw = f.read()
            rel = os.path.relpath(p, src); dst = os.path.join(out, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if n.endswith(VERBATIM):
                _, h, _s = sanitize(raw.decode("utf-8", "replace"))
                if h == 0:
                    with open(dst, "wb") as f: f.write(raw)
                H += h; files += 1; continue
            t = raw[-mx:].decode("utf-8", "replace")
            t, h, s = sanitize(t)
            with open(dst, "w") as f: f.write(("[truncated to the last %d bytes]\n" % mx if len(raw) > mx else "") + t)
            H += h; S += s; files += 1
    print("evidence: %d file(s); redacted %d e-mail/API-key value(s); credential-like values: %d" % (files, S, H))
    if files == 0: print("STOP: no evidence files"); return 2
    return 1 if H else 0

if __name__ == "__main__":
    sys.exit(main())
