import sys, io, json, time, contextlib, re, os, signal
sys.path[:0] = ["/content/pkg5", "/content/pkg5/study"]      # where the package and laws_synth.py were unpacked
import numpy as np; np.product = np.prod; np.object = object; np.float = float; np.int = int; np.bool = np.bool_; np.str = str; np.NaN = np.nan; np.Inf = np.inf      # names TaCLe needs and newer numpy dropped
import pandas as pd, laws_synth as S, mlcodec_auto as ma
def limit(f, s=40):
    def h(*a): raise TimeoutError
    signal.signal(signal.SIGALRM, h); signal.alarm(s); a = time.time()
    try:
        with contextlib.redirect_stdout(io.StringIO()): r = f()
    except TimeoutError: r = "time"
    except Exception as e: r = "error %s %s" % (type(e).__name__, str(e)[:80])
    finally: signal.alarm(0)
    return r, time.time() - a
def ours(t, n):
    L = ma.laws({k: v[:n] for k, v in t.items()}); return [(frozenset(q.inputs) | {q.target}, str(q)) for q in L]
def tacle(t, n):
    from tacle import learn_from_cells
    import tacle.workflow as W
    def order(C):                                     # its own ordering loops for ever when a needed template is absent: a plain topological sort
        out, left = [], list(C); names = set(C)
        while left:
            go = [c for c in left if (c.depends_on() & names) <= set(out)] or left[:1]; out += go; left = [c for c in left if c not in go]
        return out
    W.order_templates = order
    from tacle.core import template as M              # only its formulas between columns; with all templates one table takes over a minute
    temps = [M.Equal(), M.Permutation(), M.Series(), M.Projection(), M.Product(), M.Diff(), M.PercentualDiff(), M.RunningTotal()] + M.Aggregate.instances()
    k = list(t); cells = [[float(t[c][i]) for c in k] for i in range(n)]; out = []
    from tacle.detect import get_type_data, detect_table_ranges
    from tacle.convert import get_tables
    data = np.array(cells, dtype=object); td = get_type_data(data, True); tabs = get_tables(data, td, detect_table_ranges(td, orientation="vertical"))
    for q in tabs: q.blocks = [b for b in q.blocks if "vertical" in str(b)]      # else all 120 rows are tried as columns too
    for c in learn_from_cells(cells, templates=temps, orientation="vertical", tables=tabs):
        s = str(c); ids = set()
        for a, b in re.findall(r"\(\d+:\d+, (\d+):(\d+)\)", s): ids |= set(range(int(a), int(b)))
        out.append((frozenset(k[i] for i in ids), s))
    return out
def virt(t, n):
    import virtual
    os.makedirs("/content/vt%d" % os.getpid(), exist_ok=True); os.chdir("/content/vt%d" % os.getpid()); k = list(t)
    F = virtual.train(pd.DataFrame({c: t[c][:n].astype(float) for c in k})); out = []
    for f in F:                                   # a regression counts as a law when half of the rows agree within 2 units of the last digit
        m = f["models"].get("sparse-lr")
        if not m: continue
        c = m["coeffs"]; y = t[f["target-name"]][:n].astype(float); p = m["intercept"] + sum(q["coeff"] * t[q["col-name"]][:n].astype(float) for q in c)
        d = next((d for d in range(7) if np.allclose(np.round(y, d), y, rtol=0, atol=1e-12)), None); u = 1e-6 * y.std() if d is None else 10.0 ** -d
        if np.mean(np.abs(y - p) <= 2 * u) >= 0.5: out.append((frozenset([f["target-name"]] + [q["col-name"] for q in c]), "%s = %.6g + %s" % (f["target-name"], m["intercept"], " + ".join("%.6g*%s" % (q["coeff"], q["col-name"]) for q in c))))
    return out
if __name__ == "__main__":
    if sys.argv[1] == "look":
        r = np.random.default_rng(5)
        for fam in ("sum2", "product"):
            t, w = S.table_case(r, fam, "2", 0); k = sorted(t, key=lambda c: (c[0] == "z", c[0] == "y", c)); t = {c: t[c] for c in k}; print(fam, sorted(w))
            for name, f, n in (("ours", ours, 5000), ("tacle", tacle, 120), ("virtual", virt, 5000)):
                q, s = limit(lambda: f(t, n)); print(" ", name, "%.1f s" % s, q if isinstance(q, str) else [(sorted(a), b[:300]) for a, b in q][:8])
        sys.exit()
    part = int(sys.argv[2]); out = open("/content/race_%d.jsonl" % part, "w"); job = 0
    T = ["equal", "affine", "sum2", "diff2", "sum3-6", "product", "ratio", "power", "hypot", "log", "exp", "square", "root", "inverse"]
    J = [(f, h, s) for f in T for h in ("2", "4", "f64") for s in (0, .01)] + [("none", i, 0) for i in range(30)]
    for j, (fam, how, sp) in enumerate(J):
        if j % 4 != part: continue
        r = np.random.default_rng([900, j])
        if fam == "none": t, w = S.none_case(r, how)[0], frozenset()
        else: t, w = S.table_case(r, fam, how, sp); t = {c: t[c] for c in sorted(t, key=lambda c: (c[0] == "z", c[0] == "y", c))}
        for name, f, n in (("ours 5000", ours, 5000), ("ours 120", ours, 120), ("tacle 120", tacle, 120), ("virtual 5000", virt, 5000)):
            q, s = limit(lambda: f(t, n)); bad = isinstance(q, str)
            out.write(json.dumps(dict(fam=fam, how=how, spoil=sp, tool=name, sec=s, fail=q if bad else None, hit=None if bad else any(a == w for a, _ in q), extra=0 if bad else sum(len(a) > 1 and not a <= w for a, _ in q), text=[] if bad else [b[:200] for _, b in q][:6])) + "\n"); out.flush()
    print("RACE DONE")
