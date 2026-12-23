"""The grid behind a set of values in its simplest exact form: what a calibration table or a header would say."""
import struct
from dataclasses import asdict, dataclass
from fractions import Fraction
from math import ceil, floor, isfinite, pi
from typing import Optional, Tuple

import numpy as np

from . import _core, _fit


def simplest(lo, hi):
    """the fraction with the smallest denominator in the closed interval [lo, hi] (exact arithmetic; Stern-Brocot by continued
    fractions)"""
    lo, hi = Fraction(lo), Fraction(hi)
    if lo > hi:
        raise ValueError("empty interval")
    if lo <= 0 <= hi:
        return Fraction(0)
    if hi < 0:
        return -simplest(-hi, -lo)
    k = floor(lo)
    if k == lo:
        return Fraction(k)
    if k + 1 <= hi:
        return Fraction(k + 1)
    return k + 1 / simplest(1 / (hi - k), 1 / (lo - k))


def _put(n):
    """a whole number of any sign in 7-bit groups"""
    z = n << 1 if n >= 0 else (-n << 1) - 1; o = bytearray()
    while z > 127:
        o.append(z & 127 | 128); z >>= 7
    o.append(z)
    return bytes(o)


def _take(b, at):
    z = k = 0
    while True:
        if at >= len(b) or k > 63:
            raise ValueError("mlcodec_auto: damaged grid")
        z |= (b[at] & 127) << k; k += 7; at += 1
        if b[at - 1] < 128:
            break
    n = z >> 1 if not z & 1 else -((z + 1) >> 1)
    if not -(1 << 62) <= n <= 1 << 62:
        raise ValueError("mlcodec_auto: damaged grid")
    return n, at


@dataclass(frozen=True)
class Grid:
    """value = dtype(reference + n * step): two separate float64 operations, then one rounding to dtype. No fused arithmetic, so
    every machine gives the same bits. first_n and last_n are what was seen, not a limit: other n are allowed everywhere."""
    dtype: str                                      # "float32" or "float64"
    step: float
    reference: float                                # belongs to n = 0
    first_n: int
    last_n: int
    exact: bool = True                              # the formula alone gave every value back bit for bit
    corrections: int = 0                            # how many distinct values it missed by a few float steps
    step_fraction: Optional[Tuple[int, int]] = None
    step_range: Optional[Tuple[float, float]] = None

    def __getitem__(self, name):
        if name not in self.__dataclass_fields__:
            raise KeyError(name)
        return getattr(self, name)

    def to_dict(self):
        return {k: list(v) if isinstance(v, tuple) else v for k, v in asdict(self).items()}

    def values(self, n):
        """whole numbers of any shape -> the values, dtype of the grid"""
        n = np.asarray(n)
        if n.dtype.kind not in "iu":
            raise TypeError("mlcodec_auto: n must be whole numbers, got %s" % n.dtype)
        with np.errstate(over="ignore", invalid="ignore"):
            x = np.multiply(n.astype(np.float64), self.step)
            return np.add(x, self.reference).astype(self.dtype)

    def index(self, values):
        """-> (n, on): n int64 in the shape of values; on is True where values(n) is that value bit for bit. n is 0 where on is
        False (off the grid, -0.0 where the grid gives 0.0, nan, infinity): keep those values yourself"""
        v = np.asarray(values)
        if v.dtype.newbyteorder("=") != np.dtype(self.dtype):
            raise TypeError("mlcodec_auto: this grid is %s, the values are %s" % (self.dtype, v.dtype))
        v = v.astype(self.dtype); u = v.view(np.uint32 if v.dtype == np.float32 else np.uint64) if v.ndim else v.reshape(1).view(np.uint32 if v.dtype == np.float32 else np.uint64).reshape(())
        with np.errstate(over="ignore", invalid="ignore"):
            q = np.rint((v.astype(np.float64) - self.reference) / self.step)
        q = np.where(np.abs(q) < 2.0 ** 53, q, 0.0).astype(np.int64)      # nan compares False
        n, on = np.zeros(v.shape, np.int64), np.zeros(v.shape, bool)
        for d in (0, -1, 1):                        # the division may round to a neighbour
            hit = ~on & (np.asarray(self.values(q + d)).reshape(v.shape).view(u.dtype) == u if v.ndim else np.asarray(self.values(q + d)).tobytes() == v.tobytes())
            n = np.where(hit, q + d, n); on = on | hit
            if on.all():
                break
        return n, on

    def to_bytes(self):
        """the formula and the range seen in 5 to about 30 bytes; step_fraction and step_range are not kept"""
        def num(x):
            return (0, b"") if x == 0 else (1, struct.pack("<f", x)) if abs(x) < 3e38 and struct.unpack("<f", struct.pack("<f", x))[0] == x else (2, struct.pack("<d", x))
        (a, s), (b, r) = num(self.step), num(self.reference)
        return bytes([0x40 | (self.dtype == "float64") | a << 1 | b << 3]) + s + r + _put(self.first_n) + _put(self.last_n) + _put(0 if self.exact else max(1, self.corrections))

    @classmethod
    def from_bytes(cls, blob):
        b = bytes(blob)
        if not b or b[0] & 0xE0 != 0x40:
            raise ValueError("mlcodec_auto: not a grid")
        at = 1; x = []
        for k in (b[0] >> 1 & 3, b[0] >> 3 & 3):
            w = (0, 4, 8, 99)[k]
            if at + w > len(b):
                raise ValueError("mlcodec_auto: damaged grid")
            x.append(struct.unpack("<f" if w == 4 else "<d", b[at:at + w])[0] if w else 0.0); at += w
        first, at = _take(b, at); last, at = _take(b, at); miss, at = _take(b, at)
        if at != len(b) or not all(map(isfinite, x)) or x[0] <= 0 or first > last or miss < 0:
            raise ValueError("mlcodec_auto: damaged grid")
        return cls("float64" if b[0] & 1 else "float32", x[0], x[1], first, last, miss == 0, miss)


def _same(v, ref, step, n):
    return np.array_equal((ref + n * step).astype(np.float32).view(np.uint32), v.view(np.uint32))


def _references(v, n, step):
    """float32: the closed interval of references that fit this step, or None"""
    L, U = _fit.intervals(v)
    lo, hi = float((L - n * step).max()), float((U - n * step).min())
    return (lo, hi) if lo <= hi else None


def _steps(lo, hi):
    """the steps worth trying in [lo, hi] -> [(chance, step, fraction or None)], the least likely to be there by chance first.
    About 0.3 q^2 fractions with a denominator up to q lie in a unit of length; float32 numbers lie one spacing apart. So a range
    that holds 5/68 says more than one that holds a float32 number, and a float32 number more than 1097/715823"""
    out = {}
    # the ends of the range carry rounding of their own: a number right at an end may fail the bit check, one inside does not
    for cut in (0.0, 1e-3, 1e-2, 0.1):
        w = (hi - lo) * cut
        if lo + w > hi - w:
            break
        p = simplest(lo + w, hi - w)
        if p > 0:
            out.setdefault(float(p), (0.304 * p.denominator ** 2 * (hi - lo), float(p), (p.numerator, p.denominator)))
        p = simplest((lo + w) / pi, (hi - w) / pi)               # angles: pi p/q. The 10: rarer than a plain fraction
        if p > 0:
            s = p.numerator * pi / p.denominator
            out.setdefault(s, (3.04 * p.denominator ** 2 * (hi - lo) / pi, s, None))
    f = np.float32((lo + hi) / 2)
    if lo <= float(f) <= hi:
        out.setdefault(float(f), ((hi - lo) / float(np.spacing(f)), float(f), None))
    return sorted(out.values(), key=lambda t: t[0])


def _from_zero(v, n, ref, lo, hi):
    """float32: the same grid counted from 0 -> (n, lo, hi) with the narrower range of steps, or None when 0 is not on it"""
    k = sorted((ref / lo, ref / hi))
    if k[1] - k[0] > 64:
        return None
    L, U = _fit.intervals(v)
    for s in sorted(range(floor(k[0]), ceil(k[1]) + 1), key=lambda j: abs(j - (k[0] + k[1]) / 2)):
        m = n + s; z = m == 0
        if (v[z] != 0).any() or z.all():
            continue
        a, b = L[~z] / m[~z], U[~z] / m[~z]
        a, b = float(np.minimum(a, b).max()), float(np.maximum(a, b).min())
        if 0 < a <= b:
            return m, a, b
    return None


def _tidy(v, n, step, ref):
    """float64: the fitted step and reference, or shorter numbers next to them when those miss fewer values -> (step, ref, misses)"""
    tol = 8 * float(np.spacing(np.abs(v).max())); far = max(1, int(np.abs(n).max()))
    def near(x, tol):
        c = [x] + [float("%.*g" % (d, x)) for d in range(1, 17)] + [float(np.float32(x))]
        return [y for y in dict.fromkeys(c) if abs(y - x) <= tol]
    best = None
    for s in near(step, tol / far):
        for q in near(ref, tol) if ref else [0.0]:
            m = int(np.count_nonzero(q + n * s != v))
            if s > 0 and (best is None or m < best[2]):
                best = s, q, m
    return best


def find(values):
    """values: float32 or float64, any shape; repeats do not matter. -> None, or a Grid:

    dtype, step, reference   value = dtype(reference + n * step), computed in float64; reference belongs to n = 0
    first_n, last_n     the range of n over these values (first_n is 0 unless the reference is 0)
    exact               True: the formula alone gives every value back bit for bit
    corrections         how many distinct values it misses by a few float steps (0 when exact)
    step_fraction       (p, q) when the step returned is a fraction, float32 only; else None
    step_range          the smallest and largest step that fit, float32 only; else None

    Many steps rebuild the same values. Returned is the one least likely to be in the range by chance: a simple fraction, a
    simple multiple of pi, or a step that is itself a float32 number, such as float32(pi) / 2048. A grid through 0 comes first. That is a guess, not a proof: values from a wider range may
    still tell another step."""
    v = np.asarray(values)
    if v.dtype.newbyteorder("=") not in (np.float32, np.float64):
        raise TypeError("mlcodec_auto handles float32 and float64; got %s" % v.dtype)
    v = np.unique(v.astype(v.dtype.newbyteorder("=")).ravel())
    v = v[np.isfinite(v)] + v.dtype.type(0)                     # -0.0 becomes 0.0: one value
    r = _core._refit(v, _core.detect(v))
    with np.errstate(over="ignore"):
        w = v.astype(np.float32)
    if r is None or abs(float(r["step"])) <= 1.001 * float(np.spacing(np.abs(w if np.array_equal(w, v) else v).max())):
        return None                                             # (no wider than the type's own spacing: any values lie on that)
    n = r["n"].ravel().astype(np.int64)
    corr = r["corr"][n - r["nmin"]] if r["levels"] else r["corr"]
    miss = int(np.count_nonzero(corr)); rng = r.get("step_range")
    out = dict(dtype=v.dtype.name, step=float(r["step"]), reference=0.0 if r["form"] else float(r["ref"]), first_n=int(n.min()), last_n=int(n.max()),
               exact=not miss, corrections=miss)
    if rng is None:
        if v.dtype == np.float64:
            s, q, m = _tidy(v, n, out["step"], out["reference"])
            out.update(step=s, reference=q, exact=not m, corrections=m)
        return Grid(**out)
    lo, hi = float(rng[0]), float(rng[1]); free = not r["form"]
    z = _from_zero(v, n, out["reference"], lo, hi) if free else None
    if z is not None and any(_same(v, 0.0, s, z[0]) for _, s, _ in _steps(*z[1:])):     # on the grid through 0: one unknown less
        n, lo, hi = z; free = False
        out.update(reference=0.0, first_n=int(n.min()), last_n=int(n.max()))
    out["step_range"] = (lo, hi)
    for _, s, frac in _steps(lo, hi):
        ref = 0.0
        if free:
            q = _references(v, n, s)
            if q is None:
                continue
            ref = float(simplest(*q))
            if not _same(v, ref, s, n):
                ref = (q[0] + q[1]) / 2
        if _same(v, ref, s, n):
            return Grid(**dict(out, step=s, reference=ref, exact=True, corrections=0, step_fraction=frac))
    return Grid(**out)
