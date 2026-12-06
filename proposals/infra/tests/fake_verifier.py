"""Test stand-in for `gh attestation verify`: accepts a file only if its sha256 is in the list the mock "signed" with
the trusted workflow identity (FAKE_SIGNED file). Used only when RULES_TEST_BASE points at 127.0.0.1."""
import hashlib, os, sys
signed = set(open(os.environ["FAKE_SIGNED"]).read().split()) if os.path.exists(os.environ.get("FAKE_SIGNED", "")) else set()
sys.exit(0 if hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest() in signed else 1)
