"""Step and reference from rounding intervals.

A value stored as T(ref + n * step), T = one rounding to float32 / float64, says ref + n * step lies in the interval of reals that
round to it. With the whole numbers n known, all pairs (ref, step) that satisfy EVERY value form a convex polygon. For a step s
    lo(s) = max_i (L_i - n_i s),   hi(s) = min_i (U_i - n_i s),   gap(s) = lo(s) - hi(s)
gap is convex and piecewise linear, a reference exists exactly where gap(s) <= 0, and its minimum is found by cutting lines: a
handful of evaluations, each of them two reductions over the data (data-parallel). The result is a certificate either way:
a pair that rebuilds every value with no correction at all, or a proof that no single-rounding grid with these n exists.
"""
import numpy as np


def intervals(v):
    """the closed interval of doubles around each float32 that a cast to float32 sends to it (a tie goes to the even mantissa)"""
    v = np.ascontiguousarray(v, np.float32); x = v.astype(np.float64)
    up = np.nextafter(v, np.float32(np.inf)).astype(np.float64); dn = np.nextafter(v, np.float32(-np.inf)).astype(np.float64)
    L, U = (x + dn) / 2, (x + up) / 2                    # exact in double
    odd = (v.view(np.uint32) & 1).astype(bool)
    return np.where(odd, np.nextafter(L, np.inf), L), np.where(odd, np.nextafter(U, -np.inf), U)


def per_level(v, n):
    """one interval per whole number: equal n must give equal values, so the first one of each stands for all"""
    u, i = np.unique(n, return_index=True)
    return u, v[i]


def fit(v, n, s0, iters=60):
    """-> dict(step, ref, gap, evals); gap <= 0 is the certificate"""
    L, U = intervals(v); c = float(np.round(n.mean())); m = n.astype(np.float64) - c
    ev = 0

    def f(s):
        a, b = L - m * s, U - m * s
        i, j = int(a.argmax()), int(b.argmin())
        return a[i] - b[j], m[j] - m[i], a[i], b[j]      # gap, its slope, reference range
    w = max(abs(s0) * 1e-3, 1e-300)
    lo, hi = s0 - w, s0 + w
    fl, fh = f(lo), f(hi); ev += 2
    while fl[1] > 0 and ev < 80: lo -= (hi - lo); fl = f(lo); ev += 1
    while fh[1] < 0 and ev < 80: hi += (hi - lo); fh = f(hi); ev += 1
    best = min(((fl[0], lo, fl), (fh[0], hi, fh)), key=lambda t: t[0])
    for _ in range(iters):
        if fh[1] == fl[1]: break
        s = (fl[0] - fh[0] + fh[1] * hi - fl[1] * lo) / (fh[1] - fl[1])      # where the two cutting lines meet
        if not lo < s < hi: s = (lo + hi) / 2
        if not lo < s < hi: break
        q = f(s); ev += 1
        if q[0] < best[0]: best = (q[0], s, q)
        if q[1] < 0: lo, fl = s, q
        elif q[1] > 0: hi, fh = s, q
        else: break
    g, s, q = best
    return dict(step=s, ref=(q[2] + q[3]) / 2, centre=c, gap=g, evals=ev)


def rebuild(n, r):
    return (r["ref"] + (n.astype(np.float64) - r["centre"]) * r["step"]).astype(np.float32)
