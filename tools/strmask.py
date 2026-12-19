"""APP-02.7 item 1: lossless JS lexer for index.html inline scripts; every changed character must lie inside a string
literal / template static part, and the token streams with string contents masked must be identical."""
import sys, re, difflib, json
def scripts(html):
    out = []
    for m in re.finditer(r"<script(?:\s[^>]*)?>(.*?)</script>", html, re.S): out.append((m.start(1), m.end(1)))
    return out
REGEX_PREV = set("(,=:[!&|?{};+-*%<>~^") | {""}
KW_BEFORE_REGEX = {"return", "typeof", "instanceof", "in", "of", "new", "delete", "void", "throw", "case", "do", "else"}
def lex(src, base=0):
    """-> list of (kind, start, end) covering src exactly. kinds: str, tstatic, code, comment, regex, ws."""
    toks = []; i = 0; n = len(src); last_sig = ""
    stack = []      # template nesting: brace depth inside ${...}
    depth = 0
    def push(k, a, b):
        nonlocal last_sig
        toks.append((k, base + a, base + b))
        if k not in ("ws", "comment"): last_sig = src[a:b]
    while i < n:
        c = src[i]
        if stack and c == "}" and depth == stack[-1]:
            stack.pop(); push("code", i, i + 1); i = template_body(src, i + 1, toks, base, stack, push, depth); continue
        if c in " \t\r\n": j = i
        if c in " \t\r\n":
            while j < n and src[j] in " \t\r\n": j += 1
            push("ws", i, j); i = j; continue
        if src.startswith("//", i): j = src.find("\n", i); j = n if j < 0 else j; push("comment", i, j); i = j; continue
        if src.startswith("/*", i): j = src.index("*/", i + 2) + 2; push("comment", i, j); i = j; continue
        if c in "'\"":
            j = i + 1
            while src[j] != c:
                if src[j] == "\\": j += 1
                if src[j] == "\n": raise SystemExit("unterminated string at %d" % (base + i))
                j += 1
            push("code", i, i + 1); push("str", i + 1, j); push("code", j, j + 1); i = j + 1; continue
        if c == "`":
            push("code", i, i + 1); i = template_body(src, i + 1, toks, base, stack, push, depth); continue
        if c == "/":
            prev = last_sig
            if prev == "" or prev[-1] in REGEX_PREV or prev in KW_BEFORE_REGEX:
                j = i + 1; cls = False
                while True:
                    ch = src[j]
                    if ch == "\\": j += 2; continue
                    if ch == "\n": raise SystemExit("bad regex at %d" % (base + i))
                    if ch == "[": cls = True
                    elif ch == "]": cls = False
                    elif ch == "/" and not cls: break
                    j += 1
                j += 1
                while j < n and (src[j].isalnum()): j += 1
                push("regex", i, j); i = j; continue
        if c == "{": depth += 1
        if c == "}": depth -= 1
        m = re.compile(r"[A-Za-z_$][\w$]*|\d[\w.]*|=>|===|!==|==|!=|<=|>=|&&|\|\||\?\?|\?\.|\.\.\.|\*\*|.").match(src, i)
        push("code", i, m.end()); i = m.end()
    return toks
def template_body(src, j, toks, base, stack, push, depth):
    a = j
    while True:
        ch = src[j]
        if ch == "\\": j += 2; continue
        if ch == "`": push("tstatic", a, j); push("code", j, j + 1); return j + 1
        if src.startswith("${", j):
            push("tstatic", a, j); push("code", j, j + 2); stack.append(depth); return j + 2
        j += 1
def analyze(path):
    html = open(path, encoding="utf-8").read(); toks = []
    for a, b in scripts(html): toks += lex(html[a:b], a)
    return html, toks
def masked(html, toks):
    return [(k, "S" if k in ("str", "tstatic") else html[a:b]) for k, a, b in toks if k not in ("ws", "comment")]
def in_string(toks, a, b):
    """every char of [a,b) inside str/tstatic tokens; an empty range (insertion point) must be inside or at the edge of one."""
    if a == b: return any(k in ("str", "tstatic") and s <= a <= e for k, s, e in toks)
    cov = [(s, e) for k, s, e in toks if k in ("str", "tstatic") and e > a and s < b]
    cov.sort(); pos = a
    for s, e in cov:
        if s > pos: return False
        pos = max(pos, e)
    return pos >= b
base, cand = sys.argv[1], sys.argv[2]
hb, tb = analyze(base); hc, tc = analyze(cand)
res = {"lossless_base": "".join(hb[a:b] for _, a, b in tb) == "".join(hb[a:b] for a2, b2 in scripts(hb) for a, b in [(a2, b2)]),
       "lossless_cand": "".join(hc[a:b] for _, a, b in tc) == "".join(hc[a:b] for a2, b2 in scripts(hc) for a, b in [(a2, b2)])}
def gaps(toks):
    g = []
    for (k1, a1, b1), (k2, a2, b2) in zip(toks, toks[1:]):
        if b1 != a2: g.append([b1, a2])
    return g[:5]
res["gaps_base"], res["gaps_cand"] = gaps(tb), gaps(tc)
res["tokens_base"], res["tokens_cand"] = len(tb), len(tc)
res["masked_identical"] = masked(hb, tb) == masked(hc, tc)
lb, lc = hb.splitlines(True), hc.splitlines(True)
offb = [0]; [offb.append(offb[-1] + len(l)) for l in lb]
offc = [0]; [offc.append(offc[-1] + len(l)) for l in lc]
bad = []; nchg = 0
for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, lb, lc, autojunk=False).get_opcodes():
    if op == "equal": continue
    A, B = "".join(lb[i1:i2]), "".join(lc[j1:j2]); ab, cb = offb[i1], offc[j1]
    for op2, a1, a2, b1, b2 in difflib.SequenceMatcher(None, A, B, autojunk=False).get_opcodes():
        if op2 == "equal": continue
        nchg += 1
        if not (in_string(tb, ab + a1, ab + a2) and in_string(tc, cb + b1, cb + b2)): bad.append([op2, ab + a1, ab + a2, cb + b1, cb + b2, A[a1:a2][:60], B[b1:b2][:60]])
res["changed_ranges"] = nchg; res["ranges_outside_strings"] = bad
outside_scripts = lambda h: re.sub(r"(<script(?:\s[^>]*)?>).*?(</script>)", r"\1\2", h, flags=re.S)
res["non_script_html_identical"] = outside_scripts(hb) == outside_scripts(hc)
print(json.dumps(res, indent=1))
ok = res["lossless_base"] and res["lossless_cand"] and res["masked_identical"] and not bad and res["non_script_html_identical"] and nchg > 0
print("RESULT", "PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
