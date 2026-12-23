import sys, numpy as np
sys.path.insert(0, "."); from mlcodec_auto import _engine as E, _laws as W
def go(name, d, dig):
    n = list(d); V = np.array([np.round(d[c], dig[c]) for c in n]); H = np.array([W._half(v) for v in V]); a, J = E.discover(V, H); print(name); [print("   ", E.text(q, n, J.T)[0], q.level, round(q.share, 2), round(q.bits)) for q in E.basis(a, J)]
g = np.random.default_rng(1); N = 6000; r = lambda f: f(g)
b = g.normal(0, .017, N); go("small b, p", dict(b=b, p=10 ** -g.exponential(2, N), se=g.gamma(3, .002, N)), dict(b=8, p=10, se=8))
u = g.normal(-400, 40, N); go("u298~u0", dict(u0=u, u298=u + .008 + .0005 * g.normal(0, 1, N), r2=g.normal(1200, 250, N), cv=g.normal(31, 4, N)), dict(u0=6, u298=6, r2=4, cv=2))
c = g.integers(1e4, 2e8, N); go("tx", dict(cs=c.astype(float), te=c + np.round(np.exp(g.normal(9, 1.5, N))), ex=1. + g.poisson(8, N)), dict(cs=0, te=0, ex=0))
na = np.round(g.normal(140, 2.5, N)); gl = np.round(g.gamma(20, .28, N), 2); bu = np.round(g.gamma(10, .5, N), 2); go("osmo", dict(na=na, gl=gl, bun=bu, osm=np.round(1.86 * na + gl + bu + 9)), dict(na=0, gl=2, bun=2, osm=0))
m = g.gamma(2, 1, N); v = g.normal(0, 3, N); go("kin 1%", dict(m=m, v=v, k=.5 * m * v * v * np.exp(g.normal(0, .01, N))), dict(m=3, v=3, k=4))
