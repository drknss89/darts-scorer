"""Test-only evaluator for the Workload Identity attribute conditions this proposal writes (a small CEL subset:
assertion.<claim> == / != 'string', `in [...]`, &&, ||, parentheses). It refuses anything outside that subset, so a
condition that cannot be evaluated here fails the tests instead of being skipped."""
import re

TOKEN = re.compile(r"\s*(?:(\(|\)|&&|\|\||==|!=|\[|\]|,|in\b)|'([^'\\]*)'|assertion\.([a-z_]+))")

def tokens(s):
    i, out = 0, []
    s = s.strip()
    while i < len(s):
        m = TOKEN.match(s, i)
        if not m or m.end() == i: raise ValueError("unsupported CEL near %r" % s[i:i + 30])
        op, lit, claim = m.groups()
        out.append(("op", op) if op else ("lit", lit) if lit is not None else ("claim", claim))
        i = m.end()
        while i < len(s) and s[i] == " ": i += 1
    return out

def evaluate(cond, claims):
    t = tokens(cond); pos = [0]
    def peek(): return t[pos[0]] if pos[0] < len(t) else (None, None)
    def take(kind=None, val=None):
        k, v = peek()
        if (kind and k != kind) or (val and v != val): raise ValueError("expected %s %s, got %s %s" % (kind, val, k, v))
        pos[0] += 1; return v
    def value():
        k, v = peek()
        if k == "claim": take(); return claims.get(v)
        if k == "lit": take(); return v
        if v == "[":
            take(); items = [take("lit")]
            while peek()[1] == ",": take(); items.append(take("lit"))
            take("op", "]"); return items
        raise ValueError("value expected")
    def atom():
        if peek()[1] == "(":
            take(); r = disj(); take("op", ")"); return r
        left = value(); op = take("op")
        right = value()
        if op == "==": return left == right
        if op == "!=": return left != right
        if op == "in": return left in right
        raise ValueError(op)
    def conj():
        r = atom()
        while peek()[1] == "&&": take(); r = atom() and r
        return r
    def disj():
        r = conj()
        while peek()[1] == "||": take(); r = conj() or r
        return r
    r = disj()
    if pos[0] != len(t): raise ValueError("trailing tokens")
    return bool(r)
