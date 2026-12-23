"""Wide tables without a law: independent columns of several distributions and scales, a tenth of them noisy copies of others, printed to 2-4 digits.
Any exact law reported is false.   python wide_try.py COLUMNS SEED0 SEED1   -> one JSON line a table"""
import os, sys, time, json; h = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(h)]
import numpy as np; from mlcodec_auto import _engine as E, _laws as W


def digits(v, d):
    """d significant digits at the typical size of the column, as a printed table has them"""
    return np.round(v, int(d - 1 - np.floor(np.log10(np.median(np.abs(v)) + 1e-300))))


def make(cols, seed):
    g = np.random.default_rng([77, cols, seed]); n = int(g.choice([60, 200, 1000, 5000])); X = []; copies = {}
    for i in range(cols):
        s = 10 ** g.uniform(-2, 4); k = g.integers(0, 6)
        if i > 9 and g.random() < 0.1:                           # a noisy copy; the noise is far wider than the last digit
            j = int(g.integers(0, i)); v = X[j] * g.uniform(0.3, 3) + g.normal(0, g.uniform(0.1, 0.5) * X[j].std() + 1e-300, n); copies[i] = j
        else: v = [lambda: g.normal(3, 1, n), lambda: g.normal(0, 1, n), lambda: g.lognormal(0, 0.7, n), lambda: g.uniform(0, 1, n), lambda: g.gamma(2, 1, n), lambda: g.poisson(20, n) / s][k]() * s
        X.append(digits(v, int(g.integers(2, 5))))
    return np.array(X), copies


if __name__ == "__main__":
    cols, a, b = map(int, sys.argv[1:4])
    for seed in range(a, b):
        V, copies = make(cols, seed); names = ["c%d" % i for i in range(cols)]; H = np.array([W._half(v) for v in V]); t = time.time(); L, bar, twin, J = E.find_laws(V, H, names)
        say = lambda q: dict(formula=q[1], share=round(q[0].share, 3), bits=round(q[0].bits, 1), cols=sorted(int(i) for i in q[0].cols), linked=any(copies.get(i) in q[0].cols for i in q[0].cols))
        print(json.dumps(dict(cols=cols, rows=V.shape[1], seed=seed, sec=round(time.time() - t, 1), copies=len(copies), exact=[say(q) for q in L if q[0].level != 9], approx=[say(q) for q in L if q[0].level == 9], twin=len(twin))), flush=True)
