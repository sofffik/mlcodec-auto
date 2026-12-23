"""Values printed with a fixed number of SIGNIFICANT digits, perhaps in another unit: value = c * m * 10^e, m a whole number of D digits.

"%.5g", "%.7e" and most text exports write such numbers. They lie on no single grid (the step grows with the value), but the decimals
of D digits can be counted: K = 1, 2, 3 .. runs through all of them from the smallest exponent up, negative values count down, zero is 0.
K is a whole number again, in the order of the values. c is 1, or the factor of a unit conversion done after the rounding (eV to
kcal/mol: 23.06035), found from the values. What the formula misses, in float steps, is stored as corrections.
"""
import numpy as np

MAXD = {4: 7, 8: 14}                       # one digit more and any value at all would fit
_P10 = np.array([float("1e%d" % i) for i in range(309)])      # the exact table: 10.0 ** 23 differs between machines


def _pow(k):
    return _P10[np.minimum(np.abs(k), 308)]


def split(x, D, c=1.0):
    """finite float64 values -> (m, e): |x| ~ c * m * 10^(e - D + 1), 10^(D-1) <= m < 10^D; m = 0 for zero"""
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        y = np.abs(x) / c
    y = np.where(np.isfinite(y), y, 0.0)
    lo, hi = 10 ** (D - 1), 10 ** D
    with np.errstate(divide="ignore", over="ignore", invalid="ignore", under="ignore"):
        e = np.where(y > 0, np.floor(np.log10(np.where(y > 0, y, 1.0))), 0).astype(np.int64)
        for _ in range(2):                             # log10 may be off by one next to a power of ten
            k = D - 1 - e
            m = np.rint(np.where(k >= 0, y * _pow(k), y / _pow(k)))
            e = e + (m >= hi) - ((m < lo) & (y > 0))
        k = D - 1 - e
        m = np.rint(np.where(k >= 0, y * _pow(k), y / _pow(k)))
    ok = (y > 0) & (m >= lo) & (m < hi)                # next to the smallest and largest numbers the powers of ten run out: such a
    return np.where(ok, m, 0).astype(np.int64), np.where(ok, e, 0)      # value counts as zero, and the correction carries all of it


def values(m, e, neg, D, c, dtype):
    k = D - 1 - e
    f = m.astype(np.float64)
    with np.errstate(over="ignore", under="ignore", invalid="ignore"):
        y = np.where(k >= 0, f / _pow(k), f * _pow(k))   # one correctly rounded operation while |k| <= 22
        if c != 1.0:
            y = y * c
        return np.where(neg, -y, y).astype(dtype)


def count(m, e, neg, D, emin):
    K = (e - emin) * (9 * 10 ** (D - 1)) + (m - 10 ** (D - 1)) + 1
    return np.where(m == 0, 0, np.where(neg, -K, K))


def uncount(K, D, emin):
    a = np.abs(K) - 1
    span = 9 * 10 ** (D - 1)
    e, m = np.divmod(a, span)
    return np.where(K == 0, 0, m + 10 ** (D - 1)), np.where(K == 0, emin, e + emin), K < 0


def _miss(x, D, c, ordi, dtype):
    m, e = split(x, D, c)
    return np.abs(ordi(values(m, e, x < 0, D, c, dtype)) - ordi(x.astype(dtype)))


def _digits(x, c, ordi, dtype, tol):
    """the smallest D that gives nearly all of a sample back within tol float steps, or 0"""
    for D in range(1, MAXD[dtype.itemsize] + 1):
        if np.count_nonzero(_miss(x, D, c, ordi, dtype) > tol) <= 0.01 * x.size:
            return D
    return 0


def _factor(x, D, s):
    """the factor in its shortest form near s: x / decimal agrees over all values up to rounding"""
    m, e = split(x, D, s)
    k = m > 0
    d = values(m[k], e[k], np.zeros(int(k.sum()), bool), D, 1.0, np.float64)
    c = float(np.median(np.abs(x[k]) / d))
    best = None
    for p in range(1, 18):
        q = float("%.*g" % (p, c))
        if abs(q / c - 1) < 1e-12 or p == 17:
            best = q
            break
    return best


def find(v, ordi, detect):
    """v: finite float32 / float64, flat -> dict(D, c) or None. A sample decides; the caller checks every value."""
    dtype = v.dtype
    step = max(1, v.size // 4096)
    x = v[::step].astype(np.float64)
    x = x[x != 0]
    if x.size < 64 or np.unique(x).size < 32:
        return None
    tol = 1 if dtype.itemsize == 4 else 4
    D = _digits(x, 1.0, ordi, dtype, 0 if dtype.itemsize == 4 else 1)
    plain = dict(D=D, c=1.0) if D else None
    if dtype.itemsize == 4 or 0 < D <= 7:              # a factor on top of float32: too few bits left to tell it from chance
        return plain
    a = np.abs(v[:: max(1, v.size // (1 << 18))].astype(np.float64))
    t = float(np.median(a[a > 0])) if (a > 0).any() else 0.0
    w = a[(a >= t) & (a < 2 * t)]
    if w.size < 256:
        return plain
    r = detect(w)
    if r is None or not r["step"] > 0:
        return plain
    c = float(r["step"]); c /= 10.0 ** np.floor(np.log10(c))
    for D in range(3, min(11, D - 1 if D else 11)):       # a product has more digits than its factors: 6 digits * 23.06035 has 13
        if np.count_nonzero(_miss(x, D, c, ordi, dtype) > 1 << 24) <= 0.02 * x.size:      # c is only known to 1e-10 or so yet
            c = _factor(x, D, c)
            c = min((float("%.17ge%d" % (c, j)) for j in (0, 1, 2, 3, 4, -1, -2, -3)),      # 23.06035 and 2.306035 round differently
                    key=lambda q: np.count_nonzero(_miss(x, D, q, ordi, dtype)))
            e = split(x, D, c)[1]                      # inside one decade a factor says no more than a plain grid does
            if np.count_nonzero(_miss(x, D, c, ordi, dtype) > tol) <= 0.02 * x.size and np.unique(e, return_counts=True)[1].max() < 0.9 * e.size:
                return dict(D=D, c=c)
            return plain
    return plain
