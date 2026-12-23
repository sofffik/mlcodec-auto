"""Laws in numbers: formulas that give a column from other columns, or a series from its own past, as well as the printed digits
allow. A law is fitted on one part of the rows and counted on the rest."""
from dataclasses import dataclass, field
import warnings
from contextvars import ContextVar
from math import log2, pi
from typing import Dict, Tuple

import numpy as np

from ._find import find, simplest

SHARE, SCREEN = 0.5, 12


@dataclass
class Law:
    """formula    as text;  target, inputs   column names (inputs is empty for a law of one column by itself)
    share      part of all rows of the table on which it holds within the rounding of all numbers in it
    bits       evidence: what the law saves in coding the target, less its constants and the number of formulas tried
    constants  name -> value
    exact      the misses are no wider than the rounding of the numbers;  error  how many roundings wide they are, for 98 % of the rows"""
    kind: str
    formula: str
    target: str
    inputs: Tuple[str, ...] = ()
    share: float = 1.0
    rows: int = 0
    bits: float = 0.0
    constants: Dict[str, float] = field(default_factory=dict)
    exact: bool = True
    error: float = 1.0

    def __str__(self):
        return "%s   [%s; %.4g %% of %d rows; %s]" % (self.formula, self.kind, 100 * self.share, self.rows, "%.0f bits" % self.bits if self.exact else "approximate, within %.3g roundings" % self.error)


def _read(v):
    """float32 numbers printed in the fewest digits and read back as float64 -> the float32 numbers they were; others as they are"""
    if v.dtype == np.float64:
        f = np.unique(v[np.isfinite(v) & (v != 0)]); f = f[:: max(1, f.size // 2000)]
        if f.size > 20 and np.abs(f).max() < 3e38 and np.abs(f).min() > 1e-37 and all(float(str(np.float32(x))) == x for x in f.tolist()):
            w = v.astype(np.float32).astype(np.float64); d = np.mean(np.array([len(("%.9g" % abs(x)).split("e")[0].replace(".", "").strip("0")) for x in f.tolist()]) >= 7)
            return w if d > 0.5 else v                            # short numbers fit float32 as well, and they are what was printed
    return v


def _half(v):
    """half the last printed digit of each number. How the numbers were written is what tells them in the fewest digits: all with as many
    decimals, all with as many significant digits, or each with its own; numbers that do not fit are exceptions and keep their own
    digits. Else half the float32 spacing, one a value; other float64 numbers come out of longer computations whose errors add up:
    compared to about 12 digits of the largest value"""
    f = v[np.isfinite(v)]
    if not f.size:
        return np.zeros(v.shape)
    w = f.astype(np.float64); s = w if w.size <= 20000 else w[np.random.default_rng(4).integers(0, w.size, 20000)]; top = float(np.abs(s).max())
    with np.errstate(over="ignore"):
        single = v.dtype == np.float32 or np.array_equal(s.astype(np.float32).astype(np.float64), s)
    x = np.abs(np.where(np.isfinite(v), v, 0)).astype(np.float64); sp = lambda y: np.spacing(np.minimum(y, 3e38).astype(np.float32)).astype(np.float64) if single else np.spacing(y)
    def own(y):                                               # decimals a number needs, less than 0 when it ends in zeros; 99: it was not printed
        from ._engine import _load
        y = np.ascontiguousarray(y, float); e = np.ascontiguousarray(sp(y), float); d0 = np.empty(y.shape, np.int8); _load().fdlw_own(y.size, y.ctypes.data, e.ctypes.data, 1.0 if single else 4.0, d0.ctypes.data); return d0
    z = s[s != 0]; u, c = np.unique(z, return_counts=True)
    while c.size > 5 and c.max() > 0.2 * c.sum():             # a value that stands on many rows (100 %, a full scale) tells its digits once, not on every row
        z = z[z != u[c.argmax()]]; u, c = np.delete(u, c.argmax()), np.delete(c, c.argmax())
    z = np.abs(z); full = np.maximum(7.2 if single else 16.0, 1.0); size = np.log10(z) if z.size else z; o = own(z).astype(int); e = np.floor(size); free = np.where(o < 99, np.maximum(size, 0) + np.maximum(o, 0) + 1.0, full) + 1.0      # digits when it stands alone
    odd = 4.0 / max(np.unique(z).size, 1)                     # the less usual ways to write numbers have to save 4 digits over the different values
    cost = {"own": free.mean() if (o < 99).any() else np.inf, "none": full}
    for d in range(-9, 13):
        ok = o <= d
        if ok.any():
            q = ok.mean(); cost["dec", d] = np.mean(np.where(ok, np.maximum(size + d, 0), free)) + (odd if d < 0 else 0) - (np.log10(q) * q + np.log10(max(1 - q, 1e-9)) * (1 - q))
    for k in range(1, 11):
        ok = o <= k - 1 - e
        if ok.any() and top < 1e15:
            q = ok.mean(); cost["sig", k] = np.mean(np.where(ok, k - 1 + size - e, free)) - (np.log10(q) * q + np.log10(max(1 - q, 1e-9)) * (1 - q)) + odd
    pick = min(cost, key=cost.get) if z.size else ("dec", 0); plain = 0.5 * sp(x) if single else np.full(v.shape, top * 2.0 ** -40)
    if pick == "none":                                        # whole numbers of 16 digits are counts, not results of a computation
        return np.full(v.shape, 0.5) if not single and top < 2 ** 53 and (w == np.rint(w)).all() else plain
    o = own(x); alone = np.where(o < 99, 0.5 * 10.0 ** -np.clip(o, 1, 12).astype(float), plain)      # a whole number is taken as printed with one decimal
    if pick == "own":
        h = alone
    elif pick[0] == "dec":
        h = np.maximum(0.5 * 10.0 ** float(-pick[1]), np.where(o <= pick[1], 0, alone))      # a stray number with more digits is not trusted beyond its column
    else:
        e = np.floor(np.log10(np.where(x > 0, x, 1.0))); u = 0.5 * 10.0 ** (e - pick[1] + 1); h = np.where(o <= pick[1] - 1 - e, u, np.maximum(u, alone))
    return np.where(x == 0, h[x > 0].min() if (x > 0).any() else 0.5, h) if pick == "own" or pick[0] == "sig" else h


def _decimals(h):
    """the number of printed decimals behind a constant half width, or None"""
    if h.size and h[0] > 0 and (h == h[0]).all():
        d = round(-np.log10(2 * h[0]))
        if 0 <= d <= 12 and abs(2 * h[0] * 10.0 ** d - 1) < 1e-9:
            return d
    return None


class _Col:
    def __init__(self, name, v):
        v = _read(np.asarray(v)); self.name, self.v = name, v.astype(np.float64); self.h = _half(v)
        f = self.v[np.isfinite(self.v)]
        with np.errstate(over="ignore"):
            self.single = bool(np.array_equal(f.astype(np.float32).astype(np.float64), f))
        u, c = np.unique(f, return_counts=True)
        self.distinct = u.size; self.mode = u[c.argmax()] if u.size and c.max() > 0.05 * f.size and u.size > 2 else None


# spaces in which a law is a plain sum: name -> (map, its derivative), and where it may be used
def _logabs(x):
    return np.log(np.abs(x))


MAPS = {"": (lambda x: x, lambda x: np.ones_like(x)), "log": (_logabs, lambda x: 1 / np.abs(x)), "sq": (np.square, lambda x: 2 * np.abs(x)),
        "inv": (lambda x: 1 / x, lambda x: 1 / x ** 2), "sqrt": (np.sqrt, lambda x: 0.5 / np.sqrt(x)), "exp": (np.exp, np.exp),
        "sin": (np.sin, lambda x: np.abs(np.cos(x))), "cos": (np.cos, lambda x: np.abs(np.sin(x))),
        "logtan": (lambda x: _logabs(np.tan(x)), lambda x: 2 / np.abs(np.sin(2 * x))), "logsinh": (lambda x: _logabs(np.sinh(x)), lambda x: 1 / np.abs(np.tanh(x))),
        "logsin": (lambda x: _logabs(np.sin(x)), lambda x: np.abs(1 / np.tan(x)))}


def _to(c, m):
    """a column in a space -> (values, half width of the rounding there); nan where the map does not apply"""
    f, d = MAPS[m]
    with np.errstate(all="ignore"):
        x, h = f(c.v), c.h * d(c.v)
        bad = ~np.isfinite(x) | ~np.isfinite(h) | (h > 0.2 if m.startswith("log") else False)
        if m == "exp":
            bad |= np.abs(c.v) > 300
    return np.where(bad, np.nan, x), np.where(bad, np.nan, h)


def _ls(A, y, w):
    s = np.abs(A * w).max(1); s[s == 0] = 1
    c = np.linalg.lstsq((A * w / s[:, None]).T, y * w, rcond=1e-13)[0]
    return c / s


def _tol(A, h, y, hy, c):
    """what rounding alone may do to y - c A"""
    a = np.abs(c) @ np.abs(A)
    return hy + np.abs(c) @ h + 4 * np.spacing(np.abs(y) + a)


def _fit(A, h, y, hy, fixed=None):
    """least squares on the rows that agree with each other. fixed: {row of A: value}. -> coefficients, or None"""
    k = A.shape[0]; fixed = fixed or {}; free = [i for i in range(k) if i not in fixed]
    c = np.zeros(k)
    for i, x in fixed.items():
        c[i] = x
    if not free:
        return c
    if y.size < 4 * len(free) + 8:
        return None
    z = y - c @ A; keep = np.ones(y.size, bool); w = 1 / np.maximum(hy, 1e-3 * np.median(hy) + 1e-300); old = None
    for _ in range(12):
        if keep.sum() < len(free) + 4:
            return None
        try:
            c[free] = _ls(A[free][:, keep], z[keep], w[keep])
        except np.linalg.LinAlgError:
            return None
        t = _tol(A, h, y, hy, c); q = np.abs(y - c @ A) / t; w = 1 / np.maximum(t, 1e-3 * np.median(t))
        keep = q <= max(1.0, 2.5 * np.median(q))
        if old is not None and np.array_equal(old, keep):
            break
        old = keep
    return c if np.median(q) <= 1.2 else None


def _plain(lo, hi, most):
    """simplest(lo, hi) as (numerator, denominator), None when the denominator is above most: whole numbers only, and it stops early"""
    if not (np.isfinite(lo) and np.isfinite(hi)):
        return None
    if lo <= 0 <= hi:
        return 0, 1
    if hi < 0:
        q = _plain(-hi, -lo, most); return q and (-q[0], q[1])
    (a, b), (c, d) = float(lo).as_integer_ratio(), float(hi).as_integer_ratio(); p0, q0, p1, q1 = 0, 1, 1, 0
    while True:
        k, rest = divmod(a, b)
        if rest and (k + 1) * d <= c:
            k += 1; rest = 0
        if not rest:
            return (k * p1 + p0, k * q1 + q0) if k * q1 + q0 <= most else None
        p0, q0, p1, q1 = p1, q1, k * p1 + p0, k * q1 + q0
        if q1 > most:
            return None
        a, b, c, d = d, c - k * d, b, rest


def _short(x, err):
    """the simplest numbers within err of x, simplest first"""
    out = []
    if abs(x) <= err:
        return [0.0]
    p = _plain(x - err, x + err, 64)
    if p:
        out.append(p[0] / p[1])
    dec = next((float("%.*g" % (d, x)) for d in range(1, 10) if abs(float("%.*g" % (d, x)) - x) <= err), None)
    for u in (pi, 180 / pi, float(np.log(10)), float(1 / np.log(10)), float(np.log(2)), float(1 / np.log(2))):
        q = (abs(x) - err) / u <= 12 and _plain((x - err) / u, (x + err) / u, 12)
        if q and 0 < abs(q[0]) <= 12:
            out.append(q[0] / q[1] * u)
    if dec is not None:
        out.insert(0 if len(_num(abs(dec)).replace(".", "").strip("0")) <= 4 else len(out), dec)
    return out


def _tidy(A, h, y, hy, c):
    """simple constants in place of the fitted ones, where no row speaks against them"""
    def hit(c):
        q = np.abs(y - c @ A) / _tol(A, h, y, hy, c)
        return np.mean(q <= 1), np.mean(np.minimum(q, 2))
    base, loss = hit(c); fixed = {}; last = A.shape[0] - 1
    if last > 0 and c[last] != 0 and (A[last] == 1).all():       # first of all: does it need a constant at all
        q = _fit(A, h, y, hy, {last: 0.0}); new = (0, 9) if q is None else hit(q)
        if new[0] >= base - 0.002 and new[1] <= 1.03 * loss + 0.002:
            fixed[last] = 0.0; c = q
    for i in np.argsort(-np.abs(c) * np.abs(A).max(1)):
        if i in fixed:
            continue
        spread = float(np.abs(A[i]).max()) or 1.0; t = float(np.median(_tol(A, h, y, hy, c)))
        for wide in (300.0, 30.0, 3.0, 0.3, 0.03):
            for x in _short(float(c[i]), wide * t / spread + 4 * abs(float(np.spacing(c[i])))):
                q = _fit(A, h, y, hy, {**fixed, i: x})
                new = (0, 9) if q is None else hit(q)
                if new[0] >= base - (0 if wide > 3 else 0.002) and new[1] <= 1.03 * loss + 0.002:      # nor do the misses grow
                    fixed[i] = x; c = q; break
            if i in fixed:
                break
    return c


def _count(A, h, y, hy, c, info, base=None, few=30):
    """-> (share of the rows that hold, evidence in bits a row) or None when this looks like closeness and not like a law"""
    t = _tol(A, h, y, hy, c); r = np.abs(y - c @ A); ok = r <= t * 1.0001
    q = ok[info]
    if q.size < 30:
        return None
    if np.unique(y[ok & info]).size < few and not np.isin(c, (-1.0, 0.0, 1.0)).all():
        return None                                      # a handful of different values: any curve can be bent through them
    share = float(q.mean()); band = float(np.mean((r > t) & (r <= 3 * t) & info) / max(info.mean(), 1e-9))
    if share < SHARE or band > 0.15 * share:             # residuals that thin out slowly: two columns that are merely close
        return None
    # printed numbers: a spoiled row misses by far, a merely close formula misses by a little
    if float(np.median(t[info])) > 1e-5 * float(np.ptp(y[info])) and band > max(0.002, 0.35 * (1 - share)) and share < 0.985:
        return None
    g = np.random.default_rng(1); p = c @ A; j = np.flatnonzero(info); m = 0.0
    for _ in range(4):
        k = g.permutation(j); m += np.mean(np.abs(y[j] - p[k]) <= t[j])
    for b in base if base is not None else ():          # a series: what a smooth curve carried on already explains is no evidence
        m = max(m, 4 * float(np.mean(np.abs(y[j] - b[j]) <= 1.5 * t[j])))
    p0 = min(max(m / 4, 0.25 / j.size), 1 - 1e-9); s = min(share, 1 - 0.25 / j.size)
    return (float(ok.mean()), s * log2(s / p0) + (1 - s) * log2((1 - s) / (1 - p0)), j.size) if s > p0 else None


DIGITS = ContextVar("digits", default=10)                      # of a printed constant; more when the law needs them


def _num(x):
    return "%.*g" % (DIGITS.get(), x)


def _sum(c, names, const):
    out = ""; ln10 = np.log(10)
    c, names = zip(*[(x * ln10, "log10" + n[2:]) if n.startswith("ln|") and len(_num(x * ln10)) < len(_num(x)) else (x, n) for x, n in zip(c, names)])
    for x, n in list(zip(c, names)) + ([(const, None)] if const else []):
        if x == 0:
            continue
        a = _num(abs(x)); t = a if n is None else n if a == "1" else "%s * %s" % (a, n)
        out += (" - " if x < 0 else " + ") + t if out else ("-" if x < 0 else "") + t
    return out or "0"


def _wrap(m, n):
    return {"": n, "sq": n + "^2", "inv": "1/" + n, "log": "ln|%s|" % n}.get(m, "%s(%s)" % (m, n))


def _product(c, names, const):
    up = [] if abs(np.exp(const) - 1) < 1e-12 else [_num(float(np.exp(const)))]; down = []
    for x, n in zip(c, names):
        if x:
            (up if x > 0 else down).append(n if abs(x) == 1 else "%s^%s" % (n, _num(abs(x))))
    return (" * ".join(up) or "1") + "".join(" / " + n for n in down)


class _Search:
    def __init__(self, cols, seed=0):
        self.c = cols; self.n = cols[0].v.size; self.laws = []; self.tried = 0; self.cache = {}; self.rounded = frozenset()
        g = np.random.default_rng(seed); order = g.permutation(self.n)
        self.shuffled = True; self.train, self.test = order[: min(self.n // 2, 3000)], np.sort(order[min(self.n // 2, 3000):][:200000])
        self.g = g; self.seen = []

    def col(self, i, m):
        if (i, m) not in self.cache:
            self.cache[i, m] = _to(self.c[i], m)
        return self.cache[i, m]

    def matrix(self, xs, rows, const):
        A = [self.col(i, m)[0][rows] for i, m in xs]; h = [self.col(i, m)[1][rows] for i, m in xs]
        if const:
            A.append(np.ones(rows.size)); h.append(np.zeros(rows.size))
        return np.array(A), np.array(h)

    def attempt(self, ym, xs, const=True, kind="", base=None):
        """fit y = sum c x + const in its space, simplify, count on the other rows; keep it when it is a law"""
        self.tried += 1
        y, hy = self.col(*ym); A, h = self.matrix(xs, self.train, const)
        ok = np.isfinite(A).all(0) & np.isfinite(y[self.train])
        if ok.sum() < 20 or ok.sum() < 0.02 * ok.size:
            return None
        a = A[:, ok], h[:, ok], y[self.train][ok], hy[self.train][ok]
        mode = self.c[ym[0]].mode; use = np.ones(ok.sum(), bool) if mode is None else self.c[ym[0]].v[self.train][ok] != mode
        if use.sum() < 20:
            return None
        a = tuple(q[..., use] for q in a); c = _fit(*a)
        if c is None:
            return None
        c = _tidy(*a, c); k = len(xs)
        if not np.any(c[:k]) or (k > 1 and np.any(c[:k] == 0)):
            return None                                       # a shorter law: it is tried by itself
        A, h = self.matrix(xs, self.test, const); ok = np.isfinite(A).all(0) & np.isfinite(y[self.test])
        yt = self.c[ym[0]].v[self.test][ok]; got = _count(A[:, ok], h[:, ok], y[self.test][ok], hy[self.test][ok], c, np.ones(yt.size, bool) if mode is None else yt != mode, None if base is None else [b[self.test][ok] for b in base], 12 if kind == "linear" and k == 1 and const and c[1] == 0 else 30)
        if got is None:
            return None
        bits = got[1] * got[2] - sum(8 if len(_num(x)) < 5 else 40 for x in c if x) - log2(self.tried + 1) - 10 * k
        if bits < 40:
            return None
        names = [self.c[i].name for i, _ in xs]; t = self.c[ym[0]].name; d = c[k] if const else 0.0
        if ym[1].startswith("log") and all(m == "log" for _, m in xs):
            left = {"log": "|%s|" % t if (self.c[ym[0]].v < 0).any() else t}.get(ym[1], "|%s(%s)|" % (ym[1][3:], t)); text = left + " = " + _product(c[:k], names, d)
        else:
            text = _wrap(ym[1], t) + " = " + _sum(c[:k], [_wrap(m, n) for (_, m), n in zip(xs, names)], d)
        law = Law(kind, text, t, tuple(dict.fromkeys(names)), got[0], int(ok.sum()), bits, {**{_wrap(m, n): float(x) for (_, m), n, x in zip(xs, names, c)}, **({"const": float(d)} if const else {})})
        law._cols = frozenset([ym[0]] + [i for i, _ in xs]); law._rough = bool(self.rounded); return law


def _numbers(v, name):
    """a column as float32 or float64, or the reason why it cannot take part"""
    if isinstance(v, np.ma.MaskedArray):
        v = v.astype(np.float64).filled(np.nan) if v.dtype.kind in "fiu" else v.filled()
    v = np.asarray(v)
    if v.ndim != 1:
        raise TypeError("mlcodec_auto: column %s must be a 1-D array of numbers" % name)
    if v.dtype.kind == "f":
        return (v if v.dtype in (np.float32, np.float64) else v.astype(np.float64)), ""
    if v.dtype.kind not in "iu":
        return None, "holds no numbers (%s)" % v.dtype
    if v.size and max(abs(int(v.min())), abs(int(v.max()))) >= 2 ** 53:
        return None, "holds whole numbers of 2^53 and more, which float64 cannot tell apart; subtract an offset first"
    return v.astype(np.float64), ""


def laws(table, names=None, approximate=True, budget=600000):
    """table: dict name -> 1-D array, a DataFrame, or a 2-D array whose columns are the variables (names: what to call them). All columns have the same
    rows. Columns without numbers (text, dates, true / false) are left out with a warning.
    approximate  also the laws that hold with misses wider than the rounding of the numbers (Law.exact is False, Law.error says how wide)
    budget       how many sets of terms each family of formulas may try; more finds more in wide tables and takes longer
    -> list of Law: the exact ones, then the approximate ones, each the best supported first"""
    if isinstance(table, dict) or hasattr(table, "columns") and hasattr(table, "items"):      # a pandas DataFrame too
        items = [(n, v if isinstance(v, np.ma.MaskedArray) else np.asarray(v)) for n, v in table.items()]
    else:
        a = np.asarray(table)
        if a.ndim != 2:
            raise ValueError("mlcodec_auto: a table has two dimensions; one series goes to series_laws")
        if names is not None and len(names) != a.shape[1]:
            raise ValueError("mlcodec_auto: %d names for %d columns" % (len(names), a.shape[1]))
        a = table if isinstance(table, np.ma.MaskedArray) else a; items = [("x%d" % i if names is None else names[i], a[:, i]) for i in range(a.shape[1])]
    if len({str(n) for n, _ in items}) < len(items):
        raise ValueError("mlcodec_auto: two columns have the same name")
    if not isinstance(budget, (int, float, np.integer)) or not budget >= 1:
        raise ValueError("mlcodec_auto: budget is a whole number of 1 or more")
    cols = []
    for n, v in items:
        v, why = _numbers(v, n)
        w = v[np.isfinite(v)] if v is not None else np.zeros(0)
        if w.size and 0 < np.ptp(w / 2) < 5e-9 * np.abs(w).max():
            v, why = None, "changes only after its first 8 digits; subtract an offset first"
        if v is None:
            warnings.warn("mlcodec_auto: column %s is left out: it %s" % (n, why), stacklevel=2); continue
        cols.append(_Col(str(n), v))
    if len({c.v.size for c in cols}) > 1:
        raise ValueError("mlcodec_auto: the columns differ in length")
    if len(cols) < 2 or cols[0].v.size < 12:
        return []
    from ._engine import find_laws
    V = np.array([c.v.astype(np.float64) for c in cols]); V[~np.isfinite(V)] = np.nan; H = np.array([np.where(np.isfinite(v), c.h, np.nan) for c, v in zip(cols, V)]); H[np.isnan(H)] = 0.0
    out = []
    for f, formula, kind, c in find_laws(V, H, [q.name for q in cols], budget)[0]:
        if f.level == 9 and not approximate:
            continue
        t = [i for i, _ in f.atoms[f.target]][0]; t = next(i for i in f.cols if i != t) if kind == "rounded" and not formula.startswith(cols[t].name + " = round(") else t
        out.append(Law(kind, formula, cols[t].name, tuple(cols[i].name for i in sorted(f.cols) if i != t), float(f.share), int(f.rows), float(f.bits), c, f.level != 9, float(f.wide)))
    return _named(out, cols)


def _named(laws, cols):
    """a number in a formula that stands in a column of its own, the same on all rows, is called by the name of that column"""
    fixed = {}
    for c in cols:
        if c.distinct == 1 and abs(c.v[np.isfinite(c.v)][0]) not in (0.0, 1.0):
            fixed.setdefault(_num(abs(c.v[np.isfinite(c.v)][0])), c.name)
    for q in laws if fixed else ():
        parts = q.formula.split(" "); names = [fixed.get(x) for x in parts]
        if any(names):
            q.formula = " ".join(n or x for n, x in zip(names, parts)); q.inputs += tuple(dict.fromkeys(n for n in names if n))
    return laws


def _same_places(v, back):
    """series: the shift P for which x[t] = x[t - P] (or the mirror) holds most often, by correlating random labels"""
    u, i, c = np.unique(v, return_inverse=True, return_counts=True); n = v.size
    g = np.random.default_rng(3); lab = np.where(c > 0.05 * n, 0.0, g.choice([-1.0, 1.0], u.size)) if u.size > 40 else g.standard_normal(u.size)
    z = lab[i.ravel()]; z = z - z.mean(); m = 1 << int(np.ceil(np.log2(2 * n)))
    f = np.fft.rfft(z, m); r = np.fft.irfft(f * (f if back else np.conj(f)), m)
    if back:                                                  # x[t] = x[S - t]
        return [int(np.argmax(r[n // 2: 3 * n // 2]) + n // 2)]
    q = r[1: 2 * n // 3] / np.arange(n - 1, n - 2 * n // 3, -1)[: 2 * n // 3 - 1]
    top = q.max(initial=0)
    return [int(np.flatnonzero(q >= 0.9 * top)[0]) + 1] if top > 0 else []


def _chance(on, t, s, n):
    """bits: values that hit a grid of step s within t, against values that fall anywhere. Values known no better than half a step
    say nothing and are left out, and distinct values that fall on one n count once"""
    first = np.zeros(on.size, bool); j = np.flatnonzero(on); first[j[np.unique(n[j], return_index=True)[1]]] = True; on = first
    k = 2 * t < 0.5 * s
    if k.sum() < 40 or on[k].mean() < 0.8:
        return 0.0
    on, t = on[k], t[k]; p = np.clip(2 * t / s, 1e-300, 1); q = float(np.clip(on.mean(), 0.5 / on.size, 1 - 0.5 / on.size))
    return float(np.sum(np.where(on, np.log2(q / p), np.log2((1 - q) / (1 - p))))) if q > p.mean() else 0.0


def _steps(w, hw):
    """sorted distinct values, each known to within hw -> (step, reference, share on the grid, evidence in bits) or None. The first
    guesses are gaps between neighbours; each is made sharper on spans that double, so that n never slips by one"""
    d = np.diff(w); hd = hw[1:] + hw[:-1]; real = d[d > 4 * hd]; best = None
    if real.size < 20:
        return None
    seen = []
    for q in (0.002, 0.02, 0.1, 0.3, 0.6):
        g = float(np.quantile(real, q, method="nearest")); g = float(np.median(real[(real > 0.93 * g) & (real < 1.07 * g)]))
        for k in (1, 2, 3):
            if any(abs(g / k / x - 1) < 0.01 for x in seen):
                continue
            seen.append(g / k); s = g / k; m = w.size // 2; a = float(w[m]); span = 8 * s; end = max(w[-1] - a, a - w[0])
            for _ in range(80):
                lo, hi = np.searchsorted(w, (a - span, a + span)); x, h = w[lo:hi], hw[lo:hi]; n = np.rint((x - a) / s); r = np.abs(x - a - n * s); on = r <= np.maximum(2 * h, 0.15 * s)
                if on.sum() < 5 or on.mean() < 0.6 or np.ptp(n[on]) == 0:
                    if span >= end or hi - lo >= 12:
                        break
                    span *= 2; continue
                c = _ls(np.array([n[on], np.ones(on.sum())]), x[on], 1 / np.maximum(h[on], 1e-300)); s, a = float(c[0]), float(c[1])
                if span >= end or s <= 0:
                    break
                span *= 2
            if not s > 0 or not span >= end:
                continue
            t = 1.0001 * hw + 4 * np.spacing(np.abs(w)); on = np.abs(w - a - np.rint((w - a) / s) * s) <= t; share = float(on.mean())
            bits = _chance(on, t, s, np.rint((w - a) / s)) - 100 - log2(len(seen) + 5)
            if share >= 0.8 and bits > 40 and (best is None or bits > best[3]):
                best = s, a, share, bits
    if best is None:
        return None
    s, a = best[:2]; t = 1.0001 * hw + 4 * np.spacing(np.abs(w)); n = np.rint((w - a) / s); good = np.abs(w - a - n * s) <= t
    m = int(np.gcd.reduce((n[good] - n[good][0]).astype(np.int64)))          # every second one only: a wider step
    if m > 1:
        a += float(n[good][0]) * s; s *= m; n = np.rint((w - a) / s)
    k = round(a / s)
    if abs(a - k * s) <= 4 * float(np.median(t)):                           # counted from 0
        a, n = 0.0, n + k
    one = np.array([n, np.ones(n.size)]); c = _tidy(one, np.zeros((2, n.size)), w, t, np.array([s, a])); s, a = float(c[0]), float(c[1])
    on = np.abs(w - a - np.rint((w - a) / s) * s) <= t if s > 0 else np.zeros(1, bool)
    return (s, a, float(on.mean()), best[3]) if on.mean() >= 0.8 else None


THROUGH = (("ln(%s)", "exp", lambda u: np.abs(u).max() < 80), ("log10(%s)", "ten", lambda u: np.abs(u).max() < 35), ("sqrt(%s)", "sq", lambda u: u[0] >= 0),
           ("exp(%s)", "log", lambda u: u[0] > 0), ("1/(%s)", "inv", lambda u: True), ("(%s)^2", "sqrt", lambda u: u[0] >= 0))
MAPS["ten"] = (lambda x: 10.0 ** x, lambda x: np.log(10) * 10.0 ** x)


def _through(v, h):
    """a column that is a function of evenly spaced numbers, value = f(a + n * s) -> Law pieces or None"""
    f = np.isfinite(v); u, i = np.unique(v[f], return_index=True); hu = h[f][i]
    if u.size < 40:
        return None
    best = None; keep = np.ones(u.size, bool)
    for name, m, ok in THROUGH:
        if not ok(u):
            continue
        with np.errstate(all="ignore"):
            w, hw = MAPS[m][0](u), hu * MAPS[m][1](u)
        k = np.isfinite(w) & np.isfinite(hw)
        if k.sum() < 40:
            continue
        w, hw = w[k], hw[k]; j = np.argsort(w); w, hw = w[j], hw[j]; hw = np.maximum(hw, 1e-3 * np.median(hw))
        clear = hw <= np.quantile(hw, 0.5); g = _steps(w, hw) or _steps(w[clear], hw[clear])
        if g is None:
            continue
        s, a = g[:2]; t = 1.0001 * hw + 4 * np.spacing(np.abs(w)); on = np.abs(w - a - np.rint((w - a) / s) * s) <= t
        bits = _chance(on, t, s, np.rint((w - a) / s)) - 100
        if on.mean() >= 0.8 and bits > 40 and (best is None or bits > best[2]):
            best = name % _sum([s], ["n"], a), float(on.mean()), bits, dict(step=s, reference=a), int(w.size)
    return best


def series_laws(x, name="x"):
    """x: one series in its order. -> list of Law: a grid, a function of a grid, a formula in t, a rule from the values before,
    a period, a mirror"""
    v, why = _numbers(x, name)
    if v is None:
        raise ValueError("mlcodec_auto: the series %s" % why) if "2^53" in why else TypeError("mlcodec_auto: a series is a 1-D array of numbers")
    out = []; f = np.isfinite(v)
    if f.sum() < 60:
        return out
    col = _Col(name, v); n = v.size
    if col.distinct == 1:
        return [Law("constant", "%s = %s" % (name, _num(v[f][0])), name, (), 1.0, int(f.sum()), 64.0 * f.sum(), dict(const=float(v[f][0])))]
    d = _decimals(col.h); g = find(v)
    if g is not None and g.corrections < 0.5 * col.distinct and (d is None or g.step > 1.5 * 10.0 ** -d):
        near = np.abs(col.v[f] - g.reference - np.rint((col.v[f] - g.reference) / g.step) * g.step) <= 1.0001 * col.h[f]
        out.append(Law("grid", "%s = %s, n whole" % (name, _sum([g.step], ["n"], g.reference)), name, (), float(near.mean()), int(f.sum()), float(f.sum()) * max(0.0, -log2(min(1.0, 2 * float(np.median(col.h[f])) / g.step))), dict(step=g.step, reference=g.reference)))
    else:
        if d is not None:
            out.append(Law("whole numbers" if d == 0 else "decimals", "%s = n%s, n whole" % (name, " / 1%s" % ("0" * d) if d else ""), name, (), 1.0, int(f.sum()), 0.0, dict(decimals=d)))
        u, i = np.unique(col.v[f], return_index=True); q = _steps(u, np.maximum(col.h[f][i], 1e-300)) if u.size >= 40 else None
        if q:
            out.append(Law("grid", "%s = %s, n whole" % (name, _sum([q[0]], ["n"], q[1])), name, (), q[2], int(u.size), q[3], dict(step=q[0], reference=q[1])))
        else:
            q = _through(col.v, col.h)
            if q:
                out.append(Law("function of a grid", "%s = %s, n whole" % (name, q[0]), name, (), q[1], q[4], q[2], q[3]))
    # a formula in t
    t = np.arange(n, dtype=np.float64); ts = [_Col(name + "[t]", v)] + [_Col(k, t ** p) for k, p in (("t", 1), ("t^2", 2), ("t^3", 3))]
    for c in ts[1:]:
        c.h = np.zeros(n)
    S = _Search(ts)
    for xs, ym, kind in (((1,), "", "arithmetic"), ((1,), "log", "geometric"), ((1, 2), "", "polynomial"), ((1, 2, 3), "", "polynomial")):
        q = S.attempt((0, ym), [(i, "") for i in xs], True, kind)
        if q:
            q.inputs = (); q.target = name; return [l for l in out if l.kind in ("decimals", "whole numbers")] + [q]
    # equal to itself further back, or mirrored
    for back in (False, True):
        for P in _same_places(np.where(f, col.v, 0.0), back):
            i = np.arange(P, n) if not back else np.arange(max(0, P - n + 1), min(n, P + 1)); j = i - P if not back else P - i
            if back:
                k = i > j; i, j = i[k], j[k]
            info = f[i] & f[j]; info &= col.v[i] != col.mode if col.mode is not None else True
            if not back and P > 1:                           # a slow series repeats its last value anyway
                info &= col.v[i] != col.v[i - 1]
            if info.sum() < 60:
                continue
            same = col.v[i][info] == col.v[j][info]; near = np.abs(col.v[i][info] - col.v[j][info]) <= 4 * (col.h[i][info] + col.h[j][info])
            if near.sum() > 1.15 * same.sum():                # close, not equal
                continue
            p0 = max(float(np.mean(col.v[i][info] == np.random.default_rng(2).permutation(col.v[j][info]))), 0.25 / info.sum()); share = float(same.mean())
            if share > SHARE and share > 2 * p0:
                out.append(Law("mirror" if back else "period", "%s[t] = %s[%s]" % (name, name, "%d - t" % P if back else "t - %d" % P), name, (), share, int(info.sum()), info.sum() * share * log2(share / p0) - 40, dict(shift=P)))
                if share > 0.99:
                    return out
    # a rule from the values before
    L = 3; w = [v[L - k: n - k] for k in range(L + 1)]
    cs = [_Col("%s[t%s]" % (name, "-%d" % k if k else ""), q) for k, q in enumerate(w)]
    S = _Search(cs); a, b, c = (q.v for q in cs[1:]); smooth = [a, 2 * a - b, 3 * a - 3 * b + c]
    sq = _Col("%s[t-1]^2" % name, w[1].astype(np.float64) ** 2); sq.h = 2 * np.abs(cs[1].v) * cs[1].h; cs.append(sq)
    for xs in ((1,), (1, 2), (1, 4), (1, 2, 3)):
        q = S.attempt((0, ""), [(i, "") for i in xs], True, "recurrence", base=smooth)
        if q:
            c = [q.constants.get("%s[t-%d]" % (name, k), 0.0) for k in (1, 2)]
            if len(xs) == 2 and xs == (1, 2) and abs(c[1] + 1) < 1e-9 and abs(c[0]) < 2:
                q.formula += "   (a sine, period %.6g)" % (2 * pi / np.arccos(c[0] / 2))
            q.inputs = (); q.target = name; out.append(q); break
    return out
