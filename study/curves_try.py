"""Smooth relations that are NOT in the vocabulary, with noise of 0 to 8 last digits: whatever is reported as a law here is only a curve that looks alike.   python curves_try.py SEED0 SEED1"""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); from mlcodec_auto import _engine as E, _laws as W
C = {"logistic": lambda x, a, b: 1 / (1 + np.exp(-(x - a) / b)), "hill": lambda x, a, b: x ** b / (a ** b + x ** b), "gauss": lambda x, a, b: np.exp(-((x - a) / b) ** 2), "tanh": lambda x, a, b: np.tanh(x / a) + b * x / 50, "log1p": lambda x, a, b: np.log(a + x) * b, "decay2": lambda x, a, b: .6 * np.exp(-x / a) + .4 * np.exp(-x / (5 * a)),
     "magnus": lambda x, a, b: 6.112 * np.exp(17.62 * x / (243.12 + x)), "powerlaw+c": lambda x, a, b: (x + a) ** (b / 3)}
n0 = ex = ap = 0
for s in range(int(sys.argv[1]), int(sys.argv[2])):
    g = np.random.default_rng([s, 77]); k = list(C)[s % len(C)]; n = int(g.choice([80, 400, 3000])); x = g.uniform(.5, 30, n); y = C[k](x, g.uniform(4, 15), g.uniform(1.5, 5)); d = int(g.integers(2, 4)) - int(np.floor(np.log10(np.std(y) + 1e-9))); noise = float(g.choice([0, 1, 3, 8]))
    t = {"x": np.round(x, 2), "y": np.round(y + noise * 10.0 ** -d * g.normal(0, 1, n) / 2, d), "u": np.round(g.normal(0, 5, n), 2)}; V = np.array(list(t.values())); H = np.array([W._half(v) for v in V]); L, *_ = E.find_laws(V, H, list(t)); n0 += 1; ex += any(q[0].level != 9 for q in L); ap += any(q[0].level == 9 for q in L)
    if L: print("  ", k, "n %d noise %g digits %d" % (n, noise, d), [(q[1], "level %d" % q[0].level, round(q[0].share, 2), "wide %.1f" % q[0].wide) for q in L], flush=True)
print("curves: %d tables, with an exact law %d, with an approximate law %d" % (n0, ex, ap))
