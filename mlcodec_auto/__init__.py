"""Finds exact formulas between the columns of a numeric table, and the grid behind float numbers.

    import mlcodec_auto as ma
    for law in ma.laws(table): print(law)   # table: a dict of columns, a DataFrame or a 2-D array
    blob, info = ma.compress(a)        # a: float32 / float64, any shape; the last axis is time or x
    b = ma.decompress(blob)            # same dtype, shape and bytes as a
    info = ma.analyze(a)               # the description alone, nothing coded
    info = ma.describe(blob)           # the description from the bytes, without decoding
    grid = ma.find(values)             # step and reference in their simplest exact form

The interface is in docs/API.md; the engine is `_core`.
Copyright (c) 2026 Sofia Budman. PolyForm Noncommercial 1.0.0; any commercial use needs a written licence (LICENSE.md).
"""
from dataclasses import asdict, dataclass
from math import gcd, pi
from typing import List, Optional, Tuple

import numpy as np

from . import _core
from ._find import Grid, find
from ._laws import Law, laws, series_laws

__version__ = "0.5.0.dev0"
__all__ = ["compress", "decompress", "analyze", "describe", "find", "Grid", "laws", "series_laws", "Law", "Structure"]


@dataclass
class Structure:
    """What was found in an array. A field that does not apply, or is not known from the source, is None."""
    kind: Optional[str] = None                 # "decimal", "scale", "affine", "digits", "mixed", "levels", "none"; None: the slices differ
    step: Optional[float] = None
    reference: Optional[float] = None
    step_fraction: Optional[Tuple[int, int]] = None    # decimal only: step = g / M
    unit: Optional[str] = None                 # a readable guess for the step
    rounding: Optional[str] = None             # "f64->f32" or "f64"
    corrections: Optional[int] = None          # values that need a stored correction
    exceptions: Optional[int] = None           # values off the grid, stored whole
    step_range: Optional[Tuple[float, float]] = None
    n_min: Optional[int] = None
    n_max: Optional[int] = None
    digits: Optional[int] = None               # "digits" only: significant digits of every value
    factor: Optional[float] = None             # "digits" only: 1.0, or what the printed number was multiplied by
    bits_per_value: Optional[float] = None
    bits_plain: Optional[float] = None
    stored: Optional[bool] = None              # the blob is written with this structure; False: found, but the plain form was no larger
    parts: Optional[List["Structure"]] = None  # one per slice when an axis was given

    def to_dict(self):
        """every field as plain Python, JSON-ready"""
        d = asdict(self)
        for k in ("step_fraction", "step_range"):
            if d[k] is not None:
                d[k] = list(d[k])
        if self.parts is not None:
            d["parts"] = [p.to_dict() for p in self.parts]
        return d


_DECIMAL_N = sorted({m * 10 ** k for m in (1, 2, 4, 5) for k in range(10)})


def _units():
    """(name, value), in the order of preference"""
    for k in range(61):
        yield ("1" if k == 0 else "1/%d" % 10 ** k if k <= 9 else "10^-%d" % k), 10.0 ** -k
    for n in _DECIMAL_N:
        yield "1/%d" % n, 1.0 / n
    for k in range(1, 61):
        yield "2^-%d" % k, 2.0 ** -k
    yield "pi", pi
    for k in range(61):
        yield "2*pi/%s" % (2 ** k if k <= 16 else "2^%d" % k), 2 * pi / 2.0 ** k
    for k in range(61):
        yield "pi/180" + ("" if k == 0 else "/%d" % 10 ** k if k <= 9 else "/10^%d" % k), pi / 180 / 10.0 ** k


_UNITS = list(_units())


def _unit(step, dtype, fraction):
    if step is None:
        return None
    tol = 1e-6 if dtype.itemsize == 4 else 1e-9
    for name, value in _UNITS:
        if abs(step - value) < tol * value:
            return name
    if fraction is not None:
        g, M = fraction
        d = gcd(g, M)
        return "%d/%d" % (g // d, M // d) if M // d > 1 else "%d" % (g // d)
    return None


def _size(shape):
    size = 1
    for s in shape:
        size *= int(s)
    return size


def _own_spacing(dtype, step, top):
    """a step no wider than the distance between neighbouring floats at the largest value: every array of this type and range lies
    on such a grid, so it says nothing about the data"""
    with np.errstate(all="ignore"):
        return step is not None and abs(step) <= 1.001 * float(np.spacing(np.abs(np.asarray(top, dtype.newbyteorder("=")))))


def _one(d):
    """a description of `_core` -> Structure"""
    dtype = d["dtype"]
    body = d["body"]
    s = Structure(exceptions=int(d["exceptions"]))
    s.kind = {"plain": "none", "grid": "decimal", "ranks": "levels", "digits": "digits", "mixed": "mixed"}.get(body) or ("scale" if d["form"] or d["ref"] == 0 else "affine")   # 0 + n * step is n * step
    s.n_min, s.n_max = d["n_min"], d["n_max"]
    if body == "digits":
        s.digits, s.factor = d["digits"], d["factor"]
        s.corrections = None if d["mask"] is None else int(np.count_nonzero(d["mask"]))
    if body in ("grid", "rule"):
        s.step, s.reference = float(d["step"]), float(d["ref"])
        s.step_fraction = d["frac"]
        s.unit = _unit(s.step, dtype, s.step_fraction)
        s.corrections = int(np.count_nonzero(d["mask"]))
        if dtype.itemsize == 8 and not d.get("narrow"):
            s.rounding = "f64"
        elif s.corrections == 0:
            s.rounding = "f64->f32"
    s.step_range = d.get("step_range")
    if body in ("grid", "rule") and _own_spacing(np.dtype(np.float32) if d.get("narrow") else dtype, s.step, max(abs(s.reference + n * s.step) for n in (s.n_min, s.n_max))):
        s = Structure(kind="none", exceptions=s.exceptions)    # the blob may use it all the same: it saves a few bits
    s.stored = s.kind != "none"
    return s


def _common(values):
    return values[0] if values and all(v == values[0] for v in values) else None


def _whole(parts):
    """the description of an array coded slice by slice: what all slices share, sums and ranges of the rest"""
    s = Structure(parts=parts)
    for f in ("kind", "step", "reference", "step_fraction", "unit", "rounding", "stored", "digits", "factor"):
        setattr(s, f, _common([getattr(p, f) for p in parts]))
    for f, op in (("corrections", sum), ("exceptions", sum), ("n_min", min), ("n_max", max)):
        values = [getattr(p, f) for p in parts]
        if values and all(v is not None for v in values):
            setattr(s, f, op(values))
    return s


def _from_blob(blob, report=None):
    """the Structure of a blob; report: what the encoder said (a list of them for a set), when known"""
    def known(s, r, size):
        if r is not None and size:
            s.bits_plain = 8.0 * r["plain"] / size
            if s.kind in ("affine", "scale"):
                s.step_range = r.get("step_range")
            q = r.get("line")
            if s.kind == "levels" and q and not _own_spacing(d["dtype"], q["step"], r["top"]):      # ranks were shorter, but the values do lie on a grid
                s.step, s.reference, s.step_fraction, s.step_range = float(q["step"]), float(q["ref"]), q["frac"], r.get("step_range")
                s.unit = _unit(s.step, d["dtype"], s.step_fraction)
        return s
    d = _core.inspect(blob)
    if "parts" not in d:
        s = _one(d)
        size = _size(d["shape"])
        if size:
            s.bits_per_value = 8.0 * len(blob) / size
        return known(s, report, size)
    size = _size(d["shape"])
    each = size // d["shape"][d["axis"]] if d["shape"][d["axis"]] else 0
    parts = []
    for i, (q, length) in enumerate(d["parts"]):
        p = _one(q)
        if each:
            p.bits_per_value = 8.0 * length / each
        parts.append(known(p, None if report is None else report[i], each))
    s = _whole(parts)
    if size:
        s.bits_per_value = 8.0 * len(blob) / size
        s.bits_plain = None if report is None else 8.0 * sum(r["plain"] for r in report) / size
    return s


def _found(a, s, effort, report):
    """the blob holds the plain form: still say what the search found, marked as not stored"""
    if s.kind != "none" or a.size == 0 or not report.get("found"):
        return s
    f = _one(_core.find_structure(a, effort=effort))
    f.stored, f.bits_per_value, f.bits_plain = False, s.bits_per_value, s.bits_plain
    return f


def _rebuilds(blob, a, threads):
    try:
        back = _core.decode(blob, threads)
    except ValueError:
        return False
    return back.dtype == a.dtype and back.shape == a.shape and back.tobytes() == a.tobytes()


def compress(a, axis=None, effort=1, threads=None, hint=None):
    """float32 / float64 array -> (blob, Structure).

    axis: give every slice along this axis its own structure (info.parts). effort: 0, 1 or 2. threads: with axis, the
    slices run in parallel. hint: reserved, without effect in this version.
    """
    if effort not in (0, 1, 2):
        raise ValueError("effort is 0, 1 or 2")
    a = np.asarray(a)
    if axis is None:
        blob, report = _core.encode_best(a, threads, effort=effort)
    else:
        report = []
        blob = _core.encode_each(a, threads, effort=effort, axis=axis, reports=report)
    if not _rebuilds(blob, a, threads):
        import warnings
        warnings.warn("mlcodec_auto: the form chosen did not rebuild the input, the plain form is used; please report this array")
        if axis is None:
            blob, report = _core.encode_best(a, threads, effort=0, forms=())
        else:
            report = []
            blob = _core.encode_each(a, threads, effort=0, forms=(), axis=axis, reports=report)
        if not _rebuilds(blob, a, threads):
            raise RuntimeError("mlcodec_auto: the coded bytes do not rebuild the input; nothing was returned")
    info = _from_blob(blob, report)
    if axis is None:
        return blob, _found(a, info, effort, report)
    if any(p.kind == "none" for p in info.parts):
        v = np.moveaxis(a, axis, 0)
        w = _whole([_found(v[i], p, effort, report[i]) for i, p in enumerate(info.parts)])
        w.bits_per_value, w.bits_plain = info.bits_per_value, info.bits_plain
        info = w
    return blob, info


def _claims(blob):
    """the bytes of the array that the header of a blob promises"""
    b = memoryview(blob)
    if len(b) >= 11 and bytes(b[:8]) in (_core.MAGIC, _core.SET_MAGIC) and len(b) >= 11 + 8 * b[10]:
        return _size(int.from_bytes(b[11 + 8 * i:19 + 8 * i], "little") for i in range(b[10])) * (8 if b[9] in (2, 4) else 4)
    raise ValueError("not an mlcodec_auto stream")


def decompress(blob, threads=None, max_bytes=None):
    """bytes from compress() -> the array: same dtype, shape and bytes. Damaged bytes raise ValueError.

    max_bytes: refuse a blob whose header claims a larger array than this, before any memory is taken. Set it for blobs from
    outside: a few bytes may rightly stand for a very long constant array, so there is no limit by default."""
    if max_bytes is not None and _claims(blob) > max_bytes:
        raise ValueError("the blob claims an array of more than max_bytes")
    return _core.decode(blob, threads)


def describe(blob):
    """the Structure read from the bytes, without rebuilding the array (bits_plain is not stored, so it is None).

    The checksum covers the rebuilt values, so it is not checked here: only decompress() proves a blob is intact."""
    return _from_blob(blob)


def _search(a, effort):
    s = _one(_core.find_structure(a, effort=effort))
    s.stored = None
    return s


def analyze(a, axis=None, effort=1):
    """the Structure the search finds, nothing coded (stored, bits_per_value and bits_plain are None). compress() may
    still choose another form when that one is smaller."""
    if effort not in (0, 1, 2):
        raise ValueError("effort is 0, 1 or 2")
    a = np.asarray(a)
    if axis is None:
        return _search(a, effort)
    if a.ndim < 2 or not -a.ndim <= axis < a.ndim:
        raise ValueError("axis needs an array of two or more dimensions and must be one of them")
    v = np.moveaxis(a, axis, 0)
    if v.dtype.newbyteorder("=") not in (np.float32, np.float64):
        raise TypeError("mlcodec_auto handles float32 and float64; got %s" % v.dtype)
    return _whole([_search(v[i], effort) for i in range(v.shape[0])])
