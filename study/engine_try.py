import sys, time, numpy as np, pandas as pd
sys.path.insert(0, "."); from mlcodec_auto import _engine as E, _laws as W
def run(d, budget=600000):
    cols = [c for c in d.columns if d[c].notna().sum() > 10]; V = np.array([W._read(d[c].to_numpy(float)) for c in cols]); H = np.array([W._half(v) for v in V]); t = time.time(); L, bar, tw, J = E.find_laws(V, H, cols, budget)
    print("%d rows %d cols | %.1f s | bar %.0f (%d on the twin)" % (V.shape[1], len(cols), time.time() - t, bar, len(tw)))
    for f, s, k, c in L: print("   %-70s [%s %.1f %% of %d; %.0f bits; level %d]" % (s[:110], k, 100 * f.share, f.rows, f.bits, f.level))
    for f in tw[:4]: print("     twin:", E.text(f, cols, J.T)[0][:100], "%.2f %d bits %.0f" % (f.share, f.rows, f.bits))
    return L
if __name__ == "__main__":
    g = np.random.default_rng(1); n = 3000; r = lambda x, d: np.round(x, d)
    a, b, m, v, th, w = g.uniform(1, 50, n), g.uniform(1, 9, n), g.uniform(1, 80, n), g.normal(0, 12, n), g.uniform(-1.4, 1.4, n), g.lognormal(3, 1, n)
    A, B, M, S, TH, Q = r(a, 2), r(b, 2), r(m, 1), r(v, 3), r(th, 5), r(w, 2)
    run(pd.DataFrame(dict(a=A, b=B, area=r(A * B, 3), m=M, v=S, kin=r(.5 * M * S ** 2, 1), th=TH, vx=r(S * np.cos(TH), 3), w=Q, tot=r(A + B + Q, 2), lw=r(np.log10(Q), 4), hyp=r(np.sqrt(A ** 2 + B ** 2), 3), tf=r(A * 1.8 + 32, 1), noise=r(g.normal(0, 1, n), 3), near=r(A + g.normal(0, .03, n), 2))))
    k = 14; x, y, z = r(g.uniform(1, 99, k), 0), r(g.uniform(1, 99, k), 0), r(g.uniform(1, 9, k), 1); run(pd.DataFrame(dict(x=x, y=y, z=z, s=x + y, pct=r(100 * x / y, 1), nz=g.integers(1, 40, k))))
