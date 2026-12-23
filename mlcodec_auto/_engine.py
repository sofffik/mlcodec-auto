"""The search for laws in a table. A fixed set of formula shapes, no list of named laws, and the same bar for every kind of formula:

1. Atoms (a column under a function, or a product of two) are put together in order of complexity; a family that has more sets than
   the budget keeps the columns that stand nearest to each other.
2. The C screen asks of each set whether a constant plus a combination of its atoms is zero within the rounding of the numbers.
3. One judge for all formulas. (a) The misses must look like rounding plus spoiled rows, not like a smooth error of free width: whichever
   describes them in fewer bits wins. (b) Every column must earn its place: the law against the same law with that column's part
   guessed from the others, over the distinct rows, less the digits of the constants and the number of formulas tried.
4. The same search on a twin of the table, its numbers moved by a few last digits, where no law can be: its best find is the bar.
5. A law whose gradient lies in the span of the gradients of simpler laws follows from them and is left out.
"""
import ctypes
import os
import time
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from functools import lru_cache
from math import erf, log, log2, log10, pi, sqrt

import numpy as np

from ._sets import _families

EPS = 1e-9
SURE = 10.0                                                     # bits left after all costs; how often a law is false was measured, see docs/RESULTS.md
_here = os.path.dirname(os.path.abspath(__file__))
_lib = None
THREADS = int(os.environ.get("MLCODEC_AUTO_THREADS") or 0)       # 0: as many as there are cores, 16 at most
SLOW = bool(os.environ.get("MLCODEC_AUTO_SLOW"))                 # the judge in Python, as a check of the one in C++
TALK = bool(os.environ.get("MLCODEC_AUTO_TALK"))


def _load():
    global _lib
    if _lib is None:
        P, I = ctypes.c_void_p, ctypes.c_int64
        for d in (os.environ.get("MLCODEC_AUTO_LIB_DIR", ""), os.path.join(_here, "_lib"), _here):
            for n in ["fdlw.dll"] if os.name == "nt" else ["libfdlw.so", "libfdlw.dylib"]:
                if d and os.path.exists(os.path.join(d, n)):
                    L = ctypes.CDLL(os.path.join(d, n)); wide = os.path.join(d, n.replace("fdlw", "fdlw2"))
                    if L.fdlw_wide() and os.path.exists(wide) and not os.environ.get("MLCODEC_AUTO_PLAIN"):
                        L = ctypes.CDLL(wide)
                    L.fdlw_fit.restype = L.fdlw_signs.restype = I
                    L.fdlw_fit.argtypes = [P, P, I, P, I, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint64, P]
                    L.fdlw_signs.argtypes = [P, P, I, P, I, ctypes.c_int, P, ctypes.c_int, ctypes.c_int, ctypes.c_uint64, P]
                    L.fdlw_simple.restype = I; L.fdlw_simple.argtypes = [P, P, I, P, I, ctypes.c_int, ctypes.c_int, ctypes.c_double, ctypes.c_uint64, P]
                    for f, a in ((L.fdlw_quot, [P, ctypes.c_int, P, P, P]), (L.fdlw_hit, [P, ctypes.c_int, P, P]), (L.fdlw_agree, [P, ctypes.c_int, P, P, P])): f.restype = I; f.argtypes = a
                    L.fdlj_table.restype = P; L.fdlj_table.argtypes = [ctypes.c_int, I] + [P] * 6; L.fdlj_glance.restype = L.fdlw_own.restype = None; L.fdlj_glance.argtypes = [P, P, I, P, I, ctypes.c_int, ctypes.c_int, P]; L.fdlw_own.argtypes = [I, P, P, ctypes.c_double, P]; L.fdlj_free.restype = None; L.fdlj_free.argtypes = [P]; L.fdlj_run.restype = I; L.fdlj_run.argtypes = [P, I, P, ctypes.c_int, P, P, ctypes.c_double, ctypes.c_int, I, ctypes.c_int, P, P]
                    L.fdlw_beaten.restype = I; L.fdlw_beaten.argtypes = [I, ctypes.c_int, ctypes.c_int, ctypes.c_int] + [P] * 6 + [ctypes.c_double] * 3 + [P]; L.fdlw_code.restype = ctypes.c_double; L.fdlw_code.argtypes = [P, ctypes.c_int, I, P]; _lib = L; return L
        raise RuntimeError("mlcodec_auto: the C library fdlw is missing (build_lib.py)")
    return _lib


class _Frame(ctypes.Structure):
    _fields_ = [("n", ctypes.c_int64), ("m", ctypes.c_int32), ("p", ctypes.c_int32), ("mode", ctypes.c_int32), ("pad", ctypes.c_int32), ("eps", ctypes.c_double), ("lead", ctypes.c_double), ("fac", ctypes.c_double), ("scale", ctypes.c_double),
                ("A", ctypes.c_void_p), ("W", ctypes.c_void_p), ("on", ctypes.c_void_p)]


class Allow:
    """the largest residual that rounding explains, for y = c x + c0 with y the atom number t: a function of c (None: all 0), and the fits that need it, in C.
    A: atoms x rows; parts: for every column [(atom, what a unit of that atom's factor lets it miss)]; mode 0 none of them, 1 the largest, 2 all"""
    def __init__(self, A, parts, t, mode, eps, lead=1.0, fac=1.0, scale=1.0):
        self.L = _load(); self.t = t; self.A = np.ascontiguousarray(A, float); m, n = self.A.shape; W = [w for q in parts for _, w in q]; self.on = np.zeros((max(len(parts), 1), m), np.int32); b = 0
        for i, q in enumerate(parts):
            for j, _ in q:
                b += 1; self.on[i, j] = b
        self.W = np.array(W, float).reshape(len(W), n) if W else np.zeros((1, n)); self.F = _Frame(n, m, len(parts), mode if W else 0, 0, eps, lead, fac, scale, self.A.ctypes.data, self.W.ctypes.data, self.on.ctypes.data); self.at = ctypes.addressof(self.F)

    def times(self, x):
        o = object.__new__(Allow); o.L, o.t, o.A, o.W, o.on = self.L, self.t, self.A, self.W, self.on; o.F = _Frame.from_buffer_copy(self.F); o.F.scale *= x; o.at = ctypes.addressof(o.F); return o

    def _both(self, c):
        m, n = self.A.shape; c = np.zeros(m) if c is None else np.ascontiguousarray(c, float); a = np.empty((2, n)); self.L.fdlw_quot(self.at, self.t, c.ctypes.data, a[0].ctypes.data, a[1].ctypes.data); return a

    def __call__(self, c):
        return self._both(c)[0]

    def off(self, c):
        """|residual| / allowance"""
        return self._both(c)[1]

    def hit(self, c):
        """-> share of the rows within the allowance, mean miss cut at 2"""
        c = np.ascontiguousarray(c, float); o = np.empty(2); self.L.fdlw_hit(self.at, self.t, c.ctypes.data, o.ctypes.data); return float(o[0]), float(o[1])

    def fit(self, fixed, start):
        """-> (True, coefficients or None) or (False, None): the terms depend on each other, numpy decides"""
        m = len(self.A); c = np.zeros(m); u = np.zeros(m, np.uint8)
        for i, x in fixed.items():
            c[i] = x; u[i] = 1
        if start is not None:
            start = np.ascontiguousarray(start, float)
        r = self.L.fdlw_agree(self.at, self.t, u.ctypes.data, c.ctypes.data, None if start is None else start.ctypes.data); return r != 2, c if r == 1 else None


# ---------------------------------------------------------------- atoms
def _la(x): return np.log(np.abs(x))


F = {"id": (lambda x: x, lambda x: np.ones_like(x)), "log": (_la, lambda x: 1 / x), "sq": (np.square, lambda x: 2 * x), "inv": (lambda x: 1 / x, lambda x: -1 / x ** 2), "isq": (lambda x: x ** -2.0, lambda x: -2 * x ** -3.0),
     "sqrt": (np.sqrt, lambda x: 0.5 / np.sqrt(x)), "exp": (np.exp, np.exp), "sin": (np.sin, np.cos), "cos": (np.cos, lambda x: -np.sin(x)),
     "lsin": (lambda x: _la(np.sin(x)), lambda x: 1 / np.tan(x)), "lcos": (lambda x: _la(np.cos(x)), lambda x: -np.tan(x)),
     "ltan": (lambda x: _la(np.tan(x)), lambda x: 2 / np.sin(2 * x)), "lsinh": (lambda x: _la(np.sinh(x)), lambda x: 1 / np.tanh(x))}
TURN = (("", 1.0, 2 * pi), ("h", pi / 12, 24.0), ("d", pi / 180, 360.0))      # an angle in radians, hours or degrees, by the range of the column
LOGS = ("log", "lsin", "lcos", "ltan", "lsinh")


SPECIAL = (pi, 180 / pi, log(10), 1 / log(10), log(2), 1 / log(2))


@lru_cache(200000)
def bits_of(x):
    """what a constant costs: its digits as printed, or as a small fraction, or as a small fraction of one of a few well-known numbers"""
    if not np.isfinite(x):
        return 1e9
    x = abs(x); d = ("%.10g" % x).split("e")[0].replace(".", "").strip("0"); cost = 0.0 if x == 0 else 1.0 if d == "1" else 1.0 + 3.32 * len(d)
    if cost > 8:
        for u, more in ((1.0, 3.0),) + tuple((u, 13.0) for u in SPECIAL):
            q = Fraction(x / u).limit_denominator(64)
            if q and q.numerator < 4096 and abs(float(q) * u - x) <= 1e-9 * x:
                cost = min(cost, more + 1.66 * log2(q.numerator) + 1.66 * log2(q.denominator))
    return cost + (2 * max(0.0, log2(1 + abs(log10(x))) - 2) if x else 0.0)      # and its size, when that is far from 1


def _price(atoms):
    """what a factor costs in a formula: with a logarithm on one side only, its base is free to choose, so 2.5 / ln 10 costs as much as 2.5 and the word log10"""
    ones = [len(a) == 1 and a[0][1] in LOGS for a in atoms]
    return (lambda x: min(bits_of(x), 2 + bits_of(x * log(10)), 2 + bits_of(x / log(10)))) if any(ones) and not all(ones) else bits_of


def _words(atoms):
    """what the functions in a formula cost: one of a dozen, named once"""
    return log2(len(F)) * len({m for a in atoms for _, m in a if m not in ("id", "log")} | {"log" for a in atoms if a[0][1] == "log" and not all(len(b) == 1 and b[0][1] in LOGS for b in atoms)})


def _round(v, h):
    """printed with one or two significant digits (20, 300), or an exact number that happens to be round: nobody can tell from the column"""
    q = np.isfinite(v) & (v != 0); return bool(q.any() and h[q].max() > 1.5 * h[q].min() and np.min(h[q] / np.abs(v[q])) >= 0.0049)


class Table:
    """columns with the half width of their rounding; atoms are evaluated on demand on a fixed set of rows"""
    def __init__(self, V, H, rows, unit=None):
        self.V, self.H = V[:, rows], H[:, rows]; self.K, self.n = self.V.shape; self.whole = ((self.H == 0.5) | ~np.isfinite(self.V)).all(1); self.fine = np.array([1.2e-7 if v.size and np.array_equal(v, v.astype(np.float32).astype(float)) else 0.0 for v in (np.where(np.isfinite(v) & (np.abs(v) < 3e38), v, 0) for v in self.V)]); self.cache = {}; self.unit = []
        self.round = np.array([_round(v, h) for v, h in zip(self.V, self.H)], bool)
        with np.errstate(all="ignore"):
            for v in self.V:
                f = v[np.isfinite(v)]; m = float(np.abs(f).max()) if f.size else 0.0
                self.unit.append(next(((s, u) for s, u, turn in TURN if m <= 1.0001 * turn), None) if m > 0 else None); self.unit[-1] = self.unit[-1] if self.unit[-1] else None
                self.cache[len(self.unit) - 1, "top"] = m
        self.unit = self.unit if unit is None else unit

    def one(self, i, m):
        """-> value, derivative of a column under a function"""
        if (i, m) not in self.cache:
            f, d = F[m]; x = self.V[i]; u = self.unit[i][1] if m in ("sin", "cos", "lsin", "lcos", "ltan") else 1.0
            with np.errstate(all="ignore"):
                y, g = f(x * u), d(x * u) * u; bad = ~np.isfinite(y) | ~np.isfinite(g)
                if m in LOGS:
                    bad |= np.abs(g) * self.H[i] > 0.2                # known to worse than 20 %: its logarithm says nothing
            self.cache[i, m] = np.where(bad, np.nan, y), np.where(bad, np.nan, g)
        return self.cache[i, m]

    def atom(self, a):
        """a: ((column, function), ...) -> value, {column: derivative}"""
        v, d = self.one(*a[0]); d = {a[0][0]: d}
        for i, m in a[1:]:
            w, e = self.one(i, m); d = {j: x * w for j, x in d.items()}; d[i] = d.get(i, 0) + v * e; v = v * w
        return v, d

    def matrix(self, atoms):
        X = np.empty((len(atoms), self.n)); H = np.empty_like(X)
        for j, a in enumerate(atoms):
            v, d = self.atom(a); X[j] = v; H[j] = sum(np.abs(g) * self.H[i] for i, g in d.items())
        X[~np.isfinite(H)] = np.nan; return X, np.where(np.isfinite(X), H, 0.0)


# ---------------------------------------------------------------- families of sets, simple ones first
def families(T, live, budget, store=None):
    """_families, from the store (of one table and its twin) when nothing they look at has changed"""
    key = budget, tuple((i, bool(np.nanmin(T.V[i]) >= 0), bool(0.5 < T.cache[i, "top"] < 300), T.cache[i, "top"] < 20, T.unit[i]) for i in live)
    if store is None:
        yield from _families(T, live, budget); return
    if store.get("key") != key:
        store.clear(); store["key"] = key; store["got"] = []; store["rest"] = _families(T, live, budget)
    got = store["got"]; n = 0
    while True:
        while n < len(got):
            yield got[n]; n += 1
        x = next(store["rest"], None)
        if x is None:
            return
        got.append(x)


# ---------------------------------------------------------------- the judge
EDGE = np.array([0, 1.0001, 1.5, 2, 3, 5, 9, 17, 33, 65, 1e300])
def _shapes():
    out = []
    for a in 0.577 * 2.0 ** (np.arange(0, 15) / 2):              # no narrower than rounding itself can be
        z = EDGE[:-1] / a, EDGE[1:] / a
        for c in (lambda x: erf(min(x, 40) / sqrt(2)), lambda x: 2 / pi * np.arctan(x), lambda x: 1 - np.exp(-min(x, 700) * sqrt(2))):
            out.append([max(c(hi) - c(lo), 1e-12) for lo, hi in zip(*z)])
    return np.array(out)
SHAPES = _shapes(); MIX = np.concatenate([[1e-9, 1e-4, 1e-3], np.linspace(0.005, 0.995, 100), [0.999, 0.9999, 1 - 1e-9]])


def _smooth(z, far):
    """bits by which rounding plus spoiled rows describes the misses better than any smooth error does. z, far: |residual| / allowance of
    the law and of the law with shuffled values"""
    n = np.histogram(z, EDGE)[0].astype(float); q = np.histogram(far, EDGE)[0] + 0.5; q = q / q.sum(); on = np.zeros(len(n)); on[0] = 1
    u = n > 0; ll = np.log2(MIX[:, None, None] * np.vstack([on, SHAPES])[:, u] + ((1 - MIX[:, None]) * q[u])[:, None]) @ n[u]; ll = ll.max(0); return ll[0] - ll[1:].max()


EPSS = np.array([1e-4, 0.01, 0.03, 0.1, 0.2, 0.3, 0.45, 0.6])


def _code(shapes, broad):
    """bits a row of the best of these densities (log2, shapes x rows), each mixed with a broad one for spoiled rows"""
    S = np.ascontiguousarray(shapes, float); broad = np.ascontiguousarray(broad, float); x = _load().fdlw_code(S.ctypes.data, len(S), broad.size, broad.ctypes.data)
    return x if x == x else max(float(np.mean(np.logaddexp2(q + np.log2(1 - e), broad + np.log2(e)))) for q in shapes for e in EPSS)


def _bell(r, s):
    """log2 density of misses r under a normal and a two-sided exponential error of size s"""
    z = np.abs(r) / s; return [-0.5 * z * z * 1.442695 - np.log2(s * 2.5066283), -z * 2.040279 - np.log2(s * 1.4142136)]


def _ls(Q, y, rcond):
    """least squares y = c Q; no answer from the library: ridge of the size of the cut-off"""
    if not (np.isfinite(Q).all() and np.isfinite(y).all()):
        return np.full(len(Q), np.nan)
    try:
        return np.linalg.lstsq(Q.T, y, rcond=rcond)[0]
    except np.linalg.LinAlgError:
        G = Q @ Q.T; return np.linalg.solve(G + rcond * (np.trace(G) + 1e-300) * np.eye(len(G)), Q @ y)


def _other(g, n):
    """a random order in which no row keeps its place"""
    a = g.permutation(n); b = np.empty(n, int); b[a] = np.roll(a, 1); return b


class Judge:
    def __init__(self, T, seed=0):
        self.T, self.g = T, np.random.default_rng(seed); self.memo = {}; self.kinds = {}; self.slow = False; self.asked = 0

    def parts(self, atoms):
        """-> rows where all atoms exist, values, derivatives by column, distinct rows"""
        key = tuple(atoms); got = self.memo.get(key)
        if got is None:                                          # several threads may be here: nothing is read back from the store
            A, D = zip(*(self.T.atom(a) for a in atoms)); cols = sorted({i for a in atoms for i, _ in a}); ok = np.isfinite(A).all(0)
            for d in D:
                for x in d.values():
                    ok &= np.isfinite(x)
            r = np.flatnonzero(ok)
            V = self.T.V[cols][:, r]; code = np.unique(np.random.default_rng(5).random(len(cols)) @ (V / (np.abs(V).max(1, keepdims=True, initial=0) + 1e-300)), return_inverse=True)[1].ravel()
            if r.size > 40:                                      # no single point on more than 2 % of the rows; evidence counts different rows only
                o = np.argsort(code, kind="stable"); q = code[o]; first = np.flatnonzero(np.r_[True, q[1:] != q[:-1]]); place = np.empty(r.size, int); place[o] = np.arange(r.size) - np.repeat(first, np.diff(np.r_[first, r.size]))
                keep = place < max(1, r.size // 50); r, code = r[keep], code[keep]
            self.kinds[key] = np.unique(code, return_inverse=True)[1].ravel() + 1 if r.size else np.ones(1, int)
            if len(self.memo) > 200:
                self.memo.clear()
            got = self.memo[key] = r, np.array([a[r] for a in A]), [{i: x[r] for i, x in d.items()} for d in D], cols
        return got

    def sharp(self, level, i):
        return i != level // 10 - 10 if level >= 100 else level > 10 and self.T.whole[i]

    def allow(self, atoms, c, level):
        """the largest residual that rounding explains; level 0 none, 1 the coarsest number, 2 all numbers; 11, 12 the same with
        whole numbers taken as exact; 100 + 10 i + 1 only column i is rounded, the others were known as printed"""
        r, A, D, cols = self.parts(atoms); counts = self.T.whole[cols].all() and all(m in ("id", "sq") for x in atoms for _, m in x) and np.all(c == np.rint(c)) and np.abs(c).max() < 1e6
        a = (1e-16 if counts and level % 10 == 0 or counts and level > 10 else EPS) * (np.abs(c)[:, None] * np.abs(A)).sum(0) + 1e-300      # sums of whole numbers are exact, however large
        if level % 10 == 0:                                       # numbers kept as float32 are no better than that
            a = a + sum((self.T.fine[i] * np.abs(self.T.V[i][r]) * np.abs(sum(c[j] * D[j][i] for j in range(len(atoms)) if i in D[j])) for i in cols if self.T.fine[i] and not self.T.whole[i]), 0.0)
        if level:
            t = np.array([np.abs(sum(c[j] * D[j][i] for j in range(len(atoms)) if i in D[j])) * (0.0 if self.sharp(level, i) else self.T.H[i][r]) for i in cols]); a = (a if level > 10 else a * 1e-4) + 1.0001 * (t.max(0) if level % 10 == 1 else t.sum(0))
        return a

    def frame(self, atoms, t, level, sub):
        """allow() on the rows sub as a function of the numbers in atom t = c . others + c0"""
        r, A, D, cols = self.parts(atoms); T = self.T; q = r[sub]; mine = lambda i: [j for j in range(len(atoms)) if i in D[j]]
        if level % 10 == 0:
            P = [[(j, D[j][i][sub] * (T.fine[i] * np.abs(T.V[i][q]))) for j in mine(i)] for i in cols if T.fine[i] and not T.whole[i]]; return Allow(A[:, sub], P, t, 2, EPS)
        P = [[(j, D[j][i][sub] * T.H[i][q]) for j in mine(i)] for i in cols if not self.sharp(level, i)]; return Allow(A[:, sub], P, t, 1 if level % 10 == 1 else 2, EPS, 1.0 if level > 10 else 1e-4, 1.0001)

    def alone(self, atoms, c, i):
        """what the rounding of column i does to the law"""
        r, A, D, cols = self.parts(atoms); return self.T.H[i][r] * np.abs(sum(c[j] * D[j][i] for j in range(len(atoms)) if i in D[j]))

    def beaten(self, atoms, c, c0, level, wide=1.0):
        """an ordinary smooth relation with an error of free size (straight or bent, in the numbers or their logarithms) tells a column of
        the law from the others. -> the most bits, over the columns, by which it does better than the law, its own numbers paid, those of
        the law not; and the rows. If that is more than the law's numbers cost, the columns are related, but not by this law"""
        r, A, D, cols = self.parts(atoms); g = np.random.default_rng(9); q = np.arange(r.size) if r.size <= 1500 else np.sort(g.choice(r.size, 1500, replace=False)); n = q.size
        worst = -1e9 if c0 == 0 and np.all(np.abs(c) == 1) else 1e9      # too few rows to compare with anything: only a plain sum may stand
        seen = []; R = (c @ A + c0)[q]; V = self.T.V[cols][:, r[q]]; T = self.allow(atoms, c, level)[q] * wide; G = np.array([np.abs(sum(c[j] * D[j][i] for j in range(len(atoms)) if i in D[j]))[q] for i in cols]) + 1e-300
        h = np.array([0.0 * T if self.sharp(level, i) else self.T.H[i][r[q]] for i in cols]) * G; sure = np.maximum(np.sqrt((h ** 2).sum(0) / 3) if level % 10 == 2 else h.max(0) / 1.732, 0.3 * T / wide) * wide
        part_n = self.kinds[tuple(atoms)].max() / r.size; logs = (V != 0).all(0).mean() > 0.95; own = 1.4826 * float(np.median(np.abs(R))) + 1e-300; part = 1.4826 * float(np.median(np.abs(R) / sure)) + 1e-9      # misses smaller than the rounding allows speak for the law
        best = np.array([-np.inf]); L = _load(); C = [np.ascontiguousarray(x, float) for x in (V, R, T, sure)]
        for k in range(len(cols)):
            hk = np.ascontiguousarray(self.T.H[cols[k]][r[q]], float); best[0] = -np.inf
            if not self.slow and L.fdlw_beaten(n, len(cols), k, int(logs), C[0].ctypes.data, hk.ctypes.data, G[k].ctypes.data, C[2].ctypes.data, C[3].ctypes.data, C[1].ctypes.data, own, part, n * part_n, best.ctypes.data) == 1:
                seen += [float(best[0])] if best[0] > -np.inf else []; continue
            self.asked += 1                                       # terms that depend on each other: numpy's way
            y = V[k]; sd = float(np.std(y)) or 1.0; mid = float(np.median(y)); far = float(np.mean(np.abs(y - mid))) + 1e-300; broad = np.maximum(-np.abs(y - mid) / far * 1.442695 - np.log2(2 * far), -40 - np.log2(sd)); u = 2 * self.T.H[cols[k]][r[q]]      # printed numbers: no density finer than the last digit
            top = -np.log2(np.maximum(u, 1e-12 * sd)); j = np.log2(G[k]); law = _code([np.minimum(x + j, top) for x in ([np.where(np.abs(R) <= T, -np.log2(2 * T), -1e3)] + [b for a in (0.7, 1.0, 1.5, 2.5) for f in (np.minimum(a * own, sure), np.minimum(a * part, 1.0) * sure) for b in _bell(R, np.maximum(f, 1e-12 * sd * G[k]))] + _bell(R, sure)[:1])], broad); o = [i for i in range(len(cols)) if i != k]
            for space in ("id", "log") if logs else ("id",):
                ok = (V != 0).all(0) if space == "log" else np.ones(n, bool); W = np.log(np.abs(V[:, ok])) if space == "log" else V; jac = -np.log2(np.abs(V[k][ok])) if space == "log" else 0.0; Z = W[o]; Z = (Z - Z.mean(1, keepdims=True)) / np.maximum(Z.std(1, keepdims=True), 1e-300)
                for bent in (False, True) if len(o) <= 3 else (False,):
                    B = np.vstack([Z] + ([Z[i:i + 1] * Z[i:] for i in range(len(o))] if bent else []) + [np.ones(W.shape[1])]); use = np.ones(W.shape[1], bool)
                    if len(B) * 2 > W.shape[1] or bent and len(B) * 4 > n:
                        continue
                    for _ in range(3):
                        x = _ls(B[:, use], W[k][use], 1e-10); e = W[k] - x @ B; m = float(np.median(np.abs(e))); use = np.abs(e) <= max(6 * m, 1e-300)
                        if use.sum() < len(B) + 5:
                            use[:] = True
                    s = max(1.4826 * m * use.sum() / max(use.sum() - len(B), 1), 1e-12 * (sd if space == "id" else 1.0)) + 1e-300; f = np.maximum(T / G[k], 1e-300)[ok] * (1 / np.abs(V[k][ok]) if space == "log" else 1.0); w = float(np.median(np.abs(e) / f)) * 1.4826 + 1e-9
                    S = []
                    for a in (0.7, 1.0, 1.5, 2.5):
                        S += _bell(e, np.full(e.size, a * s)) + _bell(e, a * w * f)
                    full = np.full((len(S), n), -1e3); full[:, ok] = [np.minimum(y1 + jac, top[ok]) for y1 in S]; price = float(np.sum(np.log2(1 + np.abs(x) * np.sqrt(n) / s))) if np.isfinite(x).all() else 1e9
                    seen.append(n * part_n * (_code(full, broad) - law) - price)
        return max(seen, default=worst), n * part_n

    def score(self, atoms, c, c0, level, wide=None):
        """-> (bits before the costs, share) ; bits < 0: no law. wide: the misses are this many roundings, their shape is not asked"""
        r, A, D, cols = self.parts(atoms); n = r.size
        if n < 10:
            return -1.0, 0.0
        g = np.random.default_rng(7); R = c @ A + c0; t = self.allow(atoms, c, level) * (wide or 1.0); z = np.abs(R) / t; ok = z <= 1; s = float(ok.mean())
        if s < 0.4:
            return -1.0, s
        eff = min(n, np.unique(self.kinds[tuple(atoms)][ok]).size / s)      # different rows
        if eff * s < 8:
            return -1.0, s
        big = int(np.argmax(np.abs(c) * A.std(1))); m = c[big] * A[big]; far = np.abs(R - m + m[_other(g, n)]) / t
        if wide is None and _smooth(z, far) < 0:
            return -1.0, s
        if wide is None and s < 0.8:                             # many misses, and nearly all of them small: that is noise, not a law with exceptions
            wide_t = 3 * self.allow(atoms, c, 2)
            if np.mean(np.abs(R)[~ok] <= wide_t[~ok]) > 0.8 and np.mean(np.abs(R - m + m[_other(np.random.default_rng(7), n)]) <= wide_t) < 0.4:
                return -1.0, s
        if wide is None and level % 10:                          # misses that rounding allows but does not make: a + b + 1 or a + b - 1 in whole numbers, never a + b
            h = np.array([0.0 * R if self.sharp(level, i) else self.T.H[i][r] * np.abs(sum(c[j] * D[j][i] for j in range(len(atoms)) if i in D[j])) for i in cols])
            like = np.maximum(np.sqrt((h ** 2).sum(0) / 3) if level % 10 == 2 else h.max(0) / 1.732, 0.3 * t)
            if np.sqrt(np.mean((R / like)[ok] ** 2)) > 1.4 + 1.5 / sqrt(ok.sum()):
                return -1.0, s
            tail = R[ok & (np.abs(R) > 1.5 * h.max(0))]; up, down = int(np.sum(tail > 0)), int(np.sum(tail < 0))      # more than one rounding can do, and always to the same side: a small column is missing
            if max(up, down) >= 0.8 * tail.size and abs(up - down) > 2.6 * sqrt(tail.size) and abs(np.sum(R[ok])) > 2.6 * sqrt(np.sum(R[ok] ** 2)):
                return -1.0, s
            if all(len(a) == 1 and a[0][1] == "id" for a in atoms) and np.all(c == np.rint(c)) and self.T.whole[list(cols)].all() and (c0 != np.rint(c0) or np.mean((R / like)[ok] ** 2) < min(0.45, 1 - 4 / sqrt(ok.sum()))):
                return -1.0, s                                   # a sum of whole numbers has a whole constant; and too many rows without any miss: these numbers were not rounded, the misses are real
        low = np.inf; use = np.flatnonzero(ok) if ok.sum() > 12 else np.arange(n); use = use[:3000]
        turns = 2 if n > 2000 else 6; q = min(s, 1 - 0.25 / n)
        for i in cols:
            mine = [j for j in range(len(atoms)) if i in D[j]]; rest = [j for j in range(len(atoms)) if j not in mine]; m = c[mine] @ A[mine]; p = 0.0
            for out in rest or [None]:                           # the column follows all the others but one, roughly
                B = np.vstack([A[[j for j in rest if j != out]], np.ones(n)]); u = np.abs(B).max(1, keepdims=True); u[u == 0] = 1; B = B / u
                e = m - _ls(B[:, use], m[use], 1e-10) @ B if len(B) > 1 else m
                p = max(p, sum(np.mean(np.abs(R - e + e[_other(g, n)]) <= t) for _ in range(turns)) / turns)
            v, where, many = np.unique(self.T.V[i][r[use]], return_inverse=True, return_counts=True)
            if v.size < 0.2 * use.size:                          # few values, each on many rows: the law fixes one number a value, however many rows repeat it
                off = float(np.median(np.abs(e[use] - e[use][_other(g, use.size)]))) + 1e-300; w = np.bincount(where.ravel(), t[use]) / many
                low = min(low, float(np.sum(np.clip(np.log2(off / (w / np.sqrt(np.minimum(many, 1000)) + 1e-300)), 0, 40))))
            p = min(max(p, 0.25 / n), 1 - 1e-9); low = min(low, eff * (q * log2(q / p) + (1 - q) * log2((1 - q) / (1 - p))) if q > p else -1.0)
            if low <= 0:
                break
        return low, s


def _sturdy(A, tol, y, tries=80):
    """coefficients from the smallest possible sets of rows, the one most rows come close to: a start that spoiled rows cannot spoil"""
    k = len(A); g = np.random.default_rng(13); M = np.vstack([A, np.ones(y.size)]); u = np.abs(M).max(1); u[u == 0] = 1; M = M / u[:, None]
    r = g.integers(0, y.size, (tries, k + 1)); B = M[:, r].transpose(1, 2, 0); det = np.linalg.svd(B, compute_uv=False); r = r[det[:, -1] > 1e-9 * det[:, 0]]
    if not len(r):
        return None
    C = np.linalg.solve(M[:, r].transpose(1, 2, 0), y[r][..., None])[..., 0] / u; q = g.integers(0, y.size, min(y.size, 400)); bare = tol(np.zeros(k + 1))[q]
    part = np.array([tol(np.eye(k + 1)[j])[q] - bare for j in range(k)]); M = M * u[:, None]; e = np.quantile(np.abs(y[q] - C @ M[:, q]) / (bare + np.abs(C[:, :k]) @ part), 0.6, axis=1)
    return C[int(np.argmin(e))]


def _fit(A, tol, y, fixed, start=None):
    """y = c A + c0 on the rows that agree; tol(c) -> allowance a row; fixed: {number: value}. -> coefficients with the constant last"""
    k = len(A); M = np.vstack([A, np.ones(y.size)]); free = [i for i in range(k + 1) if i not in fixed]; c = np.zeros(k + 1)
    for i, x in fixed.items():
        c[i] = x
    if not free:
        return c
    if isinstance(tol, Allow):
        done, q = tol.fit(fixed, start)
        if done:
            return q
    z = y - c @ M; keep = np.ones(y.size, bool); t = tol(None); old = None; B = M[free]
    if start is not None:
        t = tol(start); q = np.abs(y - start @ M) / t; keep = q <= max(2.0, 2.5 * float(np.quantile(q, 0.6)))
    for it in range(14):
        if keep.sum() < len(free) + 2:
            return None
        w = 1 / np.maximum(t[keep], 1e-3 * np.median(t) + 1e-300); Q = B[:, keep] * w; u = np.abs(Q).max(1, keepdims=True); u[u == 0] = 1
        c[free] = _ls(Q / u, z[keep] * w, 1e-13) / u[:, 0]
        if not np.isfinite(c).all():
            return None
        t = tol(c); q = np.abs(y - c @ M) / t; new = q <= max(1.0, 2.5 * float(np.median(q)))
        if old is not None and np.array_equal(new, old):
            break
        old = keep = new
    return c


def _short(x, err):
    """the simplest numbers within err of x"""
    from ._laws import _short as f
    return sorted(f(x, err), key=bits_of) if err > 0 else [x]


def tidy(A, tol, y, c, logs):
    """simple constants in place of the fitted ones as long as no more rows miss"""
    M = np.vstack([A, np.ones(y.size)]); k = len(A)
    def slow(c):
        q = np.abs(y - c @ M) / tol(c); return np.mean(q <= 1), np.mean(np.minimum(q, 2))
    hit = tol.hit if isinstance(tol, Allow) else slow; base, loss = hit(c); fixed = {}; top = np.abs(M).max(1); less = min(0.005, max(0.002, 1 - base)); few = 1.5 * (k + 1) / y.size      # a law that misses some rows anyway may miss a few more for plainer numbers; a free fit to few rows comes too close
    fine = lambda new, slack: new[0] >= base - slack and new[1] <= (1.03 + few) * loss + 0.002
    q = _fit(A, tol, y, {k: 0.0})                              # first of all: does it need a constant
    if q is not None and fine(hit(q), less):
        fixed[k] = 0.0; c = q
    for i in [i for i in list(np.argsort(-np.abs(c[:k]) * top[:k])) + [k] if i not in fixed]:
        t = float(np.median(tol(c)))
        for wide in (300.0, 30.0, 3.0, 0.3, 0.03, 0.003):
            err = wide * t / (top[i] or 1.0) + 4 * abs(float(np.spacing(c[i])))
            X = [float(np.log(s)) for s in _short(float(np.exp(c[k])), float(np.exp(c[k])) * min(err, 0.5)) if s > 0] if i == k and logs and abs(c[k]) < 300 else _short(float(c[i]), err)
            most = max((bits_of(float(np.exp(x)) if i == k and logs else x) for x in X), default=0.0)
            if most > 13 and not (i == k and logs):                   # before a rare number: the plain ones that are no longer
                X = sorted({*X, *(x for x in (float("%.*g" % (d, c[i])) for d in range(1, 7)) if bits_of(x) < most and abs(x - c[i]) <= err)}, key=bits_of)
            for x in X:
                q = _fit(A, tol, y, {**fixed, i: x})
                if q is not None and fine(hit(q), 0 if wide > 3 else less):
                    fixed[i] = x; c = q; break
            if i in fixed:
                break
    for i in range(k + 1):                                     # a clearly shorter number may fit a little worse, as long as no more rows miss
        if i == k and logs or c[i] == 0:
            continue
        now = bits_of(float(c[i]))
        for x in sorted({float("%.*g" % (d, c[i])) for d in range(1, 8)}, key=bits_of):
            if x == 0 or bits_of(x) > now - (4 if now < 20 else 8):
                continue
            q = _fit(A, tol, y, {**{j: float(c[j]) for j in fixed}, i: x})
            if q is not None and np.all(q[:k]):
                h = hit(q)
                if h[0] >= base - less and h[1] <= (1.12 + few) * loss + 0.01:
                    fixed[i] = x; c = q; break
    return c


# ---------------------------------------------------------------- one table
class Found:
    __slots__ = ("atoms", "c", "c0", "level", "wide", "whole", "target", "share", "rows", "bits", "cost", "cols")


def _ahead(f, g):
    """two ways to write a law: more rows win, the shorter one when the rows are about as many"""
    return f.share > g.share + 0.005 or f.share >= g.share - 0.005 and f.cost < g.cost


def _worth(X, H, S):
    """0..1 for each set: how much a match says at all, for free numbers and for +-1. Nothing, if a column varies no more than it is
    rounded, or if hardly a row has all the columns"""
    F = np.isfinite(X); d, t = np.zeros(len(X)), np.zeros(len(X))
    for i in np.unique(S):
        x, h = X[i, F[i]], H[i, F[i]]
        if x.size:
            h = h + 1e-15 * np.abs(x) + 1e-300; t[i] = np.log2(h).mean(); d[i] = np.log2(h + np.abs(x - np.median(x))).mean()
    rows = np.concatenate([np.logical_and.reduce([F[S[a:a + 2000, j]] for j in range(S.shape[1])]).sum(1) for a in range(0, len(S), 2000)] or [np.zeros(0)])
    n = min(60, F.shape[1]) - S.shape[1] - 1; rows = np.clip((rows - S.shape[1] - 1) / max(n, 1), 0, 1)
    top = t[S].max(1, initial=-1100); wide = top + np.log2(np.exp2(t[S] - top[:, None]).sum(1) + 1e-300) if len(S) else top
    return rows * np.clip((d - t)[S].min(1, initial=1e9) / 4, 0, 1), rows * np.clip((d[S].max(1, initial=-1100) - wide) / 4, 0, 1)


def _glance(X, H, g):
    """a fit on a few hundred rows: could the misses be rounding, with some slack for the fit"""
    r = np.flatnonzero(np.isfinite(X).all(0))
    if r.size > 500:
        r = r[np.sort(g.choice(r.size, 500, replace=False))]
    if r.size < 60:
        return True
    A, y = X[:-1, r], X[-1, r]; tol = Allow(X[:, r], [[(j, H[j, r])] for j in range(len(X))], len(X) - 1, 2, 1e-13); c = _fit(A, tol, y, {})
    if c is None:
        return False
    R = y - c[:-1] @ A - c[-1]; a = 1.4 * tol(c); z = np.abs(R) / a; far = _other(g, r.size); return np.mean(z <= 1) > 0.4 and _smooth(z, np.abs(R + y[far] - y) / a) > -5


def _finish(J, atoms, tried, noisy=True, later=None):
    """all ways to write one relation -> the best supported, or None. later: a list that takes the search for an approximate law instead of doing it"""
    r, A, D, cols = J.parts(atoms); best = None
    if r.size < 10:
        return None
    pick = r.size > 3000 and np.random.default_rng(3).permutation(r.size)[:3000]; sub = slice(None) if pick is False else np.sort(pick); X = A[:, sub]; logs = all(len(a) == 1 and a[0][1] in LOGS for a in atoms)
    def fitted(t, level, rough=False):
        o = [j for j in range(len(atoms)) if j != t]
        key = t, level, np.size(sub) if isinstance(sub, np.ndarray) else -1; tol = frames.get(key) or frames.setdefault(key, J.frame(atoms, t, level, sub))
        if rough:
            return o, tol, _sturdy(X[o], tol, X[t])
        c = _fit(X[o], tol, X[t], {}); hits = lambda c: 0.0 if c is None else np.mean(tol.off(c) <= 1.5)
        if hits(c) < 0.97:
            s = _sturdy(X[o], tol, X[t]); d = None if s is None else _fit(X[o], tol, X[t], {}, s); c = d if hits(d) > hits(c) else c
        return o, tol, c
    def rough():
        look = lambda: _noisy(J, atoms, tried, fitted, A[:, full_set], logs, int(r.size), frozenset(cols))
        return None if not noisy else look() if later is None else later.append(look)
    w = J.T.whole[list(cols)]; mixed = bool(w.any() and not w.all()); worth = False; beaten = {}; frames = {}
    full_set = sub
    if X.shape[1] > 1500:                                        # first on some of the rows: no closer look at what misses there on most
        sub = np.arange(r.size)[sub][::X.shape[1] // 600]; X = A[:, sub]; o, tol, c = fitted(len(atoms) - 1, 2)
        near = c is not None and np.mean(np.abs(X[-1] - c[:-1] @ X[o] - c[-1]) <= 1.8 * tol(c)) > 0.35; sub = full_set; X = A[:, sub]
        if not near:
            return rough()
    for level in ((0,) if J.T.round[list(cols)].any() and not w.all() else ()) + ((12, 2) if mixed else (0, 2) if w.all() else (2,)):                     # is it worth the work: as fitted, at a wide allowance, no cost for constants
        o, tol, c = fitted(len(atoms) - 1, level)
        if c is not None and np.all(c[:-1]):
            full = np.zeros(len(atoms)); full[-1] = 1.0; full[o] = -c[:-1]
            if J.score(atoms, full, -c[-1], level, 1.5)[0] >= log2(tried + 1) + SURE:
                worth = True; break
    if not worth:
        return rough()
    levels = [0, 11, 12, 1, 2] if mixed else [0, 1, 2]
    for level in levels:                                         # grows, when the misses turn out to be the rounding of one column
        for t in range(len(atoms)) if len(atoms) <= 4 else (len(atoms) - 1,):
            if len(atoms[t]) > 1 and any(len(a) == 1 for a in atoms):
                continue
            o, tol, c = fitted(t, level)
            if c is None or np.mean(np.abs(X[t] - c[:-1] @ X[o] - c[-1]) <= 1.5 * tol(c)) < 0.4:
                continue
            raw = np.zeros(len(atoms)); raw[t] = 1.0; raw[o] = -c[:-1]; raw0 = -c[-1]
            c = tidy(X[o], tol, X[t], c, logs); full = np.zeros(len(atoms)); full[t] = 1.0; full[o] = -c[:-1]
            if not np.all(full):
                continue
            if level:                                          # misses far smaller than allowed must be the rounding of one of the columns at least, or they come from elsewhere
                z = np.abs(X[t] - c[:-1] @ X[o] - c[-1]); w = tol(c); on = z <= w
                if level < 100 and on.any() and np.quantile(z[on] / w[on], 0.98) < 0.25 and np.median(w) > 1e-9 * float(np.median(np.abs(X[t]))):
                    e = np.abs(raw @ X + raw0)[on]; mine = [i for i in cols if 0.25 <= np.quantile(e / (J.alone(atoms, raw, i)[sub][on] + 1e-13 * np.abs(X[t][on]) + 1e-300), 0.95) <= 1.5]; levels += [101 + 10 * i for i in mine if 101 + 10 * i not in levels]
                    if not any(0.25 <= np.quantile(z[on] / (J.alone(atoms, full, i)[sub][on] + 1e-13 * np.abs(X[t][on]) + 1e-300), 0.95) <= 1.001 for i in cols):
                        continue
            bits, share = J.score(atoms, full, -c[-1], level)
            if bits <= 0 and share >= 0.4 and level % 10 and not logs and c[-1]:      # the shortest constant may stand to one side of the misses: once more from their middle
                R = full @ A - c[-1]; R = R[np.abs(R) <= J.allow(atoms, full, level)]; near = float(c[-1]) + float(np.mean(R)); err = float(np.std(R)) / sqrt(R.size)
                c[-1] = next((x for x in (float("%.*g" % (d, near)) for d in range(1, 16)) if abs(x - near) <= err), near); bits, share = J.score(atoms, full, -c[-1], level)
            if bits <= 0:
                continue
            cost = sum(_price(atoms)(x) + (x < 0) for x in c[:-1]) + bits_of(float(np.exp(c[-1])) if logs else c[-1]) + _words(atoms); f = Found()
            f.atoms, f.c, f.c0, f.level, f.wide, f.target, f.share, f.rows, f.cost, f.cols = atoms, full, -c[-1], level, 1.0, t, share, int(r.size), cost, frozenset(cols)
            f.bits = bits - cost - log2(tried + 1) - log2(5 * len(atoms))
            if f.bits > SURE and (best is None or _ahead(f, best)):
                if (t, level) not in beaten:                    # last, for it costs most
                    beaten[t, level] = J.beaten(atoms, raw, raw0, level)      # with the numbers as fitted: both sides free
                if beaten[t, level][0] + cost <= 0.05 * beaten[t, level][1] - SURE:      # a draw is no proof
                    best = f
        if best is not None and best.share > 0.995 and best.cost <= 4 * len(atoms) + _words(atoms):
            break
    return best or rough()


class Native:
    """_finish() and _noisy() in C++ (src_c/fdlj.cpp), on several threads"""
    def __init__(self, T, neg, threads):
        self.L = _load(); self.V, self.H = np.ascontiguousarray(T.V, float), np.ascontiguousarray(T.H, float); self.threads = threads; self.T = T
        a = [np.ascontiguousarray(T.whole, np.uint8), np.ascontiguousarray(neg, np.uint8), np.ascontiguousarray(T.fine, float), np.array([u[1] if u else 1.0 for u in T.unit])]
        self.at = self.L.fdlj_table(T.K, T.n, self.V.ctypes.data, self.H.ctypes.data, *(x.ctypes.data for x in a))

    def __del__(self):
        if getattr(self, "at", None):
            self.L.fdlj_free(self.at); self.at = None

    def run(self, groups, tried, noisy=True, vain=300):
        """groups: [[(atoms, look for an approximate law too), ...] over the same columns, ...] -> for each the best law or None; ends after so many in vain"""
        if not groups:
            return []
        w = max(len(s) for g in groups for s, _ in g); first = np.cumsum([0] + [len(g) for g in groups]).astype(np.int64); sets = np.zeros((int(first[-1]), w, 5), np.int32); wins = np.zeros(len(sets), np.uint8); n = 0; num = {m: i for i, m in enumerate(F)}; name = list(F)
        for g in groups:
            for s, x in g:
                for j, a in enumerate(s):
                    sets[n, j, :1 + 2 * len(a)] = [len(a)] + [q for i, m in a for q in (i, num[m])]
                wins[n] = x; n += 1
        ints = np.zeros((len(groups), 4 + 5 * w), np.int32); reals = np.zeros((len(groups), 5 + w)); end = self.L.fdlj_run(self.at, len(groups), first.ctypes.data, w, sets.ctypes.data, wins.ctypes.data, float(tried), int(noisy), vain, self.threads, ints.ctypes.data, reals.ctypes.data); out = []
        if end < 0:
            raise MemoryError("mlcodec_auto: the law search ran out of memory")
        for o, d in zip(ints[:end], reals):
            f = None
            if o[0]:
                f = Found(); q = [x for x in o[4:].reshape(-1, 5).tolist() if x[0]]; f.atoms = tuple(tuple((x[1 + 2 * e], name[x[2 + 2 * e]]) for e in range(x[0])) for x in q); f.level, f.target, f.rows = (int(x) for x in o[1:4])
                f.c0, f.wide, f.share, f.bits, f.cost = (float(x) for x in d[:5]); f.c = d[5:5 + len(q)].copy(); f.cols = frozenset(i for a in f.atoms for i, _ in a)
            out.append(f)
        return out


def _memory(e):
    """how much wider the errors of fitted numbers are when neighbouring rows miss alike (one country, one patient, one hour)"""
    e = np.sign(e - np.median(e)); x = float(np.mean(e[1:] * e[:-1])); x = float(np.sin(x * pi / 2)) if x > 0 else 0.0      # by the side only: the sizes differ too much
    return sqrt((1 + min(x, 0.999)) / (1 - min(x, 0.999))) if x > 4 / sqrt(e.size) else 1.0


def _witness(M, y, a, t_bits, c=None, less=1.0):
    """bits by which the freely fitted numbers speak for simple ones; M: the terms (the constant last), a: the allowance a row"""
    c = _ls(M / a, y / a, 1e-13) if c is None else c
    for _ in range(4):
        e = np.abs(y - c @ M) / a; w = 1.4826 * float(np.median(e)) + 1e-12; keep = e <= 6 * max(w, 1); c = _ls(M[:, keep] / a[keep], y[keep] / a[keep], 1e-13)
    if not np.isfinite(c).all() or keep.sum() < len(M) + 5:
        return -1e9
    s = max(w, float(np.sqrt(np.mean((np.abs(y - c @ M) / a)[keep] ** 2)))); Q = M[:, keep] / (a[keep] * s); u = np.abs(Q).max(1, keepdims=True); u[u == 0] = 1
    try:
        sd = np.sqrt(np.abs(np.diag(np.linalg.inv(Q / u @ (Q / u).T)))) / u[:, 0]
    except np.linalg.LinAlgError:
        return -1e9
    if keep.mean() < 0.6 or not (np.isfinite(c).all() and np.isfinite(sd).all()):
        return -1e9
    sd = sd * less * _memory(((y - c @ M) / a)[keep]); size = list(np.abs(c[:-1])) + [float(np.std(y)) or 1.0]; bits = []
    for x, d, z in zip(c, sd, size):
        d = max(float(d), 1e-300); bits.append(max([min(40.0, log2(max(max(z, abs(x), 1e-300) / max(abs(x - q), d), 1e-300))) - bits_of(q) - (q < 0) for f in (4, 40, 400, 4000) for q in _short(float(x), f * d)] or [0.0]))
    return sum(bits[:-1]) + max(0.0, bits[-1]) - t_bits


def _left(J, atoms, z):
    """part of the misses z that the columns still explain: next to nothing for a law that was only disturbed, most of it for a curve that merely looks alike"""
    r, A, D, cols = J.parts(atoms); g = np.random.default_rng(11); q = np.arange(r.size) if r.size <= 3000 else g.choice(r.size, 3000, replace=False); y = z[q]; m = float(np.median(y)); w = 1.4826 * float(np.median(np.abs(y - m))) + 1e-300; y = np.clip((y - m) / w, -4, 4)
    U = [np.argsort(np.argsort(J.T.V[i][r[q]], kind="stable"), kind="stable") / q.size for i in cols]; B = [np.cos(k * pi * u) for u in U for k in range(1, 6)] + [np.cos(j * pi * u) * np.cos(k * pi * v) for a, u in enumerate(U) for v in U[a + 1:] for j in (1, 2) for k in (1, 2)]
    B = np.array(B + [np.ones(q.size)]); e = y - _ls(B, y, 1e-9) @ B; n, p = q.size, len(B); return 1.0 if n < 3 * p else 1 - (np.sum(e * e) / (n - p)) / (np.var(y) * n / (n - 1) + 1e-300)


def _own_form(atoms):
    """not itself one of the ordinary smooth relations (straight in the numbers or in their logarithms), and no column twice: that is a curve that can be bent to fit"""
    c = [i for a in atoms for i, _ in a]
    return len(set(c)) == len(c) and ({m for a in atoms for _, m in a} not in ({"id"}, {"log"}) or any(len(a) > 1 for a in atoms))


def _noisy(J, atoms, tried, fitted, X, logs, n, cols):
    """a law whose misses are wider than the rounding of the numbers: the source worked with other digits, or measured. Then the
    numbers in it are the witness: fitted freely they come out simple, to more digits than it takes to write them down"""
    best = None; r = J.parts(atoms)[0]; less = sqrt(max(1.0, 0.2 * min(r.size, 4000) / min(np.unique(J.T.V[i][r][:4000]).size for i in cols)))      # rows that repeat a value are not as many witnesses
    new_form = _own_form(atoms)
    for t in range(len(atoms)) if len(atoms) <= 4 else ():
        if len(atoms[t]) > 1 and any(len(a) == 1 for a in atoms):
            continue
        if X.shape[1] > 1500:                                    # a first look at some of the rows, with a much lower bar
            o, tol, c = fitted(t, 2, True); q = slice(None, None, X.shape[1] // 750)
            if c is None or not (new_form and np.quantile(np.abs(X[t, q] - c @ np.vstack([X[o], np.ones(X.shape[1])])[:, q]) / tol(c)[q], 0.7) < 6) and _witness(np.vstack([X[o], np.ones(X.shape[1])])[:, q], X[t, q], tol(c)[q], 0.0, c, less) < log2(tried + 1) - 4:
                continue
        o, tol, c = fitted(t, 2)
        if c is None:
            continue
        M = np.vstack([X[o], np.ones(X.shape[1])]); a = tol(c); e = np.abs(X[t] - c @ M) / a; w = 1.4826 * float(np.median(e)) + 1e-12; keep = e <= 6 * max(w, 1)
        if keep.mean() < 0.6:
            continue
        wide = max(1.0, float(np.quantile(e[keep], 0.98))); s = max(w, float(np.sqrt(np.mean(e[keep] ** 2)))); Q = M[:, keep] / (a[keep] * s); u = np.abs(Q).max(1, keepdims=True); u[u == 0] = 1; Q = Q / u
        try:
            sd = np.sqrt(np.diag(np.linalg.inv(Q @ Q.T))) / u[:, 0] * less
        except np.linalg.LinAlgError:
            continue
        free = _ls(Q, X[t][keep] / (a[keep] * s), 1e-13) / u[:, 0]
        if not (np.isfinite(free).all() and np.isfinite(sd).all()):
            continue
        base = float(np.std(X[t][keep])) or 1.0; won = lambda x, q, d, size: min(40.0, max(-40.0, log2(max(max(size, abs(x), 1e-300) / max(abs(x - q), d, 1e-300), 1e-300)))) - (_price(atoms) if size == abs(x) else bits_of)(q) - (q < 0)
        sd = sd * _memory(((X[t] - free @ M) / a)[keep])
        near = lambda x, d: {q for u in (4, 40, 400, 4000) for q in _short(float(x), u * float(d))} or {x}
        most = sum(max(won(x, q, d, abs(x)) for q in near(x, d)) for x, d in zip(free[:-1], sd)) + max(0.0, *(won(free[-1], q, sd[-1], base) for q in near(free[-1], sd[-1])))
        form = 0.0                                                # and the form itself speaks, when no ordinary smooth relation comes close and the misses show nothing more to explain
        if new_form and wide <= 10 and keep.mean() > 0.85 and most > 0.3 * log2(tried + 1):
            raw = np.zeros(len(atoms)); raw[t] = 1.0; raw[o] = -free[:-1]; lead, rows = J.beaten(atoms, raw, -free[-1], 2, wide); R0, A0 = J.parts(atoms)[:2]
            if -lead > 40 + 0.1 * rows and _left(J, atoms, (raw @ A0 - free[-1]) / J.allow(atoms, raw, 2)) < 0.15:
                form = 25.0
        if most + form < log2(tried + 1) + SURE:                  # not even with the simplest numbers in reach
            continue
        miss = float(np.median(np.abs(X[t] - free @ M) / a)); plain = np.array([max(near(x, d), key=lambda q: won(x, q, d, z)) for x, d, z in zip(free, sd, [abs(float(v)) for v in free[:-1]] + [base])]); new = None
        for c in (plain, tidy(X[o], tol.times(wide), X[t], free, logs)):       # the simplest numbers if the misses hardly grow, else less simple ones
            if np.all(c[:-1]) and np.median(np.abs(X[t] - c @ M) / a) <= 1.2 * miss + 0.05:
                new = c; break
        if new is None:
            continue
        k0 = float(np.exp(new[-1])) if logs and abs(new[-1]) < 300 else float(new[-1])      # the constant with no more digits than are known
        for q in (float("%.*g" % (d, k0)) for d in range(1, 8)):
            if q and (not logs or q > 0) and bits_of(q) < bits_of(k0) and abs((log(q) if logs else q) - new[-1]) <= 2 * sd[-1]:
                new = np.append(new[:-1], log(q) if logs else q); break
        cost = sum(_price(atoms)(x) + (x < 0) for x in new[:-1]) + bits_of(float(np.exp(new[-1])) if logs else new[-1]) + _words(atoms)
        k0 = float(np.exp(new[-1])) if logs else new[-1]; bits = sum(won(x, q, d, abs(x)) for x, q, d in zip(free[:-1], new[:-1], sd)) + max(0.0, min(40.0, log2(max(max(base, abs(new[-1])) / max(abs(free[-1] - new[-1]), sd[-1], 1e-300), 1e-300))) - bits_of(k0)) + form - log2(tried + 1) - log2(5 * len(atoms))
        if bits <= SURE or (best is not None and best.cost <= cost):
            continue
        if len(o) > 1 and any(_witness(np.delete(M, j, 0), X[t], a, 0.0, None, less) > bits + log2(tried + 1) - SURE for j in range(len(o))):
            continue                                             # as good a law without that term: the term does not belong to it
        full = np.zeros(len(atoms)); full[t] = 1.0; full[o] = -new[:-1]; err = J.allow(atoms, full, 2) * wide
        size = full[:, None] * J.parts(atoms)[1]; size = np.abs(size - np.median(size, 1, keepdims=True) if logs else size).max(0); far = size >= np.quantile(size, 0.9)
        if np.mean((err > 0.5 * size)[far] & (err[far] > 0.7 if logs else True)) > 0.5:
            continue                                             # an error as large as the number itself, even on the tenth of the rows with the largest numbers: nothing is said
        low, share = J.score(atoms, full, -new[-1], 2, wide)
        if low < log2(tried + 1) + cost + SURE or share < 0.6:
            continue
        f = Found(); f.atoms, f.c, f.c0, f.level, f.wide, f.target, f.share, f.rows, f.cost, f.cols, f.bits = atoms, full, -new[-1], 9, wide, t, share, n, cost, cols, min(bits, low); best = f
    return best


def discover(V, H, budget=600000, seed=0, threads=None, noisy=True, store=None):
    with ThreadPoolExecutor(threads or THREADS or min(8, os.cpu_count() or 1)) as pool:
        return _discover(V, H, budget, seed, threads, noisy, store, pool)


def _discover(V, H, budget, seed, threads, noisy, store, pool):
    """V, H: columns x rows. -> list of Found, not yet compared with the twin. noisy: also laws that hold only approximately"""
    L = _load(); K, N = V.shape; g = np.random.default_rng(seed); ok = np.isfinite(V); mode = []
    for i in range(K):
        u, c = np.unique(V[i][ok[i]][:20000], return_counts=True); mode.append(u[c.argmax()] if u.size else np.nan)
    busy = (ok & (V != np.array(mode)[:, None])).mean(0); pick = lambda n: np.sort(np.argsort(-(busy + 0.6 * g.random(N)))[:n]) if N > n else np.arange(N)
    unit = Table(V, H, slice(None)).unit; T = Table(V, H, pick(4000), unit); J = Judge(Table(V, H, np.sort(g.permutation(N)[:12000]), unit)); live = [i for i in range(K) if np.unique(T.V[i][np.isfinite(T.V[i])]).size > 2]
    N = None if SLOW else Native(J.T, [bool(np.nanmin(v) < 0) if np.isfinite(v).any() else False for v in T.V], threads or THREADS or min(16, os.cpu_count() or 1))
    out = []; tried = 1; lanes = threads or THREADS or min(8, os.cpu_count() or 1); ptr = lambda a: a.ctypes.data; dead = set()
    def ahead(f, xs):
        """map in order, a few ahead of the reader, so that little is done in vain when he stops"""
        wait = []; xs = iter(xs)
        try:
            while True:
                while len(wait) < 2 * lanes and (x := next(xs, None)) is not None:
                    wait.append(pool.submit(f, x))
                if not wait:
                    return
                yield wait.pop(0).result()
        finally:
            [w.cancel() for w in wait]
    mixed = np.random.default_rng(seed + 5).permutation(T.n)      # the screen reads rows one after the other, so they stand in random order
    H2 = T.H.copy()                                              # round numbers are looked at twice: as printed roughly, and as exact ones; the judge decides
    for i in np.flatnonzero(T.round):
        q = np.isfinite(T.V[i]) & (T.V[i] != 0); H2[i] = T.H[i][q].min()
    looks = [T] + ([Table(T.V, H2, slice(None), unit)] if T.round.any() else [])
    def screen(T, atoms, S, consts):
        X, H1 = T.matrix(atoms); X, H1 = np.ascontiguousarray(X[:, mixed]), np.ascontiguousarray(H1[:, mixed]); k = S.shape[1]; res = np.zeros((2, len(S), 3), np.float32); simple = np.zeros(len(S), np.float32); jobs = []; c = np.array(consts if consts is not None else [0.0])
        draws = int(np.clip(1.5e6 / len(S), 5, 16))
        for a in range(0, len(S), 4000):
            b = min(len(S), a + 4000); Q = np.ascontiguousarray(S[a:b])
            jobs.append(pool.submit(lambda a=a, b=b, Q=Q: L.fdlw_fit(ptr(X), ptr(H1), T.n, ptr(Q), b - a, k, draws, 160, seed + a + 1, ptr(res[0, a:b]))))
            jobs.append(pool.submit(lambda a=a, b=b, Q=Q: L.fdlw_simple(ptr(X), ptr(H1), T.n, ptr(Q), b - a, k, 96, log2(tried + 1), seed + a + 3, ptr(simple[a:b]))))
            if consts is not None:
                jobs.append(pool.submit(lambda a=a, b=b, Q=Q: L.fdlw_signs(ptr(X), ptr(H1), T.n, ptr(Q), b - a, k, ptr(c), len(c), 60, seed + a + 2, ptr(res[1, a:b]))))
        [j.result() for j in jobs]; return res[0], res[1], simple, X, H1
    for atoms, S, consts in families(T, live, budget, store):
        if not len(S):
            continue
        known = {f.cols for f in out if f.share > 0.9 and f.level != 9} | {frozenset([i]) for i in dead}
        if known:                                                # a law among some of the columns is known: more columns add nothing
            has = np.zeros((K, len(atoms)), bool); drop = np.zeros(len(S), bool)
            for j, a in enumerate(atoms):
                has[[i for i, _ in a], j] = True
            inside = {i: has[i][S].any(1) for i in set().union(*known)}
            for o in known:
                drop |= np.logical_and.reduce([inside[i] for i in o])
            S = S[~drop]
            if not len(S):
                continue
        t0 = time.time(); cand = {}; rank = {}; whole_S = S
        for look, T1 in enumerate(looks):
            if look:
                has = np.array([any(T.round[i] for i, _ in a) for a in atoms]); S = whole_S[has[whole_S].any(1)]
                if not len(S):
                    break
            tried += len(S); a, b, simple, X, H1 = screen(T1, atoms, S, consts); fit, near, n = a.T; good = (fit >= 0.5) & (near < 0.6 * fit); good |= b[:, 0] >= 0.45; good |= simple > log2(tried + 1); order = np.flatnonzero(good)
            worth = _worth(X, H1, S[order]); order = order[np.argsort(-np.round(np.maximum(np.maximum((fit - near)[order] * worth[0], b[order, 0] * worth[1]), np.minimum(simple / 60, 0.9)[order]), 1), kind="stable")][:4000]
            if N:                                                    # a fit on a few hundred rows for those that need it, all at once
                sure = b[order, 0] >= 0.45; looked = np.ones(len(order), np.uint8); q = np.flatnonzero(~sure); Q = np.ascontiguousarray(S[order[q]]); w = np.empty(len(q), np.uint8)
                if len(q):
                    L.fdlj_glance(ptr(X), ptr(H1), T.n, ptr(Q), len(q), S.shape[1], N.threads, ptr(w)); looked[q] = w
            for at, q in enumerate(order):
                s = tuple(atoms[j] for j in S[q]); u = frozenset(i for x in s for i, _ in x); wins = simple[q] > log2(tried + 1) or fit[q] - near[q] > 0.5 and _own_form(s); mine = cand.setdefault(u, []); rank[u] = min(at, rank.get(u, at))
                if len(mine) < 12 * (look + 1) and not any(x[0] == s for x in mine) and (wins or b[q, 0] >= 0.45 or (looked[at] if N else _glance(X[S[q]], H1[S[q]], g))):
                    mine.append((s, bool(wins)))
        cand = {u: cand[u] for u in sorted(cand, key=rank.get) if cand[u]}
        def one(item):
            u, sets = item; later = []; got = [f for f in (_finish(J, s, tried, w and noisy, later) for s, w in sets) if f]; got = plain(u, got)
            if not got:                                          # approximate laws only where no exact one is
                got = plain(u, [f for f in (look() for look in later) if f])
            best = None
            for f in got:
                if best is None or ((f.level != 9) > (best.level != 9) if (f.level != 9) != (best.level != 9) else _ahead(f, best)):
                    best = f
            return best
        def plain(u, got):
            same = [f for f in got if len(f.atoms) == 2 and len(u) == 2 and all(len(x) == 1 for x in f.atoms) and f.atoms[0][0][1] == f.atoms[1][0][1] != "id" and f.c0 == 0 and f.c.sum() == 0 and not (f.atoms[0][0][1] in ("sq", "isq", "log") and any(np.nanmin(T.V[i]) < 0 for i in u))]
            if same:                                             # f(x) = f(y) is x = y, if it is anything
                got = [f for f in got if not any(f is x for x in same)] + [f for f in [_finish(J, tuple(((i, "id"),) for i in sorted(u)), tried, noisy)] if f]
            return got
        t1 = time.time()
        vain = 0
        for f in (ahead(one, list(cand.items())[:1500]) if SLOW else N.run(list(cand.values())[:1500], tried, noisy)):    # the most promising first; hundreds in vain, and the rest is left
            vain = vain + 1 if f is None else 0
            if vain > 300:
                break
            if f is None:
                continue
            out.append(f)
            if TALK:
                print('    ', text(f, ['x%d' % i for i in range(K)], T)[0], 'share %.3f bits %.0f level %d wide %.1f' % (f.share, f.bits, f.level, f.wide), flush=True)
            if f.level != 9 and f.share > 0.98 and len(f.cols) == 2 and all(a == ((a[0][0], "id"),) for a in f.atoms):      # the same quantity twice: go on with the finer column
                i, j = sorted(f.cols, key=lambda i: (np.unique(T.V[i][np.isfinite(T.V[i])]).size, i != f.atoms[f.target][0][0])); dead.add(i if not dead & {j} else j)
        if TALK:
            print('family k=%d sets %d passed %d column sets %d | screen %.1f s judge %.1f s | laws %d' % (whole_S.shape[1], len(whole_S), good.sum(), len(cand), t1 - t0, time.time() - t1, len(out)), flush=True)
    for s in dict.fromkeys(s for T1 in looks for s in _long(T1, [i for i in live if i not in dead], out)):
        tried += 2 ** min(len(live), 40) // 2 ** max(0, 20 - len(s)); f = _finish(J, s, tried, noisy) if SLOW else N.run([[(s, True)]], tried, noisy)[0]
        if f:
            out.append(f)
    return out, J


def _ranges(V, H, names, live, ok, g, done):
    """a column that is the sum of 4 or more neighbours, as SUM(range) in a spreadsheet"""
    out = []; K, N = V.shape; W = np.where(ok, V, 0.0)
    P = np.vstack([np.zeros(N), np.cumsum(W, 0)]); Q = np.vstack([np.zeros(N), np.cumsum(np.where(ok, H, 0.0), 0)]); A = np.vstack([np.zeros(N), np.cumsum(np.abs(W), 0)])
    for t in live:
        r = ok[t] & (V[t] != 0)
        if r.sum() < 12:
            continue
        hits = []; q = np.flatnonzero(r)[:: max(1, r.sum() // 100)]
        for a in range(K - 3):
            e = np.arange(a + 4, K + 1)
            if r.sum() > 400:                                    # a look at some of the rows first
                e = e[(np.abs(P[e][:, q] - P[a][q] - V[t][q]) <= EPS * (A[e][:, q] - A[a][q]) + 1.0001 * (Q[e][:, q] - Q[a][q] + H[t][q])).mean(1) > 0.35]
            if not e.size:
                continue
            S = P[e][:, r] - P[a][r]; tol = EPS * (A[e][:, r] - A[a][r]) + 1.0001 * (Q[e][:, r] - Q[a][r] + H[t][r]); m = (np.abs(S - V[t][r]) <= tol).mean(1)
            hits += [(float(x), a, int(b)) for x, b in zip(m, e) if x > 0.6 and not a <= t < b]
        for share, a, b in sorted(hits, key=lambda q: (-round(q[0], 2), q[2] - q[1]))[:1]:
            S = (P[b] - P[a])[r]; tol = EPS * (A[b] - A[a])[r] + 1.0001 * ((Q[b] - Q[a])[r] + H[t][r]); p0 = np.mean([np.mean(np.abs(S - g.permutation(V[t][r])) <= tol) for _ in range(6)]); p0 = max(p0, 0.25 / r.sum())
            used = [i for i in range(a, b) if i in live and (V[i][ok[i]] != 0).sum() >= 4]; s = frozenset(used + [t]); bits = r.sum() * share * log2(share / p0) - 3 * log2(K) if share > p0 else 0
            if len(used) >= 3 and bits > 20 and s not in done and not any(o < s and t in o for o in done):
                out.append(("sum", "%s = %s" % (names[t], " + ".join(names[i] for i in used)), names[t], s, share, int(r.sum()), bits, 0, False, t))
    return out


def _long(T, live, out):
    """sums of many terms: row sums of neighbouring columns, and for each column (or its square) all others at once, leaving out
    one by one what is not needed"""
    done = {f.cols for f in out if f.level != 9}; V, H = T.V, T.H
    for q in _ranges(V, H, [str(i) for i in range(T.K)], live, np.isfinite(V), np.random.default_rng(1), done):
        yield tuple(((i, "id"),) for i in sorted(q[3]) if i != q[9]) + (((q[9], "id"),),)
    made = {i for f in out if f.level != 9 for i in f.cols}
    for m in ("id", "sq") if T.n >= 40 else ():
        A = np.array([T.one(i, m)[0] for i in live]); D = np.array([np.abs(T.one(i, m)[1]) * H[i] for i in live])
        for t in range(len(live)):
            xs = [j for j in range(len(live)) if j != t and np.isfinite(A[[j, t]]).all(0).mean() > 0.5]; ok = np.isfinite(A[xs + [t]]).all(0); r = np.flatnonzero(ok)[:max(600, 6 * len(xs))]
            if len(xs) < 3 or r.size < 4 * len(xs) + 20:
                continue
            for exact in (True, False) if T.whole[live].any() else (False,):      # whole numbers as exact, then as rounded
                E = np.where(T.whole[live][:, None], 0.0, D) if exact else D; y = A[t][r]
                def look(ids):
                    B = A[ids + [t]][:, r]; tol = Allow(B, [[(j, E[i][r])] for j, i in enumerate(ids + [t])], len(ids), 2, 1e-12); c = _fit(B[:-1], tol, y, {})
                    if c is None:
                        return None, 0.0, 9.0
                    e = tol.off(c); return c, np.mean(e <= 1.2), np.mean(np.minimum(e, 3))
                c, share, miss = look(xs)
                if share < 0.8:
                    continue
                ids = list(xs); size = {j: abs(x) * np.std(A[j][r]) for j, x in zip(xs, c)}
                for j in sorted(xs, key=lambda j: (live[j] not in made, size[j])):
                    if len(ids) > 2:
                        q = look([i for i in ids if i != j])
                        if q[1] >= share - 0.02 and q[2] <= 1.3 * miss + 0.05:
                            ids.remove(j)
                break
            else:
                continue
            u = frozenset(live[j] for j in ids + [t])
            if 4 <= len(ids) <= 14 and u not in done:
                done.add(u); yield tuple(((live[j], m),) for j in ids) + (((live[t], m),),)


def twin(V, H, seed):
    """the same table with every number moved by 2 to 6 of its last digits: what is close stays close, no law holds"""
    g = np.random.default_rng(seed); W = np.empty_like(V)
    for i in range(len(V)):
        s = g.choice([-1.0, 1.0], V.shape[1]) * g.integers(2, 7, V.shape[1]); W[i] = V[i] + 2 * np.maximum(H[i], 1e-12 * np.abs(V[i])) * s             # 1e-12: what the judge forgives a computed number
        f = np.isfinite(V[i])
        if f.any() and np.nanmin(V[i]) >= 0:
            W[i] = np.abs(W[i])
    return W


def _holds(f, J):
    """the rows on which a law holds"""
    r, A = J.parts(f.atoms)[:2]; return r[np.abs(f.c @ A + f.c0) <= J.allow(f.atoms, f.c, 2 if f.level == 9 else f.level) * f.wide]


def _gradients(laws, T, cols, rows=24, r=()):
    """laws x rows x columns, each of length 1, in units of the spread of the columns; r: rows to take them from, if there are enough"""
    ok = np.isfinite(T.V[sorted(cols)]).all(0); r = r if len(r) >= rows else np.flatnonzero(ok); r = np.random.default_rng(11).choice(r, min(rows, r.size), replace=False); sd = np.array([np.nanstd(v) or 1.0 for v in T.V]); out = []
    for f in laws:
        G = np.zeros((r.size, T.K))
        for c, a in zip(f.c, f.atoms):
            for i, d in T.atom(a)[1].items():
                G[:, i] += c * d[r]
        G = np.nan_to_num(G * sd); m = np.linalg.norm(G, axis=1, keepdims=True); out.append(G / np.where(m > 0, m, 1))
    return np.array(out)


def _around(cols, laws):
    """the laws that hang together with these columns"""
    grown = set(cols); size = 0
    while size != len(grown):
        size = len(grown); grown |= set().union(*(o.cols for o in laws if o.cols & grown))
    return [o for o in laws if o.cols <= grown]


def _copies(found, J):
    """without the exact laws that only imitate a shorter one: where that one fails, they fail too; or that one, on the same columns, holds without any rounding and they need it"""
    slack = {id(f): float(np.median(J.allow(f.atoms, f.c, f.level))) / (float(np.median(np.abs(J.parts(f.atoms)[1][f.target] * f.c[f.target]))) + 1e-300) for f in found if f.level != 9}; H = {id(f): np.isin(np.arange(J.T.n), _holds(f, J)) for f in found if f.level != 9}; out = []
    def plain(f):
        """the most rows on which a plain sum of the same whole numbers holds, read as strictly as f"""
        i = sorted(f.cols); ok = np.isfinite(J.T.V[i]).all(0); X = J.T.V[i][:, ok]; t = 1.0001 * sum(0.0 if f.level == 0 or J.sharp(f.level, k) else 1.0 for k in i) * 0.5 + EPS * np.abs(X).sum(0)
        return max(float(np.mean(np.abs(X[0] + sum((1 - 2 * (s >> j & 1)) * x for j, x in enumerate(X[1:]))) <= t)) for s in range(2 ** (len(i) - 1))) if len(i) <= 5 and J.T.whole[i].all() else 0.0
    for f in found:
        copy = f.level != 9 and not (all(len(a) == 1 and a[0][1] == "id" for a in f.atoms) and np.all(np.abs(f.c) == abs(f.c[0])) and f.c0 == 0) and not all(a == ((a[0][0], "log"),) for a in f.atoms) and plain(f) >= (0.8 * f.share if f.share < 0.9 else f.share - 0.005)
        for g in found if f.level != 9 else ():
            if g is not f and g.level != 9 and g.cols <= f.cols and g.cost < f.cost:
                off = np.isfinite(J.T.V[sorted(f.cols)]).all(0) & ~H[id(g)]; copy |= f.share < 0.9 and off.sum() >= 10 and H[id(f)][off].mean() < 0.5 * f.share or g.cols == f.cols and slack[id(g)] < 1e-6 < 1e-3 * slack[id(f)] and g.share > 0.5
        if not copy:
            out.append(f)
    return out


def basis(found, J):
    """laws that do not follow from simpler ones, by the span of their gradients"""
    out = []; found = _copies(found, J)
    for f in sorted(found, key=lambda f: (f.level == 9, -round(f.share, 1), f.cost + 4 * sum(len(a) + (a[0][1] not in ("id", "log")) for a in f.atoms), -f.bits)):
        rel = _around(f.cols, out)
        if rel:
            G = _gradients(rel + [f], J.T, f.cols, r=_holds(f, J)); left = []        # off the law two ways to write it differ
            for q in range(G.shape[1]):
                B, x = G[:-1, q].T, G[-1, q]; left.append(np.linalg.norm(x - B @ _ls(B.T, x, 1e-6)))
            if left and np.median(left) < 0.02 or f.share < min(o.share for o in rel) - 0.05 and implies(out, J.T, f.cols):      # it follows, or it only comes near what follows
                continue
        out.append(f)
    return out


def implies(laws, T, cols):
    """do these laws together give a relation among exactly these columns"""
    cols = sorted(cols); rel = _around(cols, laws)
    if not rel or not all(any(i in f.cols for f in rel) for i in cols):
        return False
    G = _gradients(rel, T, cols, 12); yes = 0; rest = [i for i in range(T.K) if i not in cols]
    for q in range(G.shape[1]):
        g = G[:, q]; u, s, vt = np.linalg.svd(g[:, rest].T, full_matrices=True); s = np.concatenate([s, np.zeros(len(rel) - len(s))]); null = vt[s < 1e-3]; w = null @ g[:, cols]
        yes += bool(len(w)) and bool((np.linalg.norm(w, axis=0) > 1e-9).all()) and np.linalg.norm(w) > 1e-3
    return yes > 0.6 * G.shape[1]


# ---------------------------------------------------------------- text
def _name(a, names, T):
    s = []
    for i, m in a:
        n = names[i]; u = {"": "", "d": " deg", "h": " h"}[T.unit[i][0]] if T.unit[i] else ""
        s.append({"id": n, "log": "ln|%s|" % n, "sq": n + "^2", "inv": n, "isq": n + "^2", "sqrt": "sqrt(%s)" % n, "exp": "exp(%s)" % n, "sin": "sin(%s%s)" % (n, u), "cos": "cos(%s%s)" % (n, u), "lsin": "|sin(%s%s)|" % (n, u),
                  "lcos": "|cos(%s%s)|" % (n, u), "ltan": "|tan(%s%s)|" % (n, u), "lsinh": "|sinh(%s)|" % n}[m])
    if len(a) == 1:
        return "1/" + s[0] if a[0][1] in ("inv", "isq") else s[0]
    return s[0] + (" / " if a[1][1] in ("inv", "isq") else " * ") + s[1]


def text(f, names, T):
    """-> formula, kind, {term: number}"""
    from ._laws import _num, _sum
    t = f.target; o = [j for j in range(len(f.atoms)) if j != t]; c = {j: -f.c[j] / f.c[t] for j in o}; c0 = -f.c0 / f.c[t]; A = [_name(a, names, T) for a in f.atoms]; maps = {m for a in f.atoms for _, m in a}
    if all(len(a) == 1 and a[0][1] in LOGS for a in f.atoms):
        N = [names[a[0][0]] if a[0][1] == "log" and not np.nanmin(T.V[a[0][0]]) < 0 else "|%s|" % names[a[0][0]] if a[0][1] == "log" else s for a, s in zip(f.atoms, A)]; up = [] if abs(c0) < 1e-12 else [_num(float(np.exp(c0)))]; down = []
        for j in o:
            (up if c[j] > 0 else down).append(N[j] if _num(abs(c[j])) == "1" else "%s^%s" % (N[j], _num(abs(c[j]))))
        return N[t] + " = " + (" * ".join(up) or "1") + "".join(" / " + n for n in down), "power" if maps == {"log"} else "angle", {"ln|%s|" % N[j]: float(c[j]) for j in o} | {"const": float(c0)}
    if len(f.atoms) == 2 and len(maps) == 1 and (maps <= {"sq", "inv", "isq", "sqrt", "exp"}) and all(len(a) == 1 for a in f.atoms) and c0 == 0 and list(c.values()) == [1.0]:
        n = [names[a[0][0]] for a in f.atoms]; n = ["|%s|" % x for x in n] if maps <= {"sq", "isq"} and min(np.nanmin(T.V[i]) for i in f.cols) < 0 else n; return "%s = %s" % (n[t], n[1 - t]), "equal", {n[1 - t]: 1.0, "const": 0.0}
    kind = "linear" if maps == {"id"} and all(len(a) == 1 for a in f.atoms) else "squares" if maps == {"sq"} else "function" if len(f.cols) == 2 else "mixed"
    if kind == "linear" and list(c.values()) == [1.0] and c0 == 0:
        kind = "equal"
    return A[t] + " = " + _sum([c[j] for j in o], [A[j] for j in o], c0), kind, {A[j]: float(c[j]) for j in o} | {"const": float(c0)}


def _said(f, names, T, V, H):
    """text(), but said as what it is. A straight law of two columns whose allowance comes almost all from the coarse rounding of one of them tells only that one:
    month = round((day + 10) / 30). An approximate law has "~"; two columns that are only close to each other are "alike", which is no law"""
    from ._laws import _decimals, _num, _sum
    s, kind, k = text(f, names, T)
    if f.level == 9:
        return s.replace(" = ", " ~ ", 1), "alike" if kind == "equal" and f.wide > 10 else kind, k
    if kind != "linear" or len(f.cols) != 2:
        return s, kind, k
    i = [a[0][0] for a in f.atoms]; ok = np.isfinite(V[i]).all(0); w = [abs(f.c[j]) * np.median(H[i[j]][ok]) for j in (0, 1)]; q = int(np.argmax(w)); d = _decimals(H[i[q]][ok])
    if w[q] <= 0.9 * sum(w) or d is None:
        return s, kind, k
    x, y = V[i[1 - q]][ok], V[i[q]][ok]; m = -f.c[1 - q] / f.c[q]; whole = _num(1 / m) if len(_num(1 / m)) < len(_num(m)) else None      # y = round(m x + c), or round((x + c) / whole)
    m = 1 / float(whole) if whole else m; u = 1 if whole is None else 1 / m; right = lambda c: np.mean(np.abs(np.round(m * (x + c) if whole else m * x + c, d) - y) < 0.1 * 10.0 ** -d)
    c = -f.c0 / f.c[q] * u; e = (y - m * x) * u; e = e[np.abs(e - c) <= 1.001 * sum(w) / abs(f.c[q]) * abs(u)]; best = right(c)
    if best < f.share - 5e-4 and e.size:                      # the simplest constant puts numbers on the edge between two roundings: take one nearer the middle
        mid = (e.min() + e.max()) / 2
        for c1 in [float("%.*g" % (g, mid)) for g in range(1, 7)]:
            if right(c1) > best + 5e-4:
                c, best = c1, right(c1)
    t = _sum([1.0 if whole else m], [names[i[1 - q]]], c); t = t if whole is None or whole == "1" else "%s / %s" % ("(%s)" % t if c else t, whole)
    return "%s = round(%s%s)" % (names[i[q]], t, ", %d" % d if d else ""), "rounded", {names[i[1 - q]]: float(m), "const": float(c * m if whole else c)}


def _everywhere(f, V, H, unit):
    """share and number of all rows of the table, not of the sample"""
    cols = sorted(f.cols); pos = {i: j for j, i in enumerate(cols)}; hit = n = 0
    for lo in range(0, V.shape[1], 250000):
        T = Table(V[cols, lo:lo + 250000], H[cols, lo:lo + 250000], slice(None), [unit[i] for i in cols]); T.whole = f.whole; at = [tuple((pos[i], m) for i, m in a) for a in f.atoms]
        A, D = zip(*(T.atom(a) for a in at)); A = np.array(A); ok = np.isfinite(A).all(0) & np.all([np.isfinite(x) for d in D for x in d.values()], 0); r = np.flatnonzero(ok)
        if r.size:
            J = Judge(T); key = tuple(at); J.memo[key] = r, A[:, r], [{i: x[r] for i, x in d.items()} for d in D], list(range(len(cols)))
            hit += int(np.sum(np.abs(f.c @ A[:, r] + f.c0) <= J.allow(at, f.c, 2 if f.level == 9 else 101 + 10 * pos[f.level // 10 - 10] if f.level >= 100 else f.level) * f.wide)); n += r.size
    if all(a == ((a[0][0], "log"),) for a in f.atoms) and f.level != 9:      # a product: also the rows whose logarithms say nothing (0, 1 and 2 in whole numbers), by the range the rounding leaves
        ok = np.isfinite(V[cols]).all(0); lo = np.full(ok.sum(), f.c0 / f.c[f.target]); hi = lo.copy(); weak = np.zeros(ok.sum(), bool); free = np.zeros(ok.sum(), bool); sharp = lambda j, i: f.level >= 100 and i != f.level // 10 - 10 or f.level % 10 == 0 or 100 > f.level > 10 and f.whole[pos[i]]
        for j, a in enumerate(f.atoms):
            i = a[0][0]; e = f.c[j] / f.c[f.target]; x = np.abs(V[i][ok]); h = H[i][ok]; weak |= (x == 0) | (h > 0.2 * x); h = 0.0 * h if sharp(j, i) else h
            with np.errstate(all="ignore"):
                p, q = np.log(np.maximum(x * (1 - 1e-9) - h, 0)), np.log(x * (1 + 1e-9) + h)
            free |= (p == -np.inf) & (j != f.target) & (e > 0); lo, hi = (lo + e * p, hi + e * q) if e > 0 else (lo + e * q, hi + e * p)
        use = weak & ~free; hit += int(np.sum((lo[use] <= 0) & (hi[use] >= 0) | np.isnan(lo[use]) | np.isnan(hi[use]))); n += int(use.sum())
    f.share, f.rows = hit / max(n, 1), n


def _codes(v):
    """a column without its codes for a missing value: the largest or smallest value, on several rows, farther from the others than those are from each other"""
    for _ in range(6):
        u, c = np.unique(v[np.isfinite(v)], return_counts=True)
        if u.size < 8:
            return v
        bad = u[-1] if c[-1] > 2 and u[-1] - u[-2] > u[-2] - u[0] else u[0] if c[0] > 2 and u[1] - u[0] > u[-1] - u[1] else None
        if bad is None:
            return v
        v = np.where(v == bad, np.nan, v)
    return v


def _digits(f, J):
    """how many digits the constants of a law must be printed with to hold on as many rows as they do in the memory of the computer"""
    if f.level == 9:
        return 10
    r, A = J.parts(f.atoms)[:2]; tol = J.allow(f.atoms, f.c, f.level); c = f.c / f.c[f.target]; logs = all(len(a) == 1 and a[0][1] in LOGS for a in f.atoms); tol = tol / abs(f.c[f.target]); c0 = f.c0 / f.c[f.target]
    share = lambda c, c0: float(np.mean(np.abs(c @ A + c0) <= tol)); full = share(c, c0)
    for d in (10, 13):
        cut = lambda x: float("%.*g" % (d, x))
        if share(np.array([cut(x) for x in c]), -np.log(cut(np.exp(-c0))) if logs and abs(c0) < 300 else cut(c0)) >= full - 0.005:
            return d
    return 16


@np.errstate(all="ignore")
def find_laws(V, H, names, budget=600000, seed=0):
    """-> (list of (Found, formula, kind, constants), the bar from the twin, what the twin gave, the judge)"""
    V = np.array([_codes(v) for v in V])
    store = {}; a, J = discover(V, H, budget, seed, store=store); b, _ = discover(twin(V, H, seed + 1000), H, budget, seed, noisy=False, store=store)
    b = [f for f in b if f.level != 9]; bar = max([0.0] + [f.bits for f in b])            # wider than the rounding: on the twin these are the true laws, blurred
    a = basis([f for f in a if f.level == 9 or f.bits > bar], J)
    for f in a:
        f.whole = J.T.whole[sorted(f.cols)]; _everywhere(f, V, H, J.T.unit)
    from . import _laws
    out = []
    for f in sorted(a, key=lambda f: (f.level == 9, -f.bits)):
        mark = _laws.DIGITS.set(_digits(f, J))
        try:
            out.append((f,) + _said(f, names, J.T, V, H))
        finally:
            _laws.DIGITS.reset(mark)
    return out, bar, b, J
