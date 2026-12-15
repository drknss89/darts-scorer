#!/usr/bin/env python3
"""Install the pinned Chromium for the r3.1 probe with main's REVIEWED downloader (fetch_binaries.install), unprivileged.
Usage: python3 -I -S r31_fetch.py <dir holding main's fetch_binaries.py> <main's targets.json> <home>
Only the `chromium` entry is installed, and only if it is exactly the reviewed one (URL, size, sha256, dest).
fetch_binaries verifies the sha256 and size of the download, checks every redirect hop against binary_hosts,
unzips safely, and publishes atomically into <home>/.cache/ms-playwright/chromium-1217.
"""
import sys
WANT = {"name": "chromium", "kind": "zip",
        "url": "https://cdn.playwright.dev/builds/cft/147.0.7727.15/linux64/chrome-linux64.zip",
        "dest": ".cache/ms-playwright/chromium-1217",
        "sha256": "04883e331b31448d6255fa058f0e1c7e8657c004da1f8a1c04eb28855a37ec6c", "size": 178629879}


def main(a):
    if len(a) != 3: print("usage error"); return 2
    sys.path.insert(0, a[0])
    import fetch_binaries as FB
    t = FB.load_targets(a[1])
    ents = [e for e in t.get("binaries") or [] if isinstance(e, dict) and e.get("name") == "chromium"]
    if len(ents) != 1 or any(ents[0].get(k) != v for k, v in WANT.items()):
        print("RESULT: FAIL - chromium entry is not the reviewed one"); return 1
    try: FB.install(ents, FB.load_hosts(t), home=a[2])
    except FB.Bad as e: print("RESULT: %s - %s" % ("FAIL" if e.code == 1 else "NOT VERIFIED", e)); return e.code
    except (OSError, ValueError, KeyError, EOFError) as e:                    # as fetch_binaries' own main: never a pass
        print("RESULT: NOT VERIFIED - %s" % e.__class__.__name__); return 2
    print("RESULT: PASS (pinned chromium installed)"); return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
