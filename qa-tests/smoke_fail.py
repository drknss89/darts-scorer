import sys

# Deliberately false assertion; must never be reported as PASS.
if sum((1, 2)) != 4:
    print('FAIL synthetic arithmetic control', flush=True)
    sys.exit(1)
print('PASS synthetic arithmetic control', flush=True)
print('TOTAL 1/1 PASS', flush=True)
sys.exit(0)
