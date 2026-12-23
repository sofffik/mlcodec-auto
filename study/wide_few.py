"""Wide tables with few rows and 1 or 2 digits, made of groups of four closely related columns; no exact law is in them. This is the place where false laws came from in narrow tables.
Every exact law reported is false; its share on 5,000 new rows is printed too.   python wide_few.py COLUMNS SEED0 SEED1   -> one JSON line a table"""
import json, os, sys, time; h = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(h)]
import numpy as np; from mlcodec_auto import _engine as E, _laws as W


def make(cols, seed):
    g = np.random.default_rng([78, cols, seed]); n = int(g.integers(20, 51)); N = n + 5000; X = []; kinds = []
    sg = lambda x, d: np.array([float("%.*g" % (d, v)) for v in x])
    for _ in range(cols // 4):
        k = int(g.integers(0, 3)); kinds.append(["powers, 1 digit", "powers, 2 digits", "sensors"][k])
        if k < 2:                                                # powers of one hidden size, with 20 % or 5 % scatter
            m = np.exp(g.uniform(0, 5, N)); X.append(sg(m, k + 1)); X += [sg(g.uniform(.5, 20) * m ** g.uniform(.3, 1.2) * np.exp((.2, .05)[k] * g.normal(0, 1, N)), k + 1) for _ in range(3)]
        else:                                                    # four instruments with an own gain, offset and noise, whole numbers
            x = g.normal(45, 9, N); X += [np.round(g.uniform(.95, 1.05) * x + g.uniform(-3, 3) + g.normal(0, 1, N)) for _ in range(4)]
    return np.array(X), n, kinds


if __name__ == "__main__":
    cols, a, b = map(int, sys.argv[1:4])
    for seed in range(a, b):
        V, n, kinds = make(cols, seed); H = np.array([W._half(v) for v in V[:, :n]]); t = time.time(); L, bar, twin, J = E.find_laws(V[:, :n], H, ["c%d" % i for i in range(len(V))]); o = []
        for q, form, *_ in L:
            sh, bits = q.share, q.bits
            if q.level != 9: V2 = V[:, n:]; E._everywhere(q, V2, np.array([W._half(v) for v in V2]), J.T.unit)
            o.append(dict(formula=form, exact=q.level != 9, share=round(sh, 3), new_rows=round(q.share, 3) if q.level != 9 else None, bits=round(bits, 1), kinds=sorted({kinds[i // 4] for i in q.cols})))
        print(json.dumps(dict(cols=cols, rows=n, seed=seed, sec=round(time.time() - t, 1), laws=o, twin=len(twin))), flush=True)
