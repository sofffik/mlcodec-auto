"""laws() and series_laws(): what is planted is found, what is not there is not.   python tests/test_laws.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, mlcodec_auto as ma
bad = 0
def check(name, ok, info=""):
    global bad; bad += not ok; print("[%s] %s %s" % ("PASS" if ok else "FAIL", name, "" if ok else info))
r = np.random.default_rng(11); N = 6000; q = lambda x, d=2: np.round(x, d); text = lambda L: [l.formula for l in L]
a, b, c, d = (q(r.normal(m, s, N)) for m, s in ((20, 5), (-3, 2), (100, 30), (7, 1)))
T = dict(a=a, b=b, c=c, d=d, s=q(a + b), f=q(1.8 * c + 32), h=q(np.hypot(a, b), 3), w=q(a + b - c + 2 * d)); L = ma.laws(T); F = text(L)
check("sum, affine, hypotenuse", {"s = a + b", "f = 1.8 * c + 32", "h^2 = a^2 + b^2"} <= set(F), F)
check("a sum of four", any(set(l.inputs) | {l.target} >= {"w", "c", "d"} and l.share == 1 for l in L), F); check("nothing else", len(L) == 4, F)
p = dict(px=q(r.normal(0, 12, N), 4), py=q(r.normal(0, 12, N), 4), pz=q(r.normal(0, 30, N), 4)); p["pt"] = q(np.hypot(p["px"], p["py"]), 4)
p["eta"] = q(np.arcsinh(p["pz"] / p["pt"]), 4); F = text(ma.laws(p)); check("momenta", "pt^2 = px^2 + py^2" in F and "|pz| = pt * |sinh(eta)|" in F, F)
y = q(a + b); k = r.random(N) < .05; y[k] = y[r.permutation(N)][k]; L = ma.laws(dict(a=a, b=b, y=y)); check("5 % spoiled rows: the law and its share", text(L) == ["y = a + b"] and .94 < L[0].share < .97, L)
v = a.copy(); v[::7] = np.nan; check("missing values", text(ma.laws(dict(a=v, b=b, s=q(v + b)))) == ["s = a + b"])
for how in (np.float32, np.float64):
    x = [r.standard_normal(N).astype(how) for _ in range(4)]; check("product and ratio, %s" % how.__name__, {frozenset(("y", "x0", "x1")), frozenset(("z", "x2", "x3"))} == {frozenset(l.inputs) | {l.target} for l in ma.laws(dict(x0=x[0], x1=x[1], x2=x[2], x3=x[3], y=x[0] * x[1], z=x[2] / x[3])) if l.kind == "power"})
z = r.standard_normal((N, 6)); none = [q(z, 3), q(z @ (np.eye(6) + .9)), np.cumsum(z, 0), q(np.cumsum(z, 0), 1), q(np.sqrt(.9999) * z[:, :1] + .01 * z)]
x = r.uniform(5, 60, 2000) * (r.random(2000) < .3); check("an approximate law of mostly zeros", "y ~ 4 * x" in text(ma.laws(dict(x=q(x), y=q(4 * x + r.normal(0, .4, 2000))))))
x = q(r.uniform(1, 90, 3000)); u = q(r.uniform(.5, 9, 3000)); y = q(x * u); k = r.random(3000) < .45; y[k] = q(r.uniform(1, 800, k.sum())); F = text(ma.laws(dict(a=x, c=u, y=y))); check("half the rows spoiled, the law listed once", F.count("y = a * c") == 1, F)
check("no law in noise, close columns, walks", not any(ma.laws(t, approximate=False) for t in none)); check("too few rows", ma.laws(z[:11]) == [])
L = ma.laws(none[4]); check("columns that are nearly one: said to be approximately equal, nothing more", L and all(l.kind in ("equal", "alike") and " ~ " in l.formula and not l.exact and l.error > 1.5 for l in L), L)
g = np.random.default_rng(2); day = np.arange(4000.); L = ma.laws(dict(a=np.round(1.5 * day + g.normal(0, 1, 4000)), month=np.ceil((day + 1) / 30))); check("a coarse column: said to be a rounding", len(L) == 1 and L[0].kind == "rounded" and L[0].target == "month" and L[0].formula.startswith("month = round((a + 23"), L)
age = np.round(g.uniform(0, 90, 3000)); L = ma.laws(dict(age=age, group=np.floor(age / 10))); check("age groups, right on the edges too", len(L) == 1 and np.array_equal(np.round((age - L[0].constants["const"] * -10) / 10), np.floor(age / 10)), L)
m, v = r.gamma(2, 1, N), r.normal(0, 3, N); L = ma.laws(dict(m=q(m, 3), v=q(v, 3), k=q(.5 * m * v * v * np.exp(r.normal(0, .003, N)), 4))); check("measured with 0.3 % noise: the law is found and marked", text(L) == ["k ~ 0.5 * m * |v|^2"] and not L[0].exact, L)
n = np.round(np.exp(r.uniform(0, 2.2, N))); check("a rough whole number that only follows another column", ma.laws(dict(n=n, e=q(np.log(n) * .9 + r.normal(0, .05, N), 4))) == [])
t = np.arange(N); one = lambda x: ma.series_laws(x)[-1] if ma.series_laws(x) else None
g = [.3]
for _ in range(N - 1): g.append(3.9 * g[-1] * (1 - g[-1]))
for name, x, want in (("arithmetic", 3 + .25 * t, "x[t] = 0.25 * t + 3"), ("logistic map", np.array(g), "x[t] = 3.9 * x[t-1] - 3.9 * x[t-1]^2"), ("ln of whole numbers", np.log(r.integers(1, 5000, N)), "x = ln(n), n whole"),
                      ("root of whole numbers, float32", np.sqrt(r.integers(0, 5000, N)).astype(np.float32), "x = sqrt(n), n whole"), ("grid, float32", (r.integers(-900, 900, N) * (5 / 68)).astype(np.float32), None),
                      ("period", np.resize(r.standard_normal(977), N), "x[t] = x[t - 977]"), ("mirror", np.concatenate([u := r.standard_normal(N // 2), u[::-1]]), "x[t] = x[%d - t]" % (N - 1))):
    l = one(x); check("series: " + name, l is not None and (l.formula == want if want else l.kind == "grid" and abs(l.constants["step"] - 5 / 68) < 1e-9), l)
l = one(q(2 * np.sin(.37 * t + 1), 4)); check("series: a sine printed with 4 decimals, its period", l.kind == "recurrence" and "period 16.98" in l.formula, l)
smooth = lambda k: np.convolve(r.standard_normal(N + k - 1), np.hanning(k) / 20, "valid")
none = [z[:, 0], np.cumsum(z[:, 0]), smooth(101), z[:, 0].astype(np.float32)]; check("series: nothing in noise, a walk, a smooth curve", not any(ma.series_laws(x) for x in none))
check("series: printed smooth curves give their decimals only", all(l.kind == "decimals" for k in (21, 101, 301) for l in ma.series_laws(q(smooth(k)))))
import warnings
with warnings.catch_warnings(record=True) as W:
    warnings.simplefilter("always"); e = 2 ** 60 + r.integers(0, 10 ** 6, 400); x = q(r.uniform(1, 9, 400), 1); u = q(r.uniform(1, 9, 400), 1)
    check("text and too large numbers are left out with a warning", text(ma.laws(dict(id=e, t=np.array(["x"] * 400), a=x, b=u, y=q(x + u, 1)))) == ["y = a + b"] and len(W) == 2)
e = 2 ** 40 + r.integers(0, 10 ** 6, 400); check("large numbers that differ in the last digits are not equal", not any(l.exact for l in ma.laws(dict(id=e, k=e + r.integers(0, 60, 400)))))
x = r.poisson(1.1, 9000); u = np.where(r.random(9000) < .75, 0, r.poisson(1.2, 9000)); check("a sum of small counts", text(ma.laws(dict(a=x, b=u, y=x + u, z=q(r.normal(0, 9, 9000))))) == ["y = a + b"])
n = [0, 0]
for k in range(12):
    x = r.integers(0, 40, 400); u = r.integers(0, 40, 400); w = r.integers(0, 2, 400); n[0] += any(l.share > .99 for l in ma.laws(dict(a=x, b=u, flag=w, y=x + u + w)))
    n[1] += any("sin" in l.formula or "exp" in l.formula for l in ma.laws(dict(a=x, b=u, y=x + u * w)))
check("a sum whose small third column is missing is not exact on all rows", n[0] == 0, n[0]); check("no sine that imitates a sum on half of the rows", n[1] == 0, n[1])
x = r.integers(1, 10 ** 6, 900); u = r.integers(200, 90000, 900); check("the last place of a range: start + length - 1", len(L := ma.laws(dict(start=x, length=u, end=x + u - 1))) == 1 and L[0].exact and L[0].share == 1 and abs(L[0].constants["const"]) == 1, text(L))
sg = lambda x, d: np.array([float("%.*g" % (d, v)) for v in x]); m = np.exp(r.uniform(0, 5, 60)); from mlcodec_auto._laws import _half
check("one and two significant digits are read as such", all(np.allclose(_half(sg(k * m, d)), 0.5 * 10.0 ** (np.floor(np.log10(sg(k * m, d)) + 1e-9) - d + 1)) for d in (1, 2) for k in (3.0, 7.7)))
lying = [seed for seed in range(40) for g in [np.random.default_rng([5, seed])] for m in [np.exp(g.uniform(0, 5, 40))] if any(l.exact for l in ma.laws(dict(x=sg(m * np.exp(0.2 * g.normal(0, 1, 40)), 1), y=sg(10 * m * np.exp(0.2 * g.normal(0, 1, 40)), 1))))]
check("one digit, about ten times: no exact law", len(lying) <= 1, lying)
X = r.choice([10, 20, 30, 40, 50, 60, 80, 100, 200, 300, 500, 1000, 2000, 3000], (3, 15)).astype(float); L = ma.laws(dict(a=X[0], b=X[1], c=X[2], y=X.sum(0)))
check("a sum of three round amounts, 15 rows", len(L) == 1 and L[0].exact and L[0].share == 1 and len(L[0].inputs) == 3, text(L))
x = r.uniform(-20, 40, 900); check("degrees and kelvin, one decimal each", text(ma.laws(dict(c=q(x, 1), k=q(x + 273.15, 1)))) in (["k = c + 273.15"], ["c = k - 273.15"]), text(ma.laws(dict(c=q(x, 1), k=q(x + 273.15, 1)))))
x = r.uniform(-400, -100, 4000); L = ma.laws(dict(u=q(x, 6), h=q(x + 0.00094418, 6))); check("a constant finer than the last digit", len(L) == 1 and L[0].exact and abs(abs(L[0].constants["const"]) - 0.00094418) < 5e-8, text(L))
x = q(r.uniform(1, 90, 400), 2); u = r.integers(1, 9, 400); y = q(x * u, 2); y[np.flatnonzero(u < 3)[:60]] += 7; L = ma.laws(dict(price=x, qty=u, total=y))
check("wrong rows with a quantity of 1 or 2 are counted", len(L) == 1 and L[0].formula == "total = price * qty" and L[0].rows == 400 and abs(L[0].share - .85) < .01, text(L))
x = r.integers(0, 10 ** 10, 1000); u = r.integers(0, 10 ** 10, 1000).astype(float); y = x + u + r.choice([-1, 1], 1000); u[3] = np.nan; check("one missing value does not soften whole numbers", not any(l.exact for l in ma.laws(dict(a=x, b=u, y=y))))
x = r.integers(100, 900, 1000); u = r.integers(100, 900, 1000); check("a + b + 1 or a + b - 1 is not a + b", not any(l.exact for l in ma.laws(dict(a=x, b=u, y=x + u + r.choice([-1, 1], 1000)))))
n = 0
for k in range(20):
    x = q(r.uniform(10, 99, 20), 1); u = q(np.exp(r.normal(3, .6, 20))); n += "y = a + b" in text(ma.laws(dict(a=x, b=u, y=q(x + u, 1)))) or "a = y - b" in text(ma.laws(dict(a=x, b=u, y=q(x + u, 1))))
check("a plain sum in 20 rows comes out plain", n >= 15, n)
for f in (lambda: ma.laws(np.zeros((99, 2)), names=["a", "a"]), lambda: ma.laws(np.zeros((99, 2)), budget=0), lambda: ma.series_laws(2 ** 62 + np.arange(99)), lambda: ma.laws(dict(a=np.zeros(99), b=np.zeros(98))), lambda: ma.laws(np.zeros(99))):
    try: f(); check("bad input refused", False)
    except (TypeError, ValueError): check("bad input refused", True)
g = np.round(np.exp(r.normal(11, 1.5, 102)), 8); F = text(ma.laws(dict(g=g, n=g.copy(), l=np.round(g * 40 + r.uniform(0, 9e5, 102), 4), m=np.round(r.uniform(0, 9e5, 102), 4)))); check("equal columns of 14 digits (the twin must be moved by more than is forgiven)", any(f in F for f in ("g = n", "n = g")), F)
x = np.where(r.random(N) < .3, np.nan, 5.0); ma.laws(dict(a=x, b=np.full(N, np.inf), c=np.zeros(N), d=a)); ma.series_laws(x); ma.series_laws(np.full(N, np.nan)); check("nan, infinity, constant columns do no harm", True)
print("all passed" if not bad else "%d FAILED" % bad); sys.exit(bool(bad))
