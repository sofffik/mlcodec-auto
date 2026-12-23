"""Values that do not share a grid because each has its own precision: columns glued together from several sources, with 6 decimals here, 11
there, and float32 numbers in between. Every value gets a class: the least number of decimals (0..15) that rebuilds it, 16 for a float32,
17 for all 64 bits. A decimal scale per value is known (Elf, VIREL); the classes for float32 and for the rest sit beside it.
Copyright (c) 2026 Sofia Budman. PolyForm Noncommercial 1.0.0; any commercial use needs a written licence (LICENSE.md)."""
import numpy as np

POW = np.array([float("1e%d" % s) for s in range(16)])
CLASSES = 18


def split(x, ordi):
    """float64 values -> (class of each value, whole number of each value)"""
    x = np.ascontiguousarray(x)
    k = np.full(x.size, 17, np.int64)
    v = ordi(x).astype(np.int64)
    with np.errstate(all="ignore"):
        f = x.astype(np.float32)
        single = f.astype(np.float64) == x
        left = np.flatnonzero(np.isfinite(x) & ~((x == 0) & np.signbit(x)))
        for s in range(16):
            if s == 9:                                 # a float32 needs 9 digits or so: more decimals than that say it is one
                left = left[~single[left]]
            y = x[left]
            n = np.rint(y * POW[s])
            ok = (np.abs(n) < 2.0 ** 52) & (n / POW[s] == y)
            at = left[ok]
            k[at] = s
            v[at] = n[ok].astype(np.int64)
            left = left[~ok]
            if not left.size:
                break
    at = np.flatnonzero((k == 17) & single)
    k[at] = 16
    v[at] = ordi(np.ascontiguousarray(f[at]))
    return k, v


def join(k, parts, unordi):
    """the classes and, for each class that occurs, its whole numbers in order -> float64 values"""
    out = np.empty(k.size, np.float64)
    for c, v in parts:
        if c < 16:
            y = v.astype(np.float64) / POW[c]
        elif c == 16:
            y = unordi(v, np.dtype(np.float32)).astype(np.float64)
        else:
            y = unordi(v, np.dtype(np.float64))
        out[k == c] = y
    return out
