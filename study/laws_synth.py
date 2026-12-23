"""Planted laws and tables without any: how many are found, how many are false.   python study/laws_synth.py [parts] [part] [seed]"""
import collections, os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np, mlcodec_auto as ma

N = 5000


def column(r):
    m, s = float(r.choice([0, 1, 5, 50])), float(r.choice([1, 3, 20])); k = r.integers(3)
    return r.normal(m, s, N) if k == 0 else r.uniform(m, m + 5 * s, N) if k == 1 else m + s * r.lognormal(0, .7, N)


def printed(x, how):
    return np.asarray(x, np.float32) if how == "f32" else np.asarray(x, float) if how == "f64" else np.round(x, int(how))


def table_case(r, fam, how, spoil):
    x = [printed(column(r), how) for _ in range(6)]; p = [printed(np.abs(column(r)) + .5, how) for _ in range(2)]
    w = lambda: float(r.choice([-1, 1]) * round(float(r.uniform(.2, 5)), int(r.integers(1, 4))))
    if fam == "equal": y, c = x[0].copy(), [x[0]]
    elif fam == "affine": y, c = w() * x[0] + w() * 10, [x[0]]
    elif fam == "sum2": y, c = x[0] + x[1], x[:2]
    elif fam == "diff2": y, c = x[0] - x[1], x[:2]
    elif fam == "sum3-6": c = x[:int(r.integers(3, 7))]; y = sum(float(r.choice([-1, 1])) * q for q in c)
    elif fam == "product": y, c = x[0] * p[0], [x[0], p[0]]
    elif fam == "ratio": y, c = x[0] / p[0], [x[0], p[0]]
    elif fam == "power": y, c = float(r.uniform(.5, 9)) * p[0] ** float(r.choice([.5, 1.5, 2, -.5, .75])) * p[1], p[:2]
    elif fam == "hypot": y, c = np.sqrt(np.square(x[0], dtype=float) + np.square(x[1], dtype=float)), x[:2]
    elif fam == "log": y, c = np.log(p[0]) if r.integers(2) else np.log10(p[0]), [p[0]]
    elif fam == "exp": q = printed(r.uniform(-3, 4, N), how); y, c = np.exp(q), [q]
    elif fam == "square": y, c = np.square(p[0], dtype=float), [p[0]]
    elif fam == "root": y, c = np.sqrt(p[0]), [p[0]]
    else: y, c = 1 / p[0], [p[0]]
    y = printed(y, how); bad = r.random(N) < spoil; y = np.where(bad, y[r.permutation(N)], y)
    cols = {"y": y, **{"a%d" % i: q for i, q in enumerate(c)}, **{"z%d" % i: printed(column(r), how) for i in range(6)}}
    names = list(cols); r.shuffle(names); return {k: cols[k] for k in names}, frozenset(["y"] + ["a%d" % i for i in range(len(c))])


def series_case(r, fam, how, spoil):
    t = np.arange(N); f = lambda lo, hi: float(r.uniform(lo, hi))
    if fam == "arithmetic": x, k = f(-9, 9) + f(.05, 3) * t, ("arithmetic",)
    elif fam == "geometric": x, k = f(1, 9) * np.exp(f(3e-4, 1e-3) * t), ("geometric",)
    elif fam == "polynomial": x, k = f(-9, 9) + f(-1, 1) * t + f(1e-3, 1e-2) * t ** 2 + (f(-1e-6, 1e-6) * t ** 3 if r.integers(2) else 0), ("polynomial",)
    elif fam == "period": P = int(r.integers(5, 1500)); x, k = np.resize(r.standard_normal(P) * 10, N), ("period",)
    elif fam == "mirror": q = r.standard_normal(N // 2) * 10; x, k = np.concatenate([q, q[::-1]]), ("mirror",)
    elif fam == "sine": x, k = f(2, 50) * np.sin(f(.05, 2.5) * t + f(0, 6)), ("recurrence", "period")
    elif fam == "logistic":
        a = f(3.7, 3.99); x = [f(.2, .8)]
        for _ in range(N - 1): x.append(a * x[-1] * (1 - x[-1]))
        x, k = np.array(x), ("recurrence",)
    elif fam == "grid": x, k = f(-9, 9) + r.integers(-900, 900, N) * f(.03, 2), ("grid",)
    else:
        n = r.integers(1, 4000, N); g = {"ln n": np.log, "sqrt n": np.sqrt, "1/n": lambda q: 1 / q}[fam]; x, k = g(n * float(r.choice([1, .5, 3]))), ("function of a grid",)
    x = printed(x, how); bad = r.random(N) < spoil; return np.where(bad, x[r.permutation(N)], x), k


def none_case(r, i):
    """-> table without a law"""
    how = str(r.choice(["f32", "f64", "2", "3"])); m = 8; k = i % 5; e = r.standard_normal((N, m)); s = 10 ** float(r.uniform(-.5, 2))
    if k == 1: q = float(r.choice([.5, .9, .99, .9999])); e = np.sqrt(q) * e[:, :1] + np.sqrt(1 - q) * e
    elif k == 2: e = np.cumsum(e, 0)
    elif k == 3: w = np.hanning(101); e = np.stack([np.convolve(r.standard_normal(N + 100), w / w.sum(), "valid") for _ in range(m)], 1)
    elif k == 4: e = np.exp(e @ (np.eye(m) + .3))
    return {"x%d" % j: printed(e[:, j] * s + float(r.choice([0, 0, 20])), how) for j in range(m)}, k


if __name__ == "__main__":
    parts, part = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (1, 0)
    seed = int(sys.argv[3]) if len(sys.argv) > 3 else 77
    T = ["equal", "affine", "sum2", "diff2", "sum3-6", "product", "ratio", "power", "hypot", "log", "exp", "square", "root", "inverse"]
    S = ["arithmetic", "geometric", "polynomial", "period", "mirror", "sine", "logistic", "grid", "ln n", "sqrt n", "1/n"]; job = 0
    for fam in T + S:
        for how in ("f32", "f64", "4"):
            for spoil in (0, .01, .05):
                for rep in range(2):
                    job += 1
                    if job % parts != part: continue
                    r = np.random.default_rng([seed, job]); a = time.time()
                    if fam in T: t, want = table_case(r, fam, how, spoil); L = ma.laws(t); ok = any(frozenset(q.inputs) | {q.target} == want for q in L); more = sum(not (frozenset(q.inputs) | {q.target}) <= want for q in L)
                    else: x, want = series_case(r, fam, how, spoil); L = ma.series_laws(x); ok = any(q.kind in want for q in L); more = 0
                    print("CASE|%s|%s|%s|%d|%d|%.2f|%s" % (fam, how, spoil, ok, more, time.time() - a, "" if ok and not more else " ;; ".join(map(str, L))[:230]), flush=True)
    for i in range(200):
        if i % parts != part: continue
        r = np.random.default_rng([seed + 1, i]); t, k = none_case(r, i); a = time.time(); L = ma.laws(t); s = [q for q in ma.series_laws(t["x0"]) if q.kind not in ("decimals", "whole numbers")]
        print("NONE|%d|%d|%d|%.2f|%s" % (k, len(L), len(s), time.time() - a, " ;; ".join(map(str, L + s))[:230]), flush=True)
