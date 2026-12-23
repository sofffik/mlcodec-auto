"""find(): the simplest exact grid behind a set of values.   python tests/test_find.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from fractions import Fraction
import numpy as np, mlcodec_auto as ma
from mlcodec_auto._find import simplest
bad = 0
def check(name, ok, info=""):
    global bad; bad += not ok; print("[%s] %s %s" % ("PASS" if ok else "FAIL", name, info))
r = np.random.default_rng(5)
def brute(lo, hi):
    q = 1
    while True:
        p = -((-lo * q) // 1)
        if p <= hi * q: return Fraction(int(p), q)
        q += 1
t = [sorted((Fraction(int(a), 997), Fraction(int(b), 991))) for a, b in r.integers(1, 5000, (400, 2))]
check("simplest fraction = brute force, 400 intervals", all(simplest(*i).denominator == brute(*i).denominator and i[0] <= simplest(*i) <= i[1] for i in t))
check("simplest: negative, zero, a point", simplest(-0.51, -0.49) == Fraction(-1, 2) and simplest(-1, 2) == 0 and simplest(0.75, 0.75) == Fraction(3, 4))
def exact(v, g): return g is not None and set(np.unique(v)) <= set((g["reference"] + np.arange(g["first_n"], g["last_n"] + 1) * g["step"]).astype(np.float32))
v = (-100 + r.integers(0, 2721, 5000) * (5 / 68)).astype(np.float32); g = ma.find(v)
check("servo -100 + n 5/68: the same grid (-100 = -1360 * 5/68, so reference 0 is its shorter form)", g["exact"] and g["step_fraction"] == (5, 68) and g["reference"] == 0 and g["first_n"] == -1360 and exact(v, g), g)
v = (-100.03 + r.integers(0, 2721, 5000) * (5 / 68)).astype(np.float32); g = ma.find(v)
check("servo with an offset off the grid", g["exact"] and g["step_fraction"] == (5, 68) and abs(g["reference"] + 100.03) < 1e-4 and exact(v, g), g)
v = (r.integers(-2048, 2048, 5000) * (2 * np.pi / 4096)).astype(np.float32); g = ma.find(v)
check("2 pi / 4096: exact, inside the range", g["exact"] and exact(v, g) and g["step_range"][0] <= 2 * np.pi / 4096 <= g["step_range"][1], g)
n = 0
for k in range(60):
    p, q = int(r.integers(1, 400)), int(r.integers(1, 400)); top = int(r.integers(40, 3000)); ref = float(r.integers(-200, 200))
    v = (ref + r.integers(0, top, 3000) * (p / q)).astype(np.float32); g = ma.find(v); n += g is not None and g["exact"] and exact(v, g)
check("random fractions: exact grids found", n >= 57, "%d of 60" % n)
check("noise: nothing", ma.find(r.standard_normal(5000).astype(np.float32)) is None)
check("too few values: nothing", ma.find(np.float32([1, 2, 3])) is None)
v = 3.7 + r.integers(0, 900, 4000) * 0.0123; g = ma.find(v)
check("float64: step found, no fraction", g is not None and abs(g["step"] / 0.0123 - 1) < 1e-9 and g["step_fraction"] is None, g)
w = np.concatenate([(-100 + np.arange(900) * (5 / 68)).astype(np.float32), np.float32([np.nan, np.inf])]); g = ma.find(w)
check("nan and infinity are left out", g is not None and g["exact"] and g["step_fraction"] == (5, 68))
try: ma.find(np.arange(9)); check("integers: TypeError", False)
except TypeError: check("integers: TypeError", True)
v = (r.choice(17000000, 3000, replace=False) / 100)[r.integers(0, 3000, 200000)]      # 3000 values far apart on a grid of 0.01
b, i = ma.compress(v)
check("ranks stored, the step still told", i.kind == "levels" and i.stored and i.step == 0.01 and i.unit == "1/100", (i.kind, i.step))
check("and the bytes still decode", ma.decompress(b).tobytes() == v.tobytes())
F = np.float32; al = np.arange(-2048, 2049)
for name, mk in (("(float32(k) / 2048) * float32(pi)", lambda k: (k.astype(F) / F(2048)) * F(np.pi)), ("n * float32(2.69)", lambda k: k.astype(F) * F(2.69)),
                 ("5/68", lambda k: (k * (5 / 68)).astype(F)), ("n * float32(0.01)", lambda k: k.astype(F) * F(.01)), ("2 pi / 4096", lambda k: (k * (2 * np.pi / 4096)).astype(F))):
    n = 0
    for _ in range(20):
        m, a = int(r.integers(60, 1200)), int(r.integers(-1500, 1500)); g = ma.find(mk(np.unique(r.integers(a - m // 2, a + m // 2, m))))
        n += g is not None and g.exact and bool(g.index(mk(al))[1].all())
    check("seen in part, right for every n: " + name, n >= 19, "%d of 20" % n)
v = (r.integers(-900, 900, (30, 40, 2)) * (5 / 68)).astype(F); g = ma.find(v); n, on = g.index(v)
check("index and values: the same bits, any shape", on.all() and n.shape == v.shape and g.values(n).tobytes() == v.tobytes())
h = ma.Grid.from_bytes(g.to_bytes()); check("to_bytes and back", h.values(n).tobytes() == v.tobytes() and (h.first_n, h.last_n, h.exact) == (g.first_n, g.last_n, True), len(g.to_bytes()))
w = F([0.0, -0.0, np.nan, np.inf, -np.inf, 1e30, 0.01, 5 / 68, 3e5 * 5 / 68]); n, on = g.index(w)
check("off the grid: -0.0, nan, infinities, others; n outside the range seen is fine", on.tolist() == [True, False, False, False, False, False, False, True, True] and not n[~on].any(), on.tolist())
n, on = g.index(v.astype(">f4")); check("other byte order", on.all()); n, on = g.index(v[0, 0, 0]); check("a single value", bool(on) and n.shape == ())
x = 3.7 + r.integers(0, 900, 4000) * 0.0123; d = ma.find(x); n, on = d.index(x); h = ma.Grid.from_bytes(d.to_bytes())
check("float64: what is marked on the grid is exact", d.values(n)[on].tobytes() == x[on].tobytes() and h.values(n).tobytes() == d.values(n).tobytes() and h.corrections == d.corrections, "%.3f on" % on.mean())
check("float64: a short step and reference are found again", d.exact and (d.step, d.reference) == (0.0123, 3.7) and on.all(), (d.step, d.reference))
b = g.to_bytes(); n = 0
for _ in range(3000):
    q = bytearray(b[:int(r.integers(0, len(b) + 1))]) + bytes(r.integers(0, 256, int(r.integers(0, 4)), np.uint8))
    if q: q[int(r.integers(len(q)))] = int(r.integers(256))
    try: k = ma.Grid.from_bytes(bytes(q)); k.index(v); k.values(np.arange(5))
    except ValueError: n += 1
check("3000 damaged grids: ValueError or a valid grid, nothing else", True, "%d refused" % n)
for f in (lambda: g.values(np.float32([1])), lambda: g.index(np.float64([1]))):
    try: f(); check("wrong type refused", False)
    except TypeError: check("wrong type refused", True)
print("all passed" if not bad else "%d FAILED" % bad); sys.exit(bool(bad))
