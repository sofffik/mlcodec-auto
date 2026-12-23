"""Step and reference from rounding intervals, and the scales hidden in whole numbers.

Intervals. A float32 v stored as T(ref + n * step), T = one rounding, says that ref + n * step lies in the interval of reals that
round to v. With the whole numbers n known, all pairs (ref, step) that satisfy EVERY value form a convex polygon. For a step s
    gap(s) = max_i (L_i - n_i s) - min_i (U_i - n_i s)
is convex and piecewise linear, and a reference exists exactly where gap(s) <= 0. Its minimum is found by cutting lines, a
handful of evaluations of two reductions each. Either way the answer is a certificate: a pair that rebuilds every value with no
correction (and the whole range of such steps), or a proof that no grid with these n and a single rounding exists.
"""
import numpy as np


def intervals(v):
    """the closed interval of doubles around each float32 that a cast to float32 sends to it (a tie goes to the even mantissa)"""
    x = v.astype(np.float64)
    with np.errstate(over="ignore"):
        up = np.nextafter(v, np.float32(np.inf)).astype(np.float64)
        dn = np.nextafter(v, np.float32(-np.inf)).astype(np.float64)
    L, U = (x + dn) / 2, (x + up) / 2                          # exact in double
    odd = (v.view(np.uint32) & 1).astype(bool)
    return np.where(odd, np.nextafter(L, np.inf), L), np.where(odd, np.nextafter(U, -np.inf), U)


def per_level(v, n):
    """one value per whole number (equal n must give equal values): (n, v) of each number that occurs"""
    lo, hi = int(n.min()), int(n.max())
    if hi - lo + 1 > 4 * n.size:
        u, i = np.unique(n, return_index=True)
        return u, v[i]
    at = np.full(hi - lo + 1, -1, np.int64)
    at[n - lo] = np.arange(n.size)
    k = np.flatnonzero(at >= 0)
    return k + lo, v[at[k]]


def fit(v, n, s0, origin=False, span=True):
    """v: float32 values, n: their whole numbers (one of each is enough), s0: a step near the answer.
    -> dict(step, ref, gap, range): value = float32(ref + n * step); gap <= 0 is the certificate, range then holds the
    smallest and largest step that fit. origin: the reference is 0 (value = float32(n * step)). None: no answer"""
    L, U = intervals(v)
    if not (np.isfinite(L).all() and np.isfinite(U).all()) or not s0 > 0:
        return None
    m = n.astype(np.float64)
    if origin:                                                  # n s in [L, U]: one interval per value
        k = m != 0
        if not k.any() or ((L > 0) | (U < 0))[~k].any():
            return None
        a, b = L[k] / m[k], U[k] / m[k]
        lo, hi = float(np.minimum(a, b).max()), float(np.maximum(a, b).min())
        return dict(step=(lo + hi) / 2, ref=0.0, gap=lo - hi, range=(lo, hi) if lo <= hi else None)
    c = float(np.rint(m.mean()))
    m = m - c

    def f(s):
        a, b = L - m * s, U - m * s
        i, j = int(a.argmax()), int(b.argmin())
        return float(a[i] - b[j]), float(m[j] - m[i]), float(a[i] + b[j]) / 2      # gap, its slope, the middle reference
    w = s0 * 1e-3
    lo, hi = s0 - w, s0 + w
    fl, fh = f(lo), f(hi)
    for _ in range(60):
        if fl[1] <= 0: break
        lo -= hi - lo; fl = f(lo)
    for _ in range(60):
        if fh[1] >= 0: break
        hi += hi - lo; fh = f(hi)
    a, fa, b, fb = lo, fl, hi, fh
    best = min((fl[0], lo, fl), (fh[0], hi, fh))
    for _ in range(60):
        if fb[1] == fa[1]: break
        s = (fa[0] - fb[0] + fb[1] * b - fa[1] * a) / (fb[1] - fa[1])              # where the two cutting lines meet
        if not a < s < b: s = (a + b) / 2
        if not a < s < b: break
        q = f(s)
        best = min(best, (q[0], s, q))
        if q[1] < 0: a, fa = s, q
        elif q[1] > 0: b, fb = s, q
        else: break
    gap, s, q = best
    rng = None
    if gap <= 0 and span:                                       # the two ends of gap <= 0, by the line through each outer point
        ends = []
        for out, fo in ((lo, fl), (hi, fh)):
            x, fx = out, fo
            for _ in range(60):                                 # Newton from outside on a convex function: never overshoots
                if fx[0] <= 0 or fx[1] == 0: break
                y = x - fx[0] / fx[1]
                if y == x or (y - s) * (out - s) <= 0: break
                x, fx = y, f(y)
            ends.append(float(x))
        rng = (ends[0], ends[1])
    return dict(step=float(s), ref=float(q[2] - c * s), gap=float(gap), range=rng)


_SCALES = sorted({m * 10 ** k for m in (1, 2, 5) for k in range(1, 13)} | {2 ** k for k in range(2, 41)})


def scale(n):
    """a coarser grid that many of the whole numbers sit on -> (g, c, saved bits a value) or None: a share p of all n is
    c modulo g, far more than the 1 / g of a grid that means nothing. Traded volumes are whole numbers of a small unit, most of
    them also whole numbers of a hundred or a thousand of it."""
    if n.size < 256:
        return None
    k = min(4096, n.size)
    x = n[(np.arange(k) * (n.size / k)).astype(np.int64)]
    top = int(x.max()) - int(x.min())
    if top < 16:
        return None
    cand = [g for g in _SCALES if g <= top]
    i = np.random.default_rng(1).integers(0, k, (3, 1000))      # the divisors the data shows by itself: of random triples
    d = np.gcd(np.abs(x[i[0]] - x[i[1]]), np.abs(x[i[0]] - x[i[2]]))
    u, c = np.unique(d[d > 1], return_counts=True)
    cand += [int(g) for g in u[np.argsort(-c, kind="stable")[:12]]]
    best = None
    for g in dict.fromkeys(cand):
        r = np.sort(x % g)
        e = np.flatnonzero(np.r_[True, r[1:] != r[:-1], True])  # runs of equal residues
        j = int(np.diff(e).argmax())
        p = (e[j + 1] - e[j]) / k
        h = 0.0 if p >= 1 else -p * np.log2(p) - (1 - p) * np.log2(1 - p)
        saved = p * np.log2(g) - h                              # the residue costs h + (1 - p) log2 g instead of log2 g
        if p * g > 4 and (best is None or saved > best[2]):
            best = (g, int(r[e[j]]), saved)
    return best if best is not None and best[2] > 0.1 else None


def decimal_vote(v, grids, share=0.6):
    """the decimal M for which float(rint(v M) / M) == v holds for most values though not for all -> bool mask of the others,
    or None. The M with the smallest estimated size on a sample is taken."""
    k = min(4096, v.size)
    s = v[(np.arange(k) * (v.size / k)).astype(np.int64)]
    lim, full = (2.0 ** 52, 64) if v.dtype == np.float64 else (2.0 ** 22, 32)

    def on(x, M):
        with np.errstate(invalid="ignore", over="ignore"):
            n = np.rint(x.astype(np.float64) * M)
            return (np.abs(n) < lim) & ((n / M).astype(x.dtype) == x) & ~((n == 0) & np.signbit(x)), n
    best = None
    for M in grids:
        ok, n = on(s, M)
        p = float(ok.mean())
        if p < share:
            continue
        cost = p * np.log2(float(np.ptp(n[ok])) + 1) + (1 - p) * (full + 4)
        if best is None or cost < best[0]:
            best = (cost, M)
    if best is None:
        return None
    ok = on(v, best[1])[0]
    return None if ok.all() or ok.mean() < share else ~ok
