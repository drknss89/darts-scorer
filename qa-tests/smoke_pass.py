import sys

# Standalone deterministic control; no candidate code or harness imports.
if sum((1, 2)) == 3:
    print('PASS synthetic arithmetic control', flush=True)
    print('TOTAL 1/1 PASS', flush=True)
    sys.exit(0)
print('FAIL synthetic arithmetic control', flush=True)
sys.exit(1)
