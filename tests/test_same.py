"""The C kernels of the judge against the Python lines they stand for."""
import os, sys, time
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from mlcodec_auto import _engine as E, _laws as W
from mlcodec_auto._find import simplest


def case(g, n):
    """a judge on a table with whole, coarse and fine columns, some rows spoiled"""
    V = np.array([np.round(g.uniform(1, 90, n)), np.round(g.normal(20, 5, n), 1), np.round(g.uniform(0.1, 9, n), 3), g.normal(3, 1, n).astype(np.float32).astype(float)])
    V = np.vstack([V, np.round(V[0] * 2.5 - V[1] + 3, 1), np.round(V[1] * V[2], 2)]); V[4, g.random(n) < 0.1] += 7; H = np.array([W._half(v) for v in V]); return E.Judge(E.Table(V, H, slice(None)))


def test_fit():
    g = np.random.default_rng(1); one = lambda i, m="id": ((i, m),); most = 0; old = new = 0.0; asked = 0
    sets = [(one(0), one(1), one(4)), (one(1), ((1, "id"), (2, "id")), one(5)), (one(1, "log"), one(2, "log"), one(5, "log")), (one(0), one(2, "sq"), one(3), one(4)), (((1, "id"), (2, "id")), one(5)), (one(3), one(1, "inv"), one(2))]
    for n in (14, 61, 700, 2500):
        J = case(g, n)
        for s in sets:
            r, A, D, cols = J.parts(s)
            for level in (0, 1, 2, 11, 12, 100 + 10 * cols[0] + 1):
                for t in range(len(s)):
                    o = [j for j in range(len(s)) if j != t]; F = J.frame(s, t, level, slice(None))
                    def tol(c):
                        full = np.zeros(len(s)); full[t] = 1.0
                        if c is not None: full[o] = -c[:-1]
                        return J.allow(s, full, level)
                    c = g.normal(0, 3, len(s)); assert np.allclose(F(c), tol(c), rtol=1e-12, atol=0) and np.allclose(F(None), tol(None), rtol=1e-12, atol=0)
                    for fixed, start in (({}, None), ({len(o): 0.0}, None), ({0: 1.5}, None), ({}, E._sturdy(A[o], tol, A[t]))):
                        t0 = time.perf_counter(); a = E._fit(A[o], tol, A[t], fixed, start); t1 = time.perf_counter(); b = E._fit(A[o], F, A[t], fixed, start); t2 = time.perf_counter(); old += t1 - t0; new += t2 - t1; asked += 1
                        assert (a is None) == (b is None), (n, s, level, t, fixed)
                        if a is not None:
                            M = np.vstack([A[o], np.ones(r.size)]); d = np.abs(a @ M - b @ M).max() / (np.abs(a)[:, None] * np.abs(M)).sum(0).max(); most = max(most, d); assert d < 1e-9, (n, s, level, t, fixed, a, b)
                            q = np.abs(A[t] - b @ M) / tol(b); h = F.hit(b); assert abs(h[0] - np.mean(q <= 1)) < 3 / n and abs(h[1] - np.mean(np.minimum(q, 2))) < 1e-6
    print("fits: %d alike, largest difference %.1e, %.2f s in Python, %.2f s in C" % (asked, most, old, new))


def test_beaten():
    g = np.random.default_rng(4); one = lambda i, m="id": ((i, m),); old = new = most = 0.0; k = 0
    for n in (15, 40, 300, 2500):
        J = case(g, n)
        for s in [(one(0), one(1), one(4)), (one(1), ((1, "id"), (2, "id")), one(5)), (one(1, "log"), one(2, "log"), one(5, "log")), (one(0), one(2, "sq"), one(3), one(4)), (one(0), one(1), one(2), one(3), one(5)), (one(1), one(4))]:
            for level, wide in ((0, 1.0), (1, 1.0), (2, 1.0), (2, 7.0), (12, 1.0)):
                c = g.normal(0, 2, len(s)); c0 = float(g.normal()); J.slow = True; t0 = time.perf_counter(); a = J.beaten(s, c, c0, level, wide); t1 = time.perf_counter(); J.slow = False; b = J.beaten(s, c, c0, level, wide); t2 = time.perf_counter()
                old += t1 - t0; new += t2 - t1; k += 1; most = max(most, abs(a[0] - b[0])); assert a[1] == b[1] and abs(a[0] - b[0]) < 1e-6 * (1 + abs(a[0])), (n, s, level, wide, a, b)
    print("beaten: %d alike, largest difference %.1e bits, %.2f s in Python, %.2f s in C, %d columns left to numpy" % (k, most, old, new, J.asked))


def test_code():
    g = np.random.default_rng(2)
    for n in (12, 33, 1500):
        S = g.normal(-3, 4, (16, n)); S[g.random(S.shape) < 0.2] = -1e3; b = g.normal(-6, 2, n)
        a = max(float(np.mean(np.logaddexp2(q + np.log2(1 - e), b + np.log2(e)))) for q in S for e in E.EPSS); assert abs(a - E._code(list(S), b)) < 1e-10 * abs(a)


def test_short():
    g = np.random.default_rng(3)
    for _ in range(20000):
        x = float(g.choice([g.normal(), 10 ** g.uniform(-9, 9), g.integers(-50, 50) / g.integers(1, 40)])); err = abs(x) * 10 ** g.uniform(-14, 0) + 1e-300
        if x - err <= 0 <= x + err: continue
        for most in (12, 64):
            p, q = simplest(x - err, x + err), W._plain(x - err, x + err, most); assert (q is None and p.denominator > most) or (p.numerator, p.denominator) == q, (x, err, p, q)


def test_judge():
    """whole relations: the judge in C++ against the one in Python; other random rows, so the bits may differ a little"""
    g = np.random.default_rng(6); one = lambda i, m="id": ((i, m),); ab = one(1), ((1, "id"), (2, "id")); same = found = wrong = 0; old = new = 0.0; far = []
    for n in (30, 200, 5000):
        for rep in range(6):
            J = case(g, n); N = E.Native(J.T, [bool(np.nanmin(v) < 0) for v in J.T.V], 1)
            for s in [(one(0), one(1), one(4)), (one(1, "log"), one(2, "log"), one(5, "log")), (((1, "id"), (2, "id")), one(5)), (one(0), one(2), one(4)), (one(0), one(1), one(2), one(4)), (one(3), one(1)), (one(0), one(3), one(5)), ab + (one(5),), (one(1, "sq"), one(4)), (one(2, "inv"), one(5), one(1))]:
                t0 = time.perf_counter(); a = E._finish(J, s, 1000); t1 = time.perf_counter(); b = N.run([[(s, True)]], 1000)[0]; old += t1 - t0; new += time.perf_counter() - t1; found += a is not None
                if (a is None) == (b is None) and (a is None or a.level == b.level and a.target == b.target and np.allclose(a.c, b.c, rtol=1e-9) and abs(a.c0 - b.c0) <= 1e-9 * (1 + abs(a.c0)) and abs(a.share - b.share) < 1e-9 and abs(a.cost - b.cost) < 1e-6): same += 1; far += [abs(a.bits - b.bits) / a.bits] if a else []
                else: print("  differ", n, s, [(f.c, f.c0, f.level, f.target, round(f.share, 3), round(f.bits, 1), f.cost) if f else None for f in (a, b)])
    sg = lambda x: np.array([float("%.1g" % v) for v in x])        # numbers with one digit, and sums of round amounts
    for rep in range(12):
        x, y, z = g.choice([10, 20, 30, 50, 80, 100, 200, 500, 1000, 3000], (3, 40)).astype(float); m = np.exp(g.uniform(0, 5, 40)); V = np.array([x, y, z, x + y + z, x * g.integers(1, 9, 40), sg(m), sg(10 * m * np.exp(0.2 * g.normal(0, 1, 40)))])
        J = E.Judge(E.Table(V, np.array([W._half(v) for v in V]), slice(None))); N = E.Native(J.T, [False] * 7, 1); assert J.T.round[[0, 1, 2, 5, 6]].all()
        for s, law in (((one(0), one(1), one(2), one(3)), True), ((one(5), one(6)), False), ((one(5, "log"), one(6, "log")), False), ((one(0), one(1), one(3)), False)):
            a = E._finish(J, s, 1000, False); b = N.run([[(s, False)]], 1000, False)[0]; assert (a is None) == (b is None) and (not law or a is not None), (rep, s, a, b); wrong = wrong + (a is not None and not law)
    assert wrong <= 1, wrong
    print("judge: %d of 180 alike, %d with a law, bits differ by %.1f %% at most, %.2f s in Python, %.2f s in C++" % (same, found, 100 * max(far), old, new)); assert same >= 176


def test_sets():
    """the sets of terms against their plain description"""
    import families_plain as O; from mlcodec_auto import _sets as N; g = np.random.default_rng(5); old = new = 0.0; sets = 0
    class T: pass
    assert list(E.F) == list(N.FUNCS)
    for L in (1, 2, 3, 6, 17, 40):
        for budget in (3000, 60000):
            K = L + 3; t = T(); t.V = np.array([np.round(g.normal(0, 10 ** g.uniform(-1, 3), 50) + g.choice([0, 1000]), 2) for _ in range(K)]); t.V[g.random(t.V.shape) < 0.03] = np.nan; t.cache = {(i, "top"): float(np.nanmax(np.abs(t.V[i]))) for i in range(K)}
            t.unit = [(None, ("", 1.0), ("d", 0.01745))[g.integers(0, 3)] for _ in range(K)]; live = sorted(g.choice(K, L, replace=False).tolist())
            for k in (2, 3, 4):
                for most in (0, 5, budget): assert np.array_equal(O._near(live, k, most), N._near(live, k, most))
            t0 = time.perf_counter(); a = list(O._families(t, live, budget)); t1 = time.perf_counter(); b = list(N._families(t, live, budget)); old += t1 - t0; new += time.perf_counter() - t1; assert len(a) == len(b)
            for (A, S, c), (B, R, d) in zip(a, b):
                num = {x: i for i, x in enumerate(B)}; assert len(S) == len(R) and set(A) == set(B) and len(num) == len(B) and (c is None) == (d is None) and (c is None or list(c) == list(d)); sets += len(S); assert not len(S) or np.array_equal(np.array([num[x] for x in A])[S], R)
    print("sets: %d alike, %.2f s in plain Python, %.2f s as arrays" % (sets, old, new))


def test_many():
    """a sum of 90 terms: more than the first version in C could compare with an ordinary relation"""
    g = np.random.default_rng(8); V = np.round(g.uniform(0, 100, (91, 900)), 1); V[90] = np.round(V[:90].sum(0), 1); J = E.Judge(E.Table(V, np.full(V.shape, 0.05), slice(None))); N = E.Native(J.T, [False] * 91, 1)
    f = N.run([[(tuple(((i, "id"),) for i in range(91)), True)]], 1000, True)[0]; assert f and f.share == 1 and set(np.abs(f.c)) == {1.0}, f and f.c


if __name__ == "__main__":
    for f in (test_fit, test_beaten, test_code, test_short, test_judge, test_many, test_sets): f(); print(f.__name__, "passed", flush=True)
