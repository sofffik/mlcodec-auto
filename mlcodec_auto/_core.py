"""The engine of mlcodec_auto: float data that is really whole numbers. The rule is found from the values alone, and only
the whole numbers are kept. The public calls are in `mlcodec_auto/__init__.py`.

Every value is taken as `reference + n * step` for a whole n, plus at most a few float steps of rounding.

How the step is found (each of these three was a failure first):
  * from the smallest gaps between sorted distinct values, ignoring gaps below 1e-12 (float64) or 1e-9 (float32) of
    the largest value - those are float noise, not steps - then by least squares over every gap that is a small multiple of the first guess. A
    one-shot fit is not enough: on `sao` the first estimate is 4.6e-8 off, far too coarse for n up to 8.6e7.
  * anchored at the MEDIAN value and refined outward, doubling the reach. Anchoring at the minimum fails whenever the
    data has a sparse tail.
  * the rounding correction kept as ONE value per level when the data has levels (a packed weather field: every pixel
    on a level holds the same float), and per value otherwise. Near zero a float step is tiny, so a per-pixel
    correction would cost more than the whole numbers.

The search and the rebuild run in C (library fdlr, `src_c/fdlr.c`) when it is built, and in numpy otherwise; the numpy
code below is the reference the C code is tested against (same whole numbers, same bytes back).

Three rule forms are tried, the cheapest that rebuilds the input bit for bit is kept:
  * the decimal grid   value = T(n * g / M), M a power of ten times 1, 2 or 4: exact, no correction (`grid`)
  * offset             value = T(ref + n * step), n >= 0: data that is genuinely shifted (a packed weather field)
  * plain              value = T(n * step), n of either sign: data that was COMPUTED as a whole number times a unit (a
                       catalogue angle). It has its own step, fitted through the origin and then moved by up to 16
                       float steps to the neighbour that leaves the smallest corrections.
  * ranks              no rule at all: each value as its place among the distinct values, plus their ordered list
                       (`ranks`). Shorter than the rule whenever many of the rule's levels never occur, and the only
                       form that takes nan, infinities and levels that are not evenly spaced.

Beyond one array: `encode_each` codes every slice along one axis with its own rule, on parallel threads.

What it does NOT do: it does not split a stream into rows, and it never returns a rule it has not verified by
rebuilding the whole input bit for bit.
Copyright (c) 2026 Sofia Budman. PolyForm Noncommercial 1.0.0; any commercial use needs a written licence (LICENSE.md).
"""
import os
import struct
from concurrent.futures import ThreadPoolExecutor
import numpy as np

from . import _digits, _fdlr, _fit, _ints as ints, _mixed

MAGIC = b"MCARULE1"
SET_MAGIC = b"MCARSET1"
VERSION = 6                                    # 2: the integer coder (stream code 201) may carry the whole numbers
                                               # 3: the stream ends with a CRC-32 of the original bytes, checked on decode
                                               # 4: the plain form with whole numbers of either sign and a level table
                                               #    that starts at the smallest of them; the decimal grid (body code 2);
                                               #    ranks in a value-ordered dictionary (body code 3); a list of
                                               #    exceptions before the body of the rest (body code 4)
                                               # 5: float64 values that are all float32 (body code 5); the plain form
                                               #    without its common zero low bits (6); whole numbers in two scales;
                                               #    exceptions left out (7); float-domain prediction (8); values in the
                                               #    other byte order (9); signs apart from magnitudes (10);
                                               #    distance to the last equal value, and the new values (11)
                                               # 6: nearly float32 values (12); a fixed number of significant digits
                                               #    (13); whole numbers that come back, or against a far lag;
                                               #    a precision of its own for every value (14)
_DT = {"float32": 1, "float64": 2}
_DTN = {v: k for k, v in _DT.items()}
_BIG = 2                                       # added to the dtype code in a header: the array was big-endian
NOISE = None                                   # gaps below this share of the largest value are float noise, not steps:
NOISE32, NOISE64 = 1e-9, 1e-12                 # the default by type (a float32 has no gap below 6e-8 of its value anyway;
                                               # a float64 computed in a few operations is within 1e-15 of its grid)
MAX_BITS = 40                                  # a rule whose whole numbers need more than this is not worth it


def _ordi(x):
    """floats as sign-magnitude integers, so that a one-step difference is a difference of 1 (in C when it is built)"""
    if x.dtype in (np.float64, np.float32) and _fdlr.available():
        return _fdlr.ordi(x)
    return _ordi_py(x)


def _ordi_py(x):
    w = 8 if x.dtype == np.float64 else 4
    v = np.ascontiguousarray(x).view(np.int64 if w == 8 else np.int32).astype(np.int64)
    top = np.int64(0x7FFFFFFFFFFFFFFF if w == 8 else 0x7FFFFFFF)
    return np.where(v < 0, -(v & top) - 1, v)


def _unordi(o, dtype):
    if np.dtype(dtype) in (np.float64, np.float32) and _fdlr.available():
        return _fdlr.unordi(o, dtype)
    return _unordi_py(o, dtype)


def _unordi_py(o, dtype):
    w = 8 if np.dtype(dtype) == np.float64 else 4
    if w == 8:
        u = np.where(o < 0, ((-(o + 1)) | np.uint64(1 << 63).astype(np.int64)) , o)
        return u.astype(np.int64).view(np.float64)
    u = np.where(o < 0, ((-(o + 1)) | 0x80000000) - (1 << 32), o)
    return u.astype(np.int32).view(np.float32)


def _noise(v, noise):
    return float(noise) if noise is not None else (NOISE64 if v.dtype == np.float64 else NOISE32)


def _polish(v, n, s0):
    """the neighbour of s0 (up to 16 float steps either way) that leaves the smallest corrections on up to 4096 values"""
    idx = np.arange(0, v.size, max(1, v.size // 4096)); vo = _ordi(v[idx]); nf = n[idx].astype(np.float64)
    sb = int(np.float64(s0).view(np.int64)); best = None
    for t in range(33):
        j = (t + 1) // 2 * (1 if t & 1 else -1)            # 0, 1, -1, 2, -2, ...
        s = float(np.int64(sb + j).view(np.float64))
        score = float(np.abs(vo - _ordi((nf * s).astype(v.dtype))).astype(np.float64).sum())
        if best is None or score < best[0]:
            best = (score, s)
        if score == 0:
            break
    return best[1]


def _native(a):
    """(the array in the machine's byte order, _BIG if it was big-endian and 0 otherwise)"""
    if a.dtype.byteorder == ">":
        return a.byteswap().view(a.dtype.newbyteorder("=")), _BIG
    return a, 0


def detect_py(a, noise=NOISE, max_bits=MAX_BITS):
    """The numpy reference of the step search (the C library does the same and is tested against it).

    -> dict(ref, step, form, nmin, n, corr, levels) or None. form 0: a == dtype(ref + n*step) + corr float steps, n >= 0.
    form 1: a == dtype(n*step) + corr, n of either sign. corr is one value per position, or with `levels` a table indexed
    by n - nmin. Verified before it is returned: the rule rebuilds every value of `a` bit for bit."""
    v = np.ascontiguousarray(a)
    if v.dtype not in (np.float32, np.float64) or v.size < 16:
        return None
    noise = _noise(v, noise)
    x = v.astype(np.float64).ravel()
    if not np.isfinite(x).all():
        return None
    u = np.unique(x)
    if len(u) < 8:                             # too few distinct values to find a step from their gaps
        return None
    g = np.diff(u)
    big = max(float(np.abs(u).max()), 1e-300)
    gs = np.sort(g[g > noise * big])
    if len(gs) < 4:
        return None
    anchor = float(u[len(u) // 2])             # the dense middle, not the minimum
    y = x - anchor
    ay = np.abs(y)
    # Candidates for the step: the median of the smallest gaps over 1..4 (robust where float32 rounding leaves each gap
    # a little off), then - for a table that is sparse on its grid - each of the 12 smallest distinct gaps over 1..8,
    # kept only if nine tenths of the 50 smallest gaps are whole multiples of it.
    g50 = gs[:50]
    cands = [float(np.median(g50)) / k for k in (1, 2, 3, 4)]
    for q in np.unique(g50)[:12]:
        cands += [float(q) / k for k in range(1, 9)]
    for ci, st in enumerate(cands):
        if not st > 0:
            continue
        if ci >= 4:
            f = g50 / st
            q = np.rint(f)
            if 10 * int(((q >= 1) & (np.abs(f - q) < 0.2)).sum()) < 9 * len(g50):
                continue
        kk = np.rint(g / st)
        for lim in (16, 256, 4096):                # small multiples: up to 16 steps; wider only when too few are
            use = (kk >= 1) & (kk <= lim)
            if use.sum() >= 4:
                break
        if use.sum() < 4:
            continue
        st = float(g[use] @ kk[use] / (kk[use] @ kk[use]))
        if not st > 0:
            continue
        m, ok = 64.0, True
        while True:                            # refine on the small values first, then ever further out
            sel = ay <= st * m
            n = np.rint(y[sel] / st)
            if 10 * int((np.abs(y[sel] / st - n) > 0.25).sum()) > n.size:   # a tenth of the reach off the grid: no grid
                ok = False
                break
            if (n != 0).any():
                st = float(y[sel] @ n / (n @ n))
            if sel.all():
                break
            m *= 2
            if m > 2.0 ** 40 or not st > 0:
                ok = False
                break
        if not ok or not st > 0:
            continue
        n = np.rint(y / st)
        if not np.abs(y / st - n).max() <= 0.25:   # not a grid
            continue
        nb, xb = float(n.mean()), float(x.mean())  # joint refit of step and reference
        sqq = float((n - nb) @ (n - nb))
        if not sqq > 0:
            continue
        s2 = float((n - nb) @ (x - xb) / sqq)
        r2 = xb - s2 * nb
        if not s2 > 0:
            continue
        n = np.rint((x - r2) / s2)
        forms = []
        if int(n.max() - n.min()).bit_length() <= max_bits:
            forms.append((0, float(r2 + n.min() * s2), float(s2), (n - n.min()).astype(np.int64), 0))
        # The plain form fits data that was COMPUTED as a whole number times a unit (a star catalogue angle), where
        # fl(n*s) is the stored value to a few float steps while fl(R + n*s) is a few hundred thousand away - at float64
        # a fitted reference is never accurate enough. It needs its own step, fitted through the origin (the step of the
        # offset fit left corrections of up to 594 float steps on the catalogue's declinations, its own leaves 20), and
        # whole numbers of either sign (declinations and proper motions are signed).
        n0 = np.rint(x / s2)
        if np.abs(x / s2 - n0).max() < 0.25 and int(np.abs(n0).max()).bit_length() <= max_bits:
            s0, good = float(s2), True
            for _ in range(3):
                q = np.rint(x / s0)
                snn = float(q @ q)
                if not snn > 0:
                    good = False
                    break
                s0 = float(x @ q / snn)
                if not s0 > 0:
                    good = False
                    break
            if good:
                q = np.rint(x / s0)
                if np.abs(x / s0 - q).max() < 0.25 and int(np.abs(q).max()).bit_length() <= max_bits:
                    n1 = q.astype(np.int64)
                    forms.append((1, 0.0, _polish(v.ravel(), n1, s0), n1, int(n1.min())))
        out = None
        for (form, rr, ss, nn, nmin) in forms:
            pred = (nn * ss).astype(v.dtype) if form else (rr + nn * ss).astype(v.dtype)
            d = _ordi(v.ravel()) - _ordi(pred)
            cands = [(d, False)]
            rng = int(nn.max()) - nmin + 1
            if rng <= 4 * nn.size:                  # the correction is often a function of n alone: keep it per level
                tab = np.zeros(rng, np.int64)
                tab[nn - nmin] = d
                if (tab[nn - nmin] == d).all():
                    cands.insert(0, (tab, True))
            for corr, levels in cands:
                back = _unordi(_ordi(pred) + (corr[nn - nmin] if levels else corr), v.dtype)
                if not np.array_equal(back.view(np.uint8), v.ravel().view(np.uint8)):
                    continue                        # the rule does not rebuild the input: not a rule
                cost = (int(np.abs(corr).max()).bit_length() + 1) * corr.size
                if out is None or cost < out[0]:
                    out = (cost, {"ref": rr, "step": ss, "form": form, "nmin": nmin, "n": nn, "corr": corr, "levels": levels})
        if out is not None:
            return out[1]
    return None


def detect(a, noise=NOISE, max_bits=MAX_BITS):
    """-> dict(ref, step, form, nmin, n, corr, levels) for the rule behind `a`, or None (see detect_py for the fields).

    In C when the library is built, in numpy otherwise; either way the rule rebuilds every value of `a` bit for bit."""
    v = np.ascontiguousarray(a)
    if v.dtype not in (np.float32, np.float64) or v.size < 16:
        return None
    if _fdlr.available():
        return _fdlr.detect(v, _noise(v, noise), max_bits)
    return detect_py(v, noise, max_bits)


_GRID_M = (1, 2, 4, 5, 10, 20, 40, 100, 200, 1000, 2000, 10000, 20000, 100000, 200000, 1000000, 10000000, 100000000, 1000000000)


def grid_py(a):
    """the numpy reference of `grid`"""
    v = np.ascontiguousarray(a).ravel()
    x = v.astype(np.float64)
    if not v.size or not np.isfinite(x).all():
        return None
    for M in _GRID_M:
        n = np.rint(x * M)
        if np.abs(n).max() >= (2 ** 52 if v.dtype == np.float64 else 2 ** 22):   # the grid must be coarser than the float itself
            break
        n = n.astype(np.int64)                 # judged on the whole number: -0.0 rounds to 0 and is not on the grid
        if np.array_equal((n / M).astype(v.dtype).view(np.uint8), v.view(np.uint8)):
            base = int(n.min())
            n = n - base
            g = int(np.gcd.reduce(n[n != 0])) if (n != 0).any() else 1
            return n // g, M, g, base
    return None


def grid(a):
    """-> (m, M, g, base) with a == dtype((base + m * g) / M) bit for bit for a decimal M (1 .. 1e9, times 1, 2 or 4)
    and whole m >= 0, or None. A decimal grid needs no correction at all, which the step search cannot promise:
    fl(n * 0.01) is not fl(n / 100). base is the smallest whole number and g the common divisor of the rest: memory in
    4096-byte pages gives g = 4096; a decimal field with a decimal offset (-38.4 + k * 0.00119) gives M = 100000, g = 119."""
    v = np.ascontiguousarray(a)
    if v.dtype not in (np.float32, np.float64):
        return None
    return _fdlr.grid(v) if _fdlr.available() else grid_py(v)


def _grid_apply(n, M, g, base, dtype):
    if _fdlr.available():
        return _fdlr.grid_apply(n, M, g, base, dtype)
    return ((base + n.astype(np.int64) * g).astype(np.float64) / M).astype(dtype)


def _apply(n, ref, step, form, dtype, corr, levels, nmin):
    """the floats back from the whole numbers"""
    if _fdlr.available():
        return _fdlr.apply(n, ref, step, form, dtype, corr, levels, nmin)
    pred = (n.astype(np.float64) * step).astype(dtype) if form else (ref + n.astype(np.float64) * step).astype(dtype)
    if levels:
        k = n - nmin
        if k.size and (int(k.min()) < 0 or int(k.max()) >= corr.size):
            raise ValueError("rule stream: a whole number points outside the correction table")
        corr = corr[k]
    return _unordi(_ordi(pred) + corr, dtype)


MAX_DICT = 4                                   # ranks are tried while the distinct values are at most 1 / MAX_DICT of all
MAX_EXC = 0.03                                 # values off the grid are listed as exceptions while they are at most this share


def rank_py(a, maxdict):
    """the numpy reference of `ranks`"""
    v = np.ascontiguousarray(a).ravel()
    o = _ordi(v)
    u, inv = np.unique(o, return_inverse=True)
    if u.size > maxdict:
        return None
    return inv.astype(np.uint32), _unordi(u, v.dtype)


def ranks(a, maxdict=None):
    """-> (r, d): a.ravel() == d[r] bit for bit, d the distinct values of `a` in order, or None when there are more
    than `maxdict` of them (default: a quarter of the values).

    A field that holds few distinct values is coded better as ranks than as the whole numbers of its rule: levels that
    never occur take no room, so neighbours differ by less (four real ERA5 surface fields: 0.2 to 11.7 % smaller than
    the rule). Image coding knows this as histogram packing. It works on bit patterns: nan, infinities and -0.0 are
    values like any other, and no rule has to exist."""
    v = np.ascontiguousarray(a)
    if v.dtype not in (np.float32, np.float64) or not v.size:
        return None
    md = v.size // MAX_DICT if maxdict is None else int(maxdict)
    if md < 1:
        return None
    return _fdlr.rank(v, md) if _fdlr.available() else rank_py(v, md)


def _unrank(rk, dic):
    if _fdlr.available():
        return _fdlr.unrank(rk, dic)
    if rk.size and (int(rk.min()) < 0 or int(rk.max()) >= dic.size):
        raise ValueError("rule stream: a rank points outside the dictionary")
    return dic[rk]


def median_residual(n2):
    """whole numbers on a 2-D grid -> their residuals under the median predictor (LOCO-I): left / above / left + above -
    above-left, whichever is the median. First row: the value to the left; first column: the value above. Every
    prediction uses values a decoder already has (the study's first version wrapped longitude and was not decodable)."""
    a = np.ascontiguousarray(n2, np.int64)
    if a.ndim != 2:
        raise ValueError("median_residual takes a 2-D array")
    if _fdlr.available():
        return _fdlr.med_fwd(a)
    r = np.empty_like(a)
    if a.size:
        r[0, 0] = a[0, 0]; r[0, 1:] = a[0, 1:] - a[0, :-1]; r[1:, 0] = a[1:, 0] - a[:-1, 0]
        L, U, C = a[1:, :-1], a[:-1, 1:], a[:-1, :-1]
        r[1:, 1:] = a[1:, 1:] - np.where(C >= np.maximum(L, U), np.minimum(L, U), np.where(C <= np.minimum(L, U), np.maximum(L, U), L + U - C))
    return r


def median_restore(r2):
    """the inverse of median_residual"""
    r = np.ascontiguousarray(r2, np.int64)
    if r.ndim != 2:
        raise ValueError("median_restore takes a 2-D array")
    if _fdlr.available():
        return _fdlr.med_inv(r)
    a = np.empty_like(r)
    if r.size:
        a[0] = np.cumsum(r[0])
        for i in range(1, a.shape[0]):
            up = a[i - 1]; row = a[i]; row[0] = r[i, 0] + up[0]
            for j in range(1, a.shape[1]):
                L, U, C = int(row[j - 1]), int(up[j]), int(up[j - 1])
                row[j] = r[i, j] + (min(L, U) if C >= max(L, U) else max(L, U) if C <= min(L, U) else L + U - C)
    return a


def _zig(a):
    """signed -> unsigned, small values first. In uint64: an ordinary int64 shift overflows for anything above 2^62,
    and a zigzag that comes out negative made the width below look like one bit, which packed the stream away. The
    packer is verified before it is used (_code) because that defect was silent."""
    v = np.ascontiguousarray(a, np.int64)
    return (v.astype(np.uint64) << np.uint64(1)) ^ (v >> np.int64(63)).astype(np.uint64)


def _unzig(z):
    z = np.ascontiguousarray(z, np.uint64)
    return (z >> np.uint64(1)).astype(np.int64) ^ -((z & np.uint64(1)).astype(np.int64))


def _pack(z, bits):
    """whole numbers 0..2^bits-1 packed into exactly `bits` bits each, in chunks so nothing large is held"""
    sh = np.arange(bits - 1, -1, -1, dtype=np.uint64)
    out = []
    step = 1 << 20
    for i in range(0, z.size, step):
        c = np.ascontiguousarray(z[i:i + step], np.uint64)
        m = ((c[:, None] >> sh[None, :]) & np.uint64(1)).astype(np.uint8)
        out.append(np.packbits(m.ravel()).tobytes())
    return b"".join(out)


def _unpack(blob, n, bits):
    z = np.empty(n, np.uint64)
    sh = np.arange(bits - 1, -1, -1, dtype=np.uint64)
    step = 1 << 20
    p = 0
    for i in range(0, n, step):
        m = min(step, n - i)
        nb = (m * bits + 7) // 8
        if p + nb > len(blob):
            raise ValueError("rule stream: the packed whole numbers are shorter than the array")
        b = np.unpackbits(np.frombuffer(blob, np.uint8, nb, p))[:m * bits].reshape(m, bits).astype(np.uint64)
        z[i:i + m] = (b << sh[None, :]).sum(axis=1, dtype=np.uint64)
        p += nb
    return z


BLK = 256


def _pack_blk(z, blk=BLK):
    """every block of `blk` values packed at its OWN width: one byte of width a block, then that block's bits.

    A gridded field recovered to whole numbers is smooth, so its differences are small nearly everywhere and large in
    a few places (a coastline, a storm). One width for the whole stream pays the worst case everywhere: measured on
    real ERA5 sea-level pressure, 17.0 bits a value where the archive itself spends 16.7. Per block the overhead is
    0.03 bits a value and the worst case is paid only where it happens."""
    nb = -(-z.size // blk)
    w = np.zeros(nb, np.uint8)
    pay = []
    for i in range(nb):
        c = z[i * blk:(i + 1) * blk]
        bits = max(1, int(c.max(initial=0)).bit_length())
        w[i] = bits
        pay.append(_pack(c, bits))
    return w.tobytes() + b"".join(pay)


def _unpack_blk(blob, n, blk=BLK):
    nb = -(-n // blk)
    if len(blob) < nb:
        raise ValueError("rule stream: the block widths are missing")
    w = np.frombuffer(blob, np.uint8, nb)
    z = np.empty(n, np.uint64)
    p = nb
    for i in range(nb):
        m = min(blk, n - i * blk)
        bits = int(w[i])
        if not 1 <= bits <= 64:
            raise ValueError("rule stream: block width %d" % bits)
        nby = (m * bits + 7) // 8
        if p + nby > len(blob):
            raise ValueError("rule stream: a packed block runs past the end")
        z[i * blk:i * blk + m] = _unpack(blob[p:p + nby], m, bits)
        p += nby
    return z


def _code(a, threads, stride=0, effort=1):
    """an integer stream, whichever is smallest: the values zigzagged and packed at one width (stream code 128 + bits),
    packed at a width per block of 256 (200), or the integer coder (201, `_ints`, `src_c/fdli.c`, own predictors /
    tokens / contexts)."""
    # With the integer coder built, a stream of more than 4096 values goes to it alone. Measured on the catalogue, the
    # weather fields and the monitoring table: it was the shortest candidate for every such stream, and building the
    # others (bit packing in numpy above all) took 15-25 times its time. Short streams still try everything: there
    # the coder's header can lose to plain packing, and everything is cheap.
    if ints.available() and a.size and (effort < 1 or a.size > 4096):
        lo, hi = int(a.min()), int(a.max())
        nd = np.int32 if -2147483648 <= lo and hi <= 2147483647 else np.int64
        return 201, bytes([4 if nd is np.int32 else 8]) + ints.encode(a.astype(nd), stride=stride, threads=threads, copy=effort >= 2)
    z = _zig(a)
    bits = max(1, int(z.max(initial=0)).bit_length()) if a.size else 1
    cand = []
    exp = np.ascontiguousarray(a, np.int64)
    blob = _pack(z, bits)                           # one width for the stream
    if np.array_equal(_unzig(_unpack(blob, a.size, bits)), exp):
        cand.append((128 + bits, blob))
    if a.size > BLK:                                # a width per block
        blob = _pack_blk(z)
        if np.array_equal(_unzig(_unpack_blk(blob, a.size)), exp):
            cand.append((200, blob))
    if ints.available() and a.size:                 # the integer coder: its own predictors, tokens and contexts
        lo, hi = int(a.min()), int(a.max())
        nd = np.int32 if -2147483648 <= lo and hi <= 2147483647 else np.int64
        cand.append((201, bytes([4 if nd is np.int32 else 8]) + ints.encode(a.astype(nd), stride=stride, threads=threads)))
    return min(cand, key=lambda c: len(c[1]))


def _uncode(w, blob, n, threads):
    if w == 201:
        if not blob or blob[0] not in (4, 8): raise ValueError("rule stream: bad integer width")
        if not ints.available():
            raise ValueError("rule stream: written with the integer coder; decoding it needs the C library fdli (build_lib.py)")
        return ints.decode(blob[1:], np.int32 if blob[0] == 4 else np.int64, (n,), threads).astype(np.int64)
    if w == 200:
        return _unzig(_unpack_blk(blob, n))                       # a width per block of 256
    if 129 <= w <= 192:
        return _unzig(_unpack(blob, n, w - 128))                  # one width, 1..64
    raise ValueError("rule stream: unknown stream code %d" % w)


BLOCK_MIN = 1024
MAX_SCALES = 4                                 # how often whole numbers may be split into two scales


def _whole_dec(w, kind, blob, size, shape, threads, depth=0):
    """the whole numbers back from their stream: as they are (0), from differences (1), from block minima (2), from two
    scales, n = g * q + (r + c) mod g (3), where q and r are streams of whole numbers themselves, from the new values and how far
    back the others were last seen (4), or from differences to the value `lag` places before (5)"""
    if kind == 3:
        if len(blob) < 28 or depth >= MAX_SCALES:
            raise ValueError("rule stream: damaged scales")
        g, c, wq, kq, wr, kr, lq = struct.unpack("<QQBBBBQ", blob[:28])
        if not 2 <= g < 1 << 62 or c >= g or 28 + lq > len(blob):
            raise ValueError("rule stream: damaged scales")
        q = _whole_dec(wq, kq, bytes(blob[28:28 + lq]), size, shape, threads, depth + 1)
        r = _whole_dec(wr, kr, bytes(blob[28 + lq:]), size, shape, threads, depth + 1)
        r = r + np.int64(c)
        return q * np.int64(g) + np.where(r >= g, r - np.int64(g), r)
    if kind == 4:
        if len(blob) < 19 or depth:
            raise ValueError("rule stream: damaged recurrence")
        m, dw, wn, kn, dln = struct.unpack("<QBBBQ", blob[:19])
        if not 1 <= m <= size or 19 + dln > len(blob):
            raise ValueError("rule stream: damaged recurrence")
        if not _fdlr.available():
            raise ValueError("rule stream: written with a form that needs the C library fdlr (build_lib.py)")
        new = _whole_dec(wn, kn, bytes(blob[19 + dln:]), m, (m,), threads, 1)
        return _fdlr.recur_inv(_uncode(dw, bytes(blob[19:19 + dln]), size, threads), new)
    if kind == 5:
        if len(blob) < 8:
            raise ValueError("rule stream: truncated")
        lag, = struct.unpack("<Q", blob[:8])
        if not 1 <= lag < size:
            raise ValueError("rule stream: damaged lag")
        return _unlag(_uncode(w, bytes(blob[8:]), size, threads), lag)
    if kind == 2:
        if len(blob) < 13:
            raise ValueError("rule stream: truncated")
        blk, mw, mln = struct.unpack("<IBQ", blob[:13])
        if blk != BLOCK_MIN or 13 + mln > len(blob):
            raise ValueError("rule stream: damaged block minima")
        lo = np.cumsum(_uncode(mw, bytes(blob[13:13 + mln]), -(-size // blk), threads))
        r = _uncode(w, bytes(blob[13 + mln:]), size, threads)
        if _fdlr.available():
            return _fdlr.addblk(np.require(r, np.int64, ["C", "W"]), lo, blk)
        return r + np.repeat(lo, blk)[:size]
    if kind not in (0, 1):
        raise ValueError("rule stream: unknown predictor %d" % kind)
    return _unpredict(_uncode(w, blob, size, threads), shape, kind)


def _lagged(n, lag):
    r = n.copy()
    r[lag:] -= n[:-lag]
    return r


def _unlag(r, lag):
    full = r.size // lag * lag
    out = np.empty(r.size, np.int64)
    np.cumsum(r[:full].reshape(-1, lag), axis=0, out=out[:full].reshape(-1, lag))
    out[full:] = r[full:] + out[full - lag:full - lag + r.size - full]
    return out


def _predict(n, shape, kind):
    """0: the whole numbers as they are. 1: the difference to the previous one.

    Only these two are applied here. The study's ERA5 numbers used a 2-D median predictor (LOCO-I) on the recovered
    field (4.66-8.85 bits a value); through stream code 201 with a row length (`stride`), `fdli`'s row predictors,
    including LOCO-I, apply to the whole numbers in C (`src_c/fdli.c`); `_code` passes `stride` for kind 0."""
    if kind == 1:
        return np.diff(n, prepend=n[:1] * 0)
    return n


def _unpredict(r, shape, kind):
    if kind == 1:
        return np.cumsum(r)
    return r


def _windows(size, row, before=0):
    """where to sample a stream of `size` values: -> (starts, length, lead), or None to take everything. Many short windows, 2^17
    values or so in all, none earlier than `before`. With rows a window holds ten of them, the first two (lead) only to predict
    from. Forms are compared on the SAME windows: an array is rarely the same everywhere, and two forms priced on different
    parts of it cannot be compared."""
    row = max(row, 1)
    w = max(WINDOW, 10 * row)
    k = max(4, min(16, (1 << 17) // w))
    if w > 1 << 18 or 10 * k * w > 6 * (size - before):
        return None
    last = size - before - w
    return [before + last * (2 * j + 1) // (2 * k) for j in range(k)], w, 2 * row if row > 1 else 0


def _pieces(n, q):
    """-> (a sample that stands for the whole numbers `n`, the length of its windows, their lead), (n, 0, 0) without windows"""
    return (n, 0, 0) if q is None else (np.concatenate([n[a:a + q[1]] for a in q[0]]), q[1], q[2])


WINDOW = 1 << 13
SLOWER = 1.002                                 # a form that takes an extra pass to decode has to be this much smaller


def encode(a, threads=None, noise=NOISE, effort=1, forms=("grid", "rule", "ranks", "exceptions"), report=None):
    """float32 / float64 -> bytes. The rule, the whole numbers and the rounding correction. Exact, or a plain
    fallback (the values coded as they are) when no rule holds.

    Every description that holds is priced on a sample (windows of 8192 values or ten rows, 131072 in all); the cheapest is coded in full, and so is
    every other one priced within 1 % of it, and the shortest result is kept.
    effort 1 (default): as above. effort 0: the whole numbers are not searched for block minima or a second scale.
    effort 2: everything is coded in full instead of sampled, and the integer coder also searches each stream for repeated
    runs (several times slower to write).
    forms: which descriptions may be used ("grid", "rule", "ranks", "exceptions"); "wide" keeps float64 values that are all
    float32 as they are. "exceptions" lets a grid or rule hold for all values but the listed ones (nan, infinities, values off
    the grid). Data that fits none is coded as it is.
    report: a dict that receives step_range (when known) and plain, the length of the plain form (estimated if not coded)."""
    report = {} if report is None else report
    shape = np.shape(a)                            # before ascontiguousarray, which turns a 0-d array into shape (1,)
    v = np.ascontiguousarray(a).reshape(shape if shape else (1,))
    v, big = _native(v)
    if str(v.dtype) not in _DT:
        raise TypeError("mlcodec_auto handles float32 and float64; got %s" % v.dtype)
    head = MAGIC + struct.pack("<BBB", VERSION, _DT[str(v.dtype)] + big, len(shape)) + b"".join(struct.pack("<Q", s) for s in shape)
    tail = struct.pack("<I", ints.crc32(v, ints.crc32(head)))   # header and values: any damaged part shows on decode
    if v.size == 0:
        report["plain"] = len(head) + 15
        return head + struct.pack("<BBB", 0, 0, 0) + struct.pack("<Q", 0) + tail
    row = shape[-1] if len(shape) >= 2 else 0   # a grid: the integer coder predicts from the row above as well
    flat = v.ravel()
    sampled = effort < 2 and v.size > 1 << 15 and ints.available()      # price first, code only the best

    def coded(n, tree):
        """whole numbers coded the way `tree` says -> (kind, stream code, bytes)"""
        kind = tree[0]
        if kind < 2:
            return (kind,) + _code(_predict(n, shape, kind), threads, tree[1] if kind == 0 else 0, effort)
        if kind == 2:
            # Every value against the lowest of its block of 1024. A catalogue sorted in zones of declination holds values
            # that are uniform inside a zone and far apart between zones; neither the values nor their differences show
            # that, the block minimum does (sao declination: 22.49 -> 21.8 bits a record).
            lo = np.minimum.reduceat(n, np.arange(0, n.size, BLOCK_MIN))
            mw, mblob = _code(np.diff(lo, prepend=np.zeros(1, np.int64)), threads, 0, effort)
            w, blob = _code(n - np.repeat(lo, BLOCK_MIN)[:n.size], threads, 0, effort)
            return 2, w, struct.pack("<IBQ", BLOCK_MIN, mw, len(mblob)) + mblob + blob
        if kind == 4:                              # values that come back: how far, and the new ones
            d, new = _fdlr.recur_fwd(n)
            dw, dblob = _code(d, threads, 0, effort)
            kn, wn, blob = coded(new, tree[1])
            return 4, 0, struct.pack("<QBBBQ", new.size, dw, wn, kn, len(dblob)) + dblob + blob
        if kind == 5:                              # against the value one plane or one long record before
            w, blob = _code(_lagged(n, tree[1]), threads, tree[2], effort)
            return 5, w, struct.pack("<Q", tree[1]) + blob
        _, g, c, tq, tr = tree                     # kind 3: most numbers are also whole on a grid g times coarser
        r = (n - c) % g
        kq, wq, bq = coded((n - (r + c) % g) // g, tq)
        kr, wr, br = coded(r, tr)
        return 3, 0, struct.pack("<QQBBBBQ", g, c, wq, kq, wr, kr, len(bq)) + bq + br

    def plan(n, depth=0):
        """the cheapest way to code these whole numbers, by trying each -> (tree, (kind, stream code, bytes))"""
        trees = [(0, row or lag)]
        if effort >= 1 and (effort > 1 or n.size <= 4096 or not ints.available()):
            trees.append((1,))                     # the integer coder has differences among its own predictors
        if effort >= 1 and not row and n.size >= 4 * BLOCK_MIN:
            trees.append((2,))
        sc = _fit.scale(n) if effort >= 1 and depth < MAX_SCALES else None
        if sc is not None:
            r = (n - sc[1]) % sc[0]
            trees.append((3, sc[0], sc[1], plan((n - (r + sc[1]) % sc[0]) // sc[0], depth + 1)[0], plan(r, depth + 1)[0]))
        if effort >= 1 and depth == 0 and _fdlr.available():
            trees += [(5, t, row or lag) for t in far(n.size)]
            if n.size >= 256:
                new = _fdlr.recur_fwd(n)[1]
                if new.size < 0.9 * n.size:
                    trees.append((4, plan(new, 1)[0]))
        best = None
        for t in trees:
            c = coded(n, t)
            if best is None or len(c[2]) < len(best[1][2]):
                best = (t, c)
        return best

    def priced(n):
        """-> (estimated bytes, a function that codes n in full)"""
        n = n.ravel()
        if not sampled:
            c = plan(n)[1]
            return len(c[2]), lambda: c
        at = where(n.size)
        est, tree = guess(*_pieces(n, at), n.size)
        if effort >= 1 and _fdlr.available():
            for t in far(n.size):
                e = SLOWER * ints.price(_pieces(_lagged(n, t), at)[0], n.size, row or lag, *(at[1:] if at else ()))
                if e < est:
                    est, tree = e, (5, t, row or lag)
            d, new = _fdlr.recur_fwd(n)
            if new.size < 0.9 * n.size:
                e, t = guess(*_pieces(new, _windows(new.size, 0)), new.size, 1)
                e = SLOWER * (e + ints.price(_pieces(d, at)[0], n.size, 0, *(at[1:] if at else ())) + 19)
                if e < est:
                    est, tree = e, (4, t)
        return est, lambda: coded(n, tree)

    def far(size):
        """the lags beyond a row at which whole numbers may repeat: a plane, a record of records, a long record"""
        if size != flat.size:
            return []
        plane = row * shape[-2] if len(shape) >= 3 else lag2
        return [t for t in dict.fromkeys((plane, lag if row else 0, long_)) if 1 < t <= size // 2 and t != (row or lag)]

    def guess(x, win, lead, size, depth=0):
        """plan() by price: x is a sample (windows of `win`) of a stream of `size` whole numbers -> (bytes expected, tree)"""
        best = (ints.price(x, size, row or lag, win, lead), (0, row or lag))
        if effort >= 1 and not row and x.size >= 4 * BLOCK_MIN:
            lo = np.minimum.reduceat(x, np.arange(0, x.size, BLOCK_MIN))
            e = ints.price(np.diff(lo), -(-size // BLOCK_MIN)) + ints.price(x - np.repeat(lo, BLOCK_MIN)[:x.size], size, 0, win, lead)
            best = min(best, (e, (2,)))
        sc = _fit.scale(x) if effort >= 1 and depth < MAX_SCALES else None
        if sc is not None:
            r = (x - sc[1]) % sc[0]
            eq, tq = guess((x - (r + sc[1]) % sc[0]) // sc[0], win, lead, size, depth + 1)
            er, tr = guess(r, win, lead, size, depth + 1)
            best = min(best, (eq + er + 28, (3, sc[0], sc[1], tq, tr)), key=lambda t: t[0])
        return best

    if v.dtype == np.float64 and "wide" not in forms:   # body 5: every value is a float32 stored wide
        v32 = _narrow(v)
        if v32 is not None:
            inner = encode(v32, threads, noise, effort, forms, report)
            report["plain"] += 3
            return head + struct.pack("<BBB", 5, 0, 0) + inner[11 + 8 * v.ndim:-4] + tail
        q = _near(v) if "near" not in forms else None
        if q is not None:                          # body 12: the same, but for the last bit or so of many values
            sub = {}
            inner = encode(q[0], threads, noise, effort, forms, sub)
            w, blob = _code(q[1], threads, 0, effort)
            out = head + struct.pack("<BBB", 12, w, 0) + struct.pack("<Q", len(blob)) + blob + inner[11 + 8 * v.ndim:-4] + tail
            other = encode(v, threads, noise, effort, forms + ("near",), report)
            if len(out) < len(other):
                report.update(sub, plain=min(report["plain"], sub["plain"] + 12 + len(blob)))
                return out
            return other

    long_ = 0                                      # a hidden record length above 4096
    lag = lag2 = 0                                 # a hidden record length of a one-dimensional array, and one level above it

    def lag_sets():
        """the predictions of body 8, as lists of lags -> (row or record length to code with, lists)"""
        plane = row * shape[-2] if len(shape) >= 3 else lag2
        r = next((t for t in (row, lag) if 1 < t < flat.size // 4), 0)
        sets = [(1,), (1, 1)]
        if r:
            sets += [(r,), (1, r), (1, 1, r)]
        for t in dict.fromkeys((plane, long_)):
            if 0 < t <= flat.size // 2 and t != r:
                sets += [(t,), (1, t), (r, t), (1, r, t)] if r else [(t,), (1, t)]
        return r, sets

    def where(size):
        """the windows every form of this array is priced on"""
        before = max(sum(t) for t in lag_sets()[1])
        return _windows(size, row or lag, before if size == flat.size else 0)

    def plain():
        """the floats as ordered whole numbers, in the cheapest of these forms: as they are (body 0; 6: without common zero
        bits), signs apart from magnitudes (10), as distances to a prediction made in the float domain (8)"""
        z = _low_zeros(flat)
        o = _shift(flat, z) if z else _ordi(flat)
        strides = [0] + [t for t in dict.fromkeys((row, lag)) if t > 1]

        def worth(x, win, lead, t, size=flat.size):
            return ints.price(x, size, t, win, lead) if sampled else len(_code(x, threads, t, effort)[1])

        def direct(x, t):
            w, blob = _code(x, threads, t, effort)
            return struct.pack("<BBB", 6 if z else 0, w, z) + struct.pack("<Q", len(blob)) + blob

        def signs(x, t):
            neg = x < 0
            sw, sblob = _code(neg.astype(np.int64), threads, t, effort)
            w, blob = _code(np.where(neg, -(x + 1), x), threads, t, effort)
            return struct.pack("<BBB", 10, w, z) + struct.pack("<QBQ", len(blob), sw, len(sblob)) + blob + sblob

        def lagged(x, t, lags):                    # x: the residuals
            w, blob = _code(x, threads, t, effort)
            return struct.pack("<BBB", 8, w, len(lags)) + struct.pack("<%dQ" % len(lags), *lags) + struct.pack("<Q", len(blob)) + blob
        forms_ = []                                # (bytes expected, function that codes the whole array)
        at = where(flat.size) if sampled else None
        x, win, lead = _pieces(o, at)
        for t in strides:
            forms_.append((worth(x, win, lead, t), lambda t=t: direct(o, t)))
            if 0.02 < np.count_nonzero(x < 0) / x.size < 0.98:
                forms_.append((SLOWER * (worth(np.where(x < 0, -(x + 1), x), win, lead, t) + worth((x < 0).astype(np.int64), win, lead, t)), lambda t=t: signs(o, t)))
        if effort >= 1 and _fdlr.available() and "predict" not in forms and flat.size >= 4096:
            r, sets = lag_sets()
            for lags in sets:
                x, win, lead = _residual_pieces(flat, lags, at)
                for t in {0, r}:
                                        forms_.append((SLOWER * worth(x, win, lead, t), lambda lags=lags, t=t: lagged(_fdlr.lags_fwd(flat, lags), t, lags)))
        if effort >= 1 and _fdlr.available() and flat.size >= 4096:
            d, new = _fdlr.recur_fwd(o)
            if new.size < 0.95 * flat.size:
                def recurring(d, new):
                    dw, dblob = _code(d, threads, 0, effort)
                    w, blob = _code(new, threads, 0, effort)
                    return struct.pack("<BBB", 11, w, z) + struct.pack("<QBQQ", len(blob), dw, len(dblob), new.size) + blob + dblob
                dq, nq = _pieces(d, at), _pieces(new, _windows(new.size, 0) if sampled else None)
                est = worth(*dq, 0) + worth(*nq, 0, new.size) + 28
                forms_.append((SLOWER * est, lambda: recurring(d, new)))
        est, full = min(forms_, key=lambda f: f[0])
        return est + len(head) + 4, lambda: head + full() + tail

    def as_ranks():                                # body 3: ranks in the value-ordered dictionary of the distinct values
        rd = ranks(v)
        if rd is None:
            return None
        dw, dblob = _code(np.diff(_ordi(rd[1]), prepend=np.zeros(1, np.int64)), threads, 0, effort)
        est, full = priced(rd[0].astype(np.int64))

        def build():
            kind, w, blob = full()
            return head + struct.pack("<BBB", 3, w, kind) + struct.pack("<QBQQ", rd[1].size, dw, len(dblob), len(blob)) + dblob + blob + tail
        return est + len(dblob) + len(head) + 40, build

    def as_grid(n, M, g, base):                    # body 2: the decimal grid
        est, full = priced(n)

        def build():
            kind, w, blob = full()
            return head + struct.pack("<BBB", 2, w, kind) + struct.pack("<qqqQ", M, g, base, len(blob)) + blob + tail
        return est + len(head) + 40, build

    def as_rule(r):                                # body 1: offset or plain rule
        corr = r["corr"]
        cw, cblob = _code(corr, threads, 0, effort)
        cdiff = 0
        if r["levels"] and effort >= 1:            # a table indexed by n is a staircase: its difference is zero almost everywhere
            dw, dblob = _code(np.diff(corr, prepend=np.zeros(1, np.int64)), threads, 0, effort)
            if len(dblob) < len(cblob): cw, cblob, cdiff = dw, dblob, 1
        flags = (1 if r["levels"] else 0) | (2 * cdiff) | (4 if r["form"] else 0)
        est, full = priced(r["n"])

        def build():
            kind, w, blob = full()
            return (head + struct.pack("<BBB", 1, w, kind) + struct.pack("<ddQBQQ", r["ref"], r["step"], len(blob), cw, len(cblob), corr.size)
                    + bytes([flags]) + struct.pack("<q", r["nmin"]) + blob + cblob + tail)
        return est + len(cblob) + len(head) + 60, build

    def as_digits():                               # body 13: a fixed number of significant digits, times a factor
        if effort < 1 or flat.size < 64 or not np.isfinite(flat).all():
            return None
        q = _digits.find(flat, _ordi, detect)
        if q is None:
            return None
        D, c = q["D"], q["c"]
        x = flat.astype(np.float64)
        m, e = _digits.split(x, D, c)
        if not m.any():
            return None
        emin = int(e[m > 0].min())
        neg = x < 0
        K = _digits.count(m, e, neg, D, emin)
        with np.errstate(over="ignore"):               # against what the decoder will compute, from K alone
            corr = _ordi(flat) - _ordi(_digits.values(*_digits.uncount(K, D, emin), D, c, flat.dtype))
        if np.count_nonzero(np.abs(corr) > 64) > 0.02 * flat.size:
            return None
        cw, cblob = _code(corr, threads, 0, effort)
        est, full = priced(K)
        report["digits"] = dict(D=D, c=c)

        def build():
            kind, w, blob = full()
            return head + struct.pack("<BBB", 13, w, kind) + struct.pack("<BdqBQQ", D, c, emin, cw, len(blob), len(cblob)) + blob + cblob + tail
        return est + len(cblob) + len(head) + 45, build

    def as_mixed(bar):                             # body 14: every value has its own number of decimals, or is a float32
        if effort < 1 or flat.dtype != np.float64 or flat.size < 256:
            return None

        def cost(k, v):
            e = ints.price(k, k.size)
            for c in np.unique(k):
                q = v[k == c]
                e += 11 + min(ints.price(q, q.size), ints.price(np.diff(q, prepend=q[:1]), q.size))
            return e
        x = _pieces(flat, _windows(flat.size, 0))[0]
        k, v = _mixed.split(x[:1 << 15], _ordi)
        if np.count_nonzero(k == 17) > 0.6 * k.size or np.bincount(k).max() > 0.97 * k.size or cost(k, v) * flat.size / k.size > 1.1 * bar:
            return None                            # (a small sample first; one precision for all is the business of the grids)
        k, v = _mixed.split(flat, _ordi)
        kw, kblob = _code(k, threads, 0, effort)
        out = [struct.pack("<BQ", kw, len(kblob)), kblob]
        for c in np.unique(k):
            q = v[k == c]
            kind, w, blob = coded(q, plan(q, 1)[0])
            out += [struct.pack("<BBQ", kind, w, len(blob)), blob]
        b = head + struct.pack("<BBB", 14, 0, 0) + b"".join(out) + tail
        return (1.05 if cands else SLOWER) * len(b), lambda: b      # it tells nothing about a step: a form that does is kept if near

    def with_exceptions():
        """bodies 4 and 7: the values that fit no description of the rest (nan, infinities, values off the grid) are listed -
        their positions and their bits - and the rest is coded as a stream of its own: with each of them replaced by the
        regular value before it when the array has rows to predict from (4), without them when it has not (7). A monitoring
        column that is a whole number over 900 except for a few gaps and strays is recovered this way."""
        if "rule" not in forms or flat.size < 64:
            return None
        found = _exception_fill(flat, v.dtype, noise, effort)
        if found is None:
            return None
        bad, fill = found
        k = int(bad.sum())
        rest = fill.reshape(v.shape) if row else np.ascontiguousarray(flat[~bad])
        sub = {}
        inner = encode(rest, threads, noise, effort, tuple(x for x in forms if x not in ("exceptions", "wide")) + ("wide",), sub)
        body = inner[11 + 8 * rest.ndim:-4]
        if body[0] not in (1, 2, 13):              # the rest has no rule either: nothing gained
            return None
        report["step_range"] = sub.get("step_range")
        idx = np.flatnonzero(bad)
        pw, pblob = _code(np.diff(idx, prepend=0), threads, 0, effort)
        rw, rblob = _code(_ordi(flat[idx]), threads, 0, effort)
        out = head + struct.pack("<BBB", 4 if row else 7, pw, rw) + struct.pack("<QQQ", k, len(pblob), len(rblob)) + pblob + rblob + body + tail
        return len(out), lambda: out

    if v.dtype.itemsize > 1 and "swapped" not in forms and _other_order(flat):      # body 9: written in the other byte order
        inner = encode(v.byteswap(), threads, noise, effort, forms + ("swapped",), report)
        report["plain"] += 3
        return head + struct.pack("<BBB", 9, 0, 0) + inner[11 + 8 * v.ndim:-4] + tail
    if effort >= 1 and not row and flat.size >= 1 << 14 and _fdlr.available():
        lag, saved = _fdlr.period(_ordi(flat))
        near = saved
        lag = lag if saved > 0.1 else 0
        if lag and flat.size >= 16 * lag:          # a second level above it: records in rows
            o = _ordi(flat)
            lag2, saved = _fdlr.period(o[lag:] - o[:-lag], step=lag)
            lag2 = lag2 if saved > 0.1 and lag2 > lag else 0
        long_, saved = _fdlr.period_long(_ordi(flat))
        if not (saved > 0.5 and saved > near + 0.5):          # it adds to the short one, it does not replace it
            long_ = 0
    cands = []
    p = plain()
    report["plain"] = p[0]
    gr = grid(v) if "grid" in forms else None
    r = None
    if gr is not None:
        cands.append(as_grid(*gr))
        d = _grid_found(v.dtype, shape, *gr)
        report["line"] = dict(step=d["step"], ref=d["ref"], frac=d["frac"])
        report["top"] = float(np.max(np.abs(flat)))
    elif "rule" in forms:
        r = _refit(v, detect(v, noise=noise))
        if r is not None and _worth(r, v.dtype.itemsize):
            report["step_range"] = r.get("step_range")
            cands.append(as_rule(r))
            report["line"] = dict(step=r["step"], ref=0.0 if r["form"] else r["ref"], frac=None)
            report["top"] = float(np.max(np.abs(flat)))
    if not cands and "exceptions" in forms:
        c = with_exceptions()
        if c is not None:
            cands.append(c)
    if "rule" in forms:
        c = as_digits()
        if c is not None:
            cands.append(c)
    if "ranks" in forms:
        c = as_ranks()
        if c is not None:
            cands.append(c)
    c = as_mixed(min(q[0] for q in cands + [p])) if "rule" in forms else None
    if c is not None:
        cands.append(c)
    report["found"] = bool(cands)
    cands.append(p)                                # of two equal ones the plain form is taken
    order = sorted(range(len(cands)), key=lambda i: (cands[i][0], -i))
    best = None
    report["priced"] = priced_ = []                # [form, estimated bytes, bytes when coded]
    for i in order:
        if best is not None and cands[i][0] > 1.01 * len(best):
            break
        b = cands[i][1]()
        priced_.append([int(b[11 + 8 * len(shape)]), int(cands[i][0]), len(b)])
        if cands[i] is p:
            report["plain"] = len(b)
        if best is None or len(b) < len(best):
            best = b
    return best


def _exception_fill(flat, dtype, noise, effort):
    """-> (bad, fill): which values do not fit the rest (nan, infinities, strays off the grid), and the array with each
    of them replaced by a regular value; None when there is nothing to list"""
    bad = ~np.isfinite(flat)
    if bad.all():
        return None
    fill = _fill(flat, bad) if bad.any() else flat
    strays = None
    r0 = detect(fill, noise=noise) if grid(fill) is None else True
    if _fdlr.available() and (r0 is None or (r0 is not True and not _worth(r0, dtype.itemsize))):
        strays = _fdlr.outliers(fill, _noise(fill, noise), MAX_EXC)
        if strays is not None:
            bad = bad | strays
            fill = _fill(flat, bad)
        else:                                      # a decimal grid that holds for most values
            strays = _fit.decimal_vote(fill, _GRID_M)
            if strays is not None:
                bad = bad | strays
                fill = _fill(flat, bad)
    k = int(bad.sum())
    if k == 0 or k > MAX_EXC * flat.size + 16 and strays is None and effort < 1:
        return None
    return bad, fill


def _residual_pieces(flat, lags, q):
    """the distances to the prediction on the windows q, each made with the values before it that it needs; as _pieces"""
    if q is None:
        return _fdlr.lags_fwd(flat, lags), 0, 0
    pre = sum(lags)
    return np.concatenate([_fdlr.lags_fwd(np.ascontiguousarray(flat[a - pre:a + q[1]]), lags)[pre:] for a in q[0]]), q[1], q[2]


def _other_order(flat):
    """True when the values look like floats with their bytes the wrong way round: the byte that should hold sign and exponent
    is close to random while the last one takes few values"""
    if flat.size < 1024:
        return False
    k = min(8192, flat.size)
    x = flat[(np.arange(k) * (flat.size / k)).astype(np.int64)]
    b = np.ascontiguousarray(x).view(np.uint8).reshape(k, -1)
    if np.little_endian:
        b = b[:, ::-1]                             # first the byte with sign and exponent

    def bits(c):
        c = np.bincount(c, minlength=256) / k
        c = c[c > 0]
        return float(-(c * np.log2(c)).sum())
    return bits(b[:, 0]) > 6 and bits(b[:, -1]) < 4


def _narrow(v):
    """the float64 array as float32 if that keeps every bit (nan payloads and signs of zero too), or None"""
    f = v.reshape(-1)
    for x in (f[:1024], f):
        with np.errstate(over="ignore", invalid="ignore", under="ignore"):
            y = x.astype(np.float32)
            if not np.array_equal(y.astype(np.float64).view(np.int64), x.view(np.int64)):
                return None
    return np.ascontiguousarray(y).reshape(v.shape)


def _mixed_parts(b, p, size, threads):
    """body 14 -> the class of every value, and the whole numbers of every class that occurs"""
    if p + 9 > len(b):
        raise ValueError("rule stream: truncated")
    w, ln = struct.unpack("<BQ", b[p:p + 9])
    p += 9
    if p + ln > len(b):
        raise ValueError("rule stream: truncated")
    k = _uncode(w, bytes(b[p:p + ln]), size, threads)
    p += ln
    if k.size and (k.min() < 0 or k.max() >= _mixed.CLASSES):
        raise ValueError("rule stream: damaged classes")
    parts = []
    for c, n in enumerate(np.bincount(k, minlength=_mixed.CLASSES).tolist()):
        if n:
            if p + 10 > len(b):
                raise ValueError("rule stream: truncated")
            kind, w, ln = struct.unpack("<BBQ", b[p:p + 10])
            p += 10
            if p + ln > len(b):
                raise ValueError("rule stream: truncated")
            parts.append((c, _whole_dec(w, kind, bytes(b[p:p + ln]), n, (n,), threads, 1)))
            p += ln
    if p != len(b):
        raise ValueError("rule stream: damaged mixed form")
    return k, parts


def _near(v):
    """-> (float32 array, what it misses in float64 steps) when nearly every value is within 8 steps of a float32 (a text file read by a
    fast parser; a sum done in float32 and widened), or None"""
    f = v.reshape(-1)
    for x in (f[::max(1, f.size // 1024)], f):
        with np.errstate(over="ignore", invalid="ignore", under="ignore"):
            y = x.astype(np.float32)
            d = _ordi(np.ascontiguousarray(x)) - _ordi(y.astype(np.float64))
        if x.size < 16 or np.count_nonzero((d > 8) | (d < -8)) > 0.001 * x.size:
            return None
    return np.ascontiguousarray(y).reshape(v.shape), d


def _low_zeros(flat):
    """how many of the lowest bits are zero in every value (bfloat16 kept in float32: 16); 0 when there are fewer than 4"""
    u = flat.view(np.uint64 if flat.dtype == np.float64 else np.uint32)
    if not u.size or int(np.bitwise_or.reduce(u[:256])) & 15:
        return 0
    x = int(np.bitwise_or.reduce(u))
    z = (x & -x).bit_length() - 1 if x else 0
    return z if 4 <= z < flat.dtype.itemsize * 8 - 1 else 0


def _shift(flat, z):
    """sign-magnitude whole numbers as _ordi, with the magnitude shifted down by z bits"""
    o = _ordi(flat)
    return np.where(o < 0, -((-(o + 1)) >> z) - 1, o >> z)


def _unshift(o, z, dtype, neg=None):
    if _fdlr.available():
        return _fdlr.unshift(o, neg, z, dtype)
    if neg is not None:
        o = np.where(neg != 0, -o - 1, o)
    return _unordi(np.where(o < 0, -((-(o + 1)) << z) - 1, o << z), dtype)


def _refit(v, r):
    """the rule with the step and reference from the rounding intervals (`_fit`) when that leaves fewer corrections; adds
    step_range when a pair exists that needs none. float32 only: at float64 the arithmetic itself rounds."""
    if r is None or v.dtype != np.float32:
        return r
    x, n = v.ravel(), r["n"].ravel()
    q = _fit.fit(*_fit.per_level(x, n)[::-1], r["step"], origin=bool(r["form"]))
    if q is None or not q["step"] > 0:
        return r
    r = dict(r, step_range=q["range"])
    d = _ordi(x) - _ordi((n * q["step"] if r["form"] else q["ref"] + n * q["step"]).astype(v.dtype))
    was = np.count_nonzero(r["corr"][n - r["nmin"]] if r["levels"] else r["corr"])
    if np.count_nonzero(d) >= was:
        return r
    rng = int(n.max()) - r["nmin"] + 1
    corr, levels = d, False
    if rng <= 4 * n.size:
        tab = np.zeros(rng, np.int64)
        tab[n - r["nmin"]] = d
        if (tab[n - r["nmin"]] == d).all():
            corr, levels = tab, True
    return dict(r, ref=q["ref"], step=q["step"], corr=corr, levels=levels)


def _worth(r, itemsize):
    """False for a "rule" whose whole numbers plus corrections are as wide as the float itself (three quarters of its
    bits or more): a fit through data that is on no grid, with corrections of a billion float steps"""
    n = r["n"]
    return int(np.abs(r["corr"]).max()).bit_length() + int(n.max() - n.min()).bit_length() <= 6 * itemsize


def _fill(flat, bad):
    """`flat` with every flagged value replaced by the unflagged value before it (the first unflagged one for a leading run)"""
    good = np.flatnonzero(~bad)
    src = good[np.clip(np.searchsorted(good, np.arange(flat.size), side="right") - 1, 0, None)]
    return np.ascontiguousarray(flat[src])


def decode(blob, threads=None):
    """bytes from encode() or encode_each() -> the original array, bit for bit. A stream is checked against the CRC-32
    of its header and of the original values: a damaged stream raises ValueError instead of returning other values."""
    b = memoryview(blob)
    if len(b) >= 8 and bytes(b[:8]) == SET_MAGIC:
        return decode_each(blob, threads)
    head = _header_len(b)
    try:
        out = _decode_body(b[:-4], threads)
        if ints.crc32(out, ints.crc32(b[:head])) != struct.unpack("<I", bytes(b[-4:]))[0]:
            raise ValueError("rule stream: checksum mismatch of the decoded values")
        if b[9] > _BIG:
            out = out.byteswap().view(out.dtype.newbyteorder(">"))
    except ValueError:
        raise
    except Exception as e:                         # a damaged length or code makes numpy / struct fail in many ways
        raise ValueError("rule stream: damaged data (%s)" % type(e).__name__)
    return out


def _header_len(b):
    """checks magic and version -> the length of the header (magic, version, dtype, dimensions, shape)"""
    if len(b) < 11 or bytes(b[:8]) != MAGIC:
        raise ValueError("not an mlcodec_auto stream")
    if b[8] != VERSION:
        raise ValueError("rule stream version %d: this build reads version %d" % (b[8], VERSION))
    head = 11 + 8 * b[10]
    if len(b) < head + 4:
        raise ValueError("rule stream: truncated")
    return head


def _decode_body(b, threads=None):
    """the values in the machine's byte order; the version byte was checked by the caller"""
    _, dt, nd = struct.unpack("<BBB", b[8:11])
    if dt > _BIG:
        dt -= _BIG
    if dt not in _DTN:
        raise ValueError("rule stream: unknown dtype code %d" % dt)
    if nd > 32 or len(b) < 11 + 8 * nd + 3:
        raise ValueError("rule stream: truncated")
    p = 11
    shape = tuple(struct.unpack("<Q", b[p + 8 * i:p + 8 * i + 8])[0] for i in range(nd))
    p += 8 * nd
    dtype = _DTN[dt]
    size = 1
    for d in shape:                                # the product of no dimensions is 1: a 0-d array holds one value
        size *= d
    if size > 1 << 40:
        raise ValueError("rule stream: damaged shape")
    has, w, kind = struct.unpack("<BBB", b[p:p + 3])
    p += 3
    if has == 5:                      # float32 values stored as float64
        if dt != 2 or b[p] == 5:
            raise ValueError("rule stream: damaged narrow form")
        with np.errstate(invalid="ignore"):
            return _decode_body(bytes(b[:9]) + bytes([1]) + bytes(b[10:11 + 8 * nd]) + bytes(b[p:]), threads).astype(np.float64)
    if has == 12:                     # nearly float32 values: float32, and what they miss
        ln, = struct.unpack("<Q", b[p:p + 8])
        p += 8
        if dt != 2 or p + ln + 3 > len(b) or b[p + ln] in (5, 12):
            raise ValueError("rule stream: damaged narrow form")
        d = _uncode(w, bytes(b[p:p + ln]), size, threads)
        with np.errstate(invalid="ignore"):
            y = _decode_body(bytes(b[:9]) + bytes([1]) + bytes(b[10:11 + 8 * nd]) + bytes(b[p + ln:]), threads).astype(np.float64)
        return _unordi(_ordi(np.ascontiguousarray(y).reshape(-1)) + d, dtype).reshape(shape)
    if has == 13:                     # significant digits
        D, c, emin, cw, ln, cln = struct.unpack("<BdqBQQ", b[p:p + 34])
        p += 34
        if not 1 <= D <= 14 or not 0 < c < 1e300 or abs(emin) > 400 or p + ln + cln != len(b):
            raise ValueError("rule stream: damaged digits")
        K = _whole_dec(w, kind, bytes(b[p:p + ln]), size, shape, threads)
        corr = _uncode(cw, bytes(b[p + ln:]), size, threads)
        if _fdlr.available():
            return _fdlr.digits_inv(K, corr, D, c, emin, _digits._P10, dtype).reshape(shape)
        return _unordi(_ordi(_digits.values(*_digits.uncount(K, D, emin), D, c, dtype)) + corr, dtype).reshape(shape)
    if has == 14:                     # a precision of its own for every value
        if dt != 2:
            raise ValueError("rule stream: damaged mixed form")
        k, parts = _mixed_parts(b, p, size, threads)
        return _mixed.join(k, parts, _unordi).reshape(shape)
    if has == 9:                      # the values in the other byte order
        if b[p] in (5, 9):
            raise ValueError("rule stream: damaged byte order")
        return _decode_body(bytes(b[:11 + 8 * nd]) + bytes(b[p:]), threads).byteswap()
    if has == 8:                      # distances to a prediction made in the float domain
        if not 1 <= kind <= 3 or p + 8 * kind + 8 > len(b):
            raise ValueError("rule stream: damaged lags")
        lags = struct.unpack("<%dQ" % kind, b[p:p + 8 * kind])
        p += 8 * kind
        ln, = struct.unpack("<Q", b[p:p + 8])
        p += 8
        if p + ln != len(b) or not all(1 <= l <= size for l in lags):
            raise ValueError("rule stream: damaged lags")
        if not _fdlr.available():
            raise ValueError("rule stream: written with a prediction that needs the C library fdlr (build_lib.py)")
        return _fdlr.lags_inv(_uncode(w, bytes(b[p:p + ln]), size, threads), lags, dtype).reshape(shape)
    if has == 10:                     # magnitudes, then signs
        ln, sw, sln = struct.unpack("<QBQ", b[p:p + 17])
        p += 17
        if p + ln + sln != len(b) or kind > 62:
            raise ValueError("rule stream: truncated or with trailing bytes")
        o = _uncode(w, bytes(b[p:p + ln]), size, threads)
        neg = _uncode(sw, bytes(b[p + ln:]), size, threads)
        return _unshift(o, kind, dtype, neg).reshape(shape)
    if has == 11:                     # new values, then how far back the others were last seen
        ln, dw, dln, m = struct.unpack("<QBQQ", b[p:p + 25])
        p += 25
        if p + ln + dln != len(b) or not 1 <= m <= size or kind > 62:
            raise ValueError("rule stream: truncated or with trailing bytes")
        if not _fdlr.available():
            raise ValueError("rule stream: written with a form that needs the C library fdlr (build_lib.py)")
        new = _uncode(w, bytes(b[p:p + ln]), m, threads)
        return _unshift(_fdlr.recur_inv(_uncode(dw, bytes(b[p + ln:]), size, threads), new), kind, dtype).reshape(shape)
    if has in (0, 6):
        ln, = struct.unpack("<Q", b[p:p + 8])
        p += 8
        if size == 0:
            return np.zeros(shape, dtype)
        if p + ln != len(b):
            raise ValueError("rule stream: truncated or with trailing bytes")
        o = _uncode(w, bytes(b[p:p + ln]), size, threads)
        if has == 6:
            if not 0 < kind < 63:
                raise ValueError("rule stream: damaged shift")
            return _unshift(o, kind, dtype).reshape(shape)
        return _unordi(o, dtype).reshape(shape)
    if has == 2:                      # the decimal grid
        M, g, base, ln = struct.unpack("<qqqQ", b[p:p + 32])
        p += 32
        if M < 1 or g < 1 or p + ln != len(b):
            raise ValueError("rule stream: damaged grid")
        n = _whole_dec(w, kind, bytes(b[p:p + ln]), size, shape, threads)
        return _grid_apply(n, M, g, base, dtype).reshape(shape)
    if has in (4, 7):                 # exceptions, then the body of the array with them filled in (4) or left out (7)
        k, pln, rln = struct.unpack("<QQQ", b[p:p + 24])
        p += 24
        if k < 1 or k > size or p + pln + rln + 3 > len(b) or b[p + pln + rln] not in (1, 2, 13):
            raise ValueError("rule stream: damaged exception list")
        idx = np.cumsum(_uncode(w, bytes(b[p:p + pln]), k, threads))
        raw = _unordi(_uncode(kind, bytes(b[p + pln:p + pln + rln]), k, threads), dtype)
        if int(idx.min()) < 0 or int(idx.max()) >= size:
            raise ValueError("rule stream: an exception points outside the array")
        if has == 7:
            on = np.ones(size, bool)
            on[idx] = False
            if int(on.sum()) != size - k:
                raise ValueError("rule stream: an exception listed twice")
            out = np.empty(size, dtype)
            out[on] = _decode_body(bytes(b[:10]) + struct.pack("<BQ", 1, size - k) + bytes(b[p + pln + rln:]), threads)
        else:
            out = _decode_body(bytes(b[:11 + 8 * nd]) + bytes(b[p + pln + rln:]), threads).reshape(-1).copy()
        out[idx] = raw
        return out.reshape(shape)
    if has == 3:                      # ranks in a value-ordered dictionary
        nd_, dw, dln, ln = struct.unpack("<QBQQ", b[p:p + 25])
        p += 25
        if nd_ < 1 or nd_ > size or p + dln + ln != len(b):
            raise ValueError("rule stream: damaged dictionary")
        dic = _unordi(np.cumsum(_uncode(dw, bytes(b[p:p + dln]), nd_, threads)), dtype)
        rk = _whole_dec(w, kind, bytes(b[p + dln:p + dln + ln]), size, shape, threads)
        return _unrank(rk, np.ascontiguousarray(dic)).reshape(shape)
    if has != 1:
        raise ValueError("rule stream: unknown body code %d" % has)
    ref, step, ln, cw, cln, csize = struct.unpack("<ddQBQQ", b[p:p + 8 + 8 + 8 + 1 + 8 + 8])
    p += 8 + 8 + 8 + 1 + 8 + 8
    flags = b[p]
    levels, cdiff, form = bool(flags & 1), bool(flags & 2), (flags >> 2) & 1
    if flags & ~7: raise ValueError("rule stream: unknown flags %d" % flags)
    p += 1
    nmin, = struct.unpack("<q", b[p:p + 8])
    p += 8
    if p + ln + cln != len(b) or csize > 4 * size + 16 or (not levels and csize != size):
        raise ValueError("rule stream: truncated or with trailing bytes")
    n = _whole_dec(w, kind, bytes(b[p:p + ln]), size, shape, threads)
    p += ln
    corr = _uncode(cw, bytes(b[p:p + cln]), csize, threads)
    if cdiff: corr = np.cumsum(corr)
    return _apply(n, ref, step, form, dtype, corr, levels, nmin).reshape(shape)


def encode_best(a, threads=None, noise=NOISE, effort=1, forms=("grid", "rule", "ranks", "exceptions")):
    """-> (blob, report): report["plain"] is the length of the plain form (estimated from a sample when it was not coded),
    report["step_range"] the steps that rebuild every value, when known"""
    report = {}
    return encode(a, threads, noise, effort, forms, report), report


def encode_each(a, threads=None, noise=NOISE, effort=1, forms=("grid", "rule", "ranks", "exceptions"), axis=0, reports=None):
    """every slice along `axis` coded with its own rule, on parallel threads -> bytes for decode().

    A weather archive holds one field per hour and level, each with its own reference and step; one rule over the
    whole array does not exist. This is the form to use for such data. reports: a list that receives the report of every
    slice (see encode_best)."""
    v = np.asarray(a)
    native = v.dtype.newbyteorder("=")
    if str(native) not in _DT:
        raise TypeError("mlcodec_auto handles float32 and float64; got %s" % v.dtype)
    if v.ndim < 2:
        raise ValueError("coding slice by slice takes an array of two or more dimensions")
    if not -v.ndim <= axis < v.ndim:
        raise ValueError("axis %d is out of range for %d dimensions" % (axis, v.ndim))
    axis %= v.ndim
    v = np.ascontiguousarray(np.moveaxis(v, axis, 0))
    shape = v.shape
    big = _BIG if v.dtype.byteorder == ">" else 0
    t = max(1, int(threads or os.cpu_count() or 1))
    one = lambda i: encode_best(v[i], 1, noise, effort, forms)
    if t == 1 or shape[0] < 2:
        done = [one(i) for i in range(shape[0])]
    else:
        with ThreadPoolExecutor(min(t, shape[0])) as ex:
            done = list(ex.map(one, range(shape[0])))
    parts = [d[0] for d in done]
    if reports is not None:
        reports.extend(d[1] for d in done)
    head = (SET_MAGIC + struct.pack("<BBB", 1, _DT[str(native)] + big, len(shape)) + b"".join(struct.pack("<Q", s) for s in shape)
            + struct.pack("<B", axis) + b"".join(struct.pack("<Q", len(p)) for p in parts))
    return head + struct.pack("<I", ints.crc32(head)) + b"".join(parts)


def _set_parts(blob):
    """the header of a set, checked -> (dtype, shape with the sliced axis first, axis, the parts)"""
    b = memoryview(blob)
    if len(b) < 11 or bytes(b[:8]) != SET_MAGIC:
        raise ValueError("not an mlcodec_auto set")
    ver, dt, nd = struct.unpack("<BBB", b[8:11])
    big = dt > _BIG
    if big:
        dt -= _BIG
    if ver != 1 or dt not in _DTN or not 2 <= nd <= 32 or len(b) < 11 + 8 * nd + 1:
        raise ValueError("rule set: damaged header")
    shape = struct.unpack("<%dQ" % nd, b[11:11 + 8 * nd])
    p = 11 + 8 * nd
    axis = b[p]
    p += 1
    k = shape[0]
    if axis >= nd or k > (len(b) - p) // 8:
        raise ValueError("rule set: truncated")
    lens = struct.unpack("<%dQ" % k, b[p:p + 8 * k])
    p += 8 * k
    if len(b) < p + 4 or ints.crc32(b[:p]) != struct.unpack("<I", bytes(b[p:p + 4]))[0]:
        raise ValueError("rule set: damaged header")
    p += 4
    if p + sum(lens) != len(b):
        raise ValueError("rule set: truncated or with trailing bytes")
    parts = []
    for ln in lens:
        q = b[p:p + ln]                                         # the header of a slice must promise what the set does, before anything is unpacked
        if ln < 11 or bytes(q[:8]) != MAGIC or q[9] not in (dt, dt + _BIG) or q[10] != nd - 1 or ln < 11 + 8 * (nd - 1) or struct.unpack("<%dQ" % (nd - 1), q[11:11 + 8 * (nd - 1)]) != shape[1:]:
            raise ValueError("rule set: a slice of another kind or shape")
        parts.append(q)
        p += ln
    dtype = np.dtype(_DTN[dt])
    if big:
        dtype = dtype.newbyteorder(">")
    return dtype, shape, axis, parts


def decode_each(blob, threads=None):
    """bytes from encode_each() -> the original array, bit for bit; each slice is checked by its own CRC-32"""
    dtype, shape, axis, parts = _set_parts(blob)
    k = shape[0]

    def one(i):
        o = decode(parts[i], 1)
        if o.shape != tuple(shape[1:]) or o.dtype != dtype:
            raise ValueError("rule set: slice %d has another shape or type" % i)
        return o
    t = max(1, int(threads or os.cpu_count() or 1))
    if t == 1 or k < 2:
        done = [one(i) for i in range(k)]
    else:
        with ThreadPoolExecutor(min(t, k)) as ex:
            done = list(ex.map(one, range(k)))
    try:
        out = np.empty(shape, dtype)
        for i, o in enumerate(done):
            out[i] = o
        return np.ascontiguousarray(np.moveaxis(out, 0, axis))
    except Exception as e:
        raise ValueError("rule set: damaged data (%s)" % type(e).__name__)


# ---------------------------------------------------------------- what a stream holds, and what an array would give
def _found(body, dtype, shape, **kw):
    """one description: body is "plain", "grid", "rule" or "ranks" """
    d = dict(body=body, dtype=dtype, shape=shape, ref=None, step=None, form=None, frac=None, n_min=None, n_max=None,
             mask=None, exceptions=0, digits=None, factor=None)
    d.update(kw)
    return d


def _grid_found(dtype, shape, n, M, g, base):
    return _found("grid", dtype, shape, ref=base / M, step=g / M, frac=(int(g), int(M)),
                  n_min=int(n.min()), n_max=int(n.max()), mask=np.zeros(n.size, bool))


def _rule_found(dtype, shape, n, ref, step, form, corr, levels, nmin):
    if levels:
        k = n - nmin
        if int(k.min()) < 0 or int(k.max()) >= corr.size:
            raise ValueError("rule stream: a whole number points outside the correction table")
        mask = corr[k] != 0
    else:
        mask = corr != 0
    return _found("rule", dtype, shape, ref=0.0 if form else float(ref), step=float(step), form=int(form),
                  n_min=int(n.min()), n_max=int(n.max()), mask=mask)


def _widened(d, dtype):
    """the description of float32 values that are stored as `dtype`"""
    return dict(d, dtype=dtype, narrow=True)


def _inspect_body(b, threads):
    """the description of one stream (without its CRC): mirrors _decode_body, reads the whole numbers, rebuilds no float"""
    _, dt, nd = struct.unpack("<BBB", b[8:11])
    big = dt > _BIG
    if big:
        dt -= _BIG
    if dt not in _DTN or nd > 32:
        raise ValueError("rule stream: damaged header")
    dtype = np.dtype(_DTN[dt])
    if big:
        dtype = dtype.newbyteorder(">")
    p = 11 + 8 * nd
    shape = struct.unpack("<%dQ" % nd, b[11:p])
    size = 1
    for d in shape:
        size *= d
    if size > 1 << 40:
        raise ValueError("rule stream: damaged shape")
    has, w, kind = struct.unpack("<BBB", b[p:p + 3])
    p += 3
    if has == 5:
        if dt != 2 or b[p] == 5:
            raise ValueError("rule stream: damaged narrow form")
        return _widened(_inspect_body(bytes(b[:9]) + bytes([1]) + bytes(b[10:11 + 8 * nd]) + bytes(b[p:]), threads), dtype)
    if has == 9:
        if b[p] in (5, 9):
            raise ValueError("rule stream: damaged byte order")
        return dict(_inspect_body(bytes(b[:11 + 8 * nd]) + bytes(b[p:]), threads), swapped=True)
    if has == 12:
        ln, = struct.unpack("<Q", b[p:p + 8])
        p += 8
        if dt != 2 or p + ln + 3 > len(b) or b[p + ln] in (5, 12):
            raise ValueError("rule stream: damaged narrow form")
        d = _widened(_inspect_body(bytes(b[:9]) + bytes([1]) + bytes(b[10:11 + 8 * nd]) + bytes(b[p + ln:]), threads), dtype)
        if d["mask"] is not None and d["mask"].size == size:      # (a list of exceptions inside leaves a shorter one)
            d["mask"] = d["mask"] | (_uncode(w, bytes(b[p:p + ln]), size, threads) != 0)
        return d
    if has == 13:
        D, c, emin, cw, ln, cln = struct.unpack("<BdqBQQ", b[p:p + 34])
        p += 34
        if not 1 <= D <= 14 or not 0 < c < 1e300 or p + ln + cln != len(b):
            raise ValueError("rule stream: damaged digits")
        return _found("digits", dtype, shape, digits=D, factor=c, mask=_uncode(cw, bytes(b[p + ln:]), size, threads) != 0)
    if has == 14:
        return _found("mixed", dtype, shape)
    if has in (0, 6, 8, 10, 11):
        return _found("plain", dtype, shape)
    if has == 2:
        M, g, base, ln = struct.unpack("<qqqQ", b[p:p + 32])
        p += 32
        if M < 1 or g < 1 or p + ln != len(b):
            raise ValueError("rule stream: damaged grid")
        n = _whole_dec(w, kind, bytes(b[p:p + ln]), size, shape, threads)
        return _grid_found(dtype, shape, n, M, g, base)
    if has == 3:
        nvals, _dw, dln, ln = struct.unpack("<QBQQ", b[p:p + 25])
        p += 25
        if nvals < 1 or nvals > size or p + dln + ln != len(b):
            raise ValueError("rule stream: damaged dictionary")
        return _found("ranks", dtype, shape, n_min=0, n_max=nvals - 1)
    if has in (4, 7):
        k, pln, rln = struct.unpack("<QQQ", b[p:p + 24])
        p += 24
        if k < 1 or k > size or p + pln + rln + 3 > len(b) or b[p + pln + rln] not in (1, 2, 13):
            raise ValueError("rule stream: damaged exception list")
        idx = np.cumsum(_uncode(w, bytes(b[p:p + pln]), k, threads))
        if int(idx.min()) < 0 or int(idx.max()) >= size:
            raise ValueError("rule stream: an exception points outside the array")
        if has == 7:
            d = dict(_inspect_body(bytes(b[:10]) + struct.pack("<BQ", 1, size - k) + bytes(b[p + pln + rln:]), threads), dtype=dtype, shape=shape)
        else:
            d = _inspect_body(bytes(b[:11 + 8 * nd]) + bytes(b[p + pln + rln:]), threads)
            d["mask"] = d["mask"].copy()
            d["mask"][idx] = False                 # an exception is stored whole: it needs no correction
        d["exceptions"] = int(k)
        return d
    if has != 1:
        raise ValueError("rule stream: unknown body code %d" % has)
    ref, step, ln, cw, cln, csize = struct.unpack("<ddQBQQ", b[p:p + 41])
    p += 41
    flags = b[p]
    levels, cdiff, form = bool(flags & 1), bool(flags & 2), (flags >> 2) & 1
    p += 1
    nmin, = struct.unpack("<q", b[p:p + 8])
    p += 8
    if flags & ~7 or p + ln + cln != len(b) or csize > 4 * size + 16 or (not levels and csize != size):
        raise ValueError("rule stream: truncated or with trailing bytes")
    n = _whole_dec(w, kind, bytes(b[p:p + ln]), size, shape, threads)
    corr = _uncode(cw, bytes(b[p + ln:p + ln + cln]), csize, threads)
    if cdiff: corr = np.cumsum(corr)
    return _rule_found(dtype, shape, n, ref, step, form, corr, levels, nmin)


def inspect(blob, threads=None):
    """bytes -> the description of what they use (body codes), without rebuilding the floats. The CRC needs the floats,
    so it is not checked here. -> a description, or for a set dict(axis, dtype, shape, parts=[(description, bytes)])"""
    b = memoryview(blob)
    try:
        if len(b) >= 8 and bytes(b[:8]) == SET_MAGIC:
            dtype, shape, axis, parts = _set_parts(b)
            full = list(shape[1:])
            full.insert(axis, shape[0])
            return dict(axis=axis, dtype=dtype, shape=tuple(full), parts=[(inspect(q, threads), len(q)) for q in parts])
        _header_len(b)
        return _inspect_body(b[:-4], threads)
    except ValueError:
        raise
    except Exception as e:
        raise ValueError("rule stream: damaged data (%s)" % type(e).__name__)


def find_structure(a, noise=NOISE, effort=1):
    """the description of what the search finds in an array, nothing coded; in the order the encoder searches: decimal
    grid, rule, rule with exceptions, ranks, nothing. The encoder may still pick a shorter form (see encode_best)."""
    shape = np.shape(a)
    v = np.ascontiguousarray(a).reshape(shape if shape else (1,))
    dtype = v.dtype
    v, _ = _native(v)
    if str(v.dtype) not in _DT:
        raise TypeError("mlcodec_auto handles float32 and float64; got %s" % v.dtype)
    if not v.size:
        return _found("plain", dtype, shape)
    v32 = _narrow(v) if v.dtype == np.float64 else None
    if v32 is not None:
        return _widened(find_structure(v32, noise, effort), dtype)
    near = _near(v) if v.dtype == np.float64 else None
    if near is not None:
        return _widened(find_structure(near[0], noise, effort), dtype)
    flat = v.ravel()
    if _other_order(flat):
        return dict(find_structure(v.byteswap(), noise, effort), dtype=dtype, swapped=True)

    def formula(x):
        gr = grid(x)
        if gr is not None:
            return _grid_found(dtype, shape, *gr)
        r = _refit(x, detect(x, noise=noise))
        if r is None or not _worth(r, v.dtype.itemsize):
            return None
        return dict(_rule_found(dtype, shape, r["n"], r["ref"], r["step"], r["form"], r["corr"], r["levels"], r["nmin"]),
                    step_range=r.get("step_range"))
    d = formula(v)
    if d is not None:
        return d
    if flat.size >= 64:
        found = _exception_fill(flat, v.dtype, noise, effort)
        if found is not None:
            bad, fill = found
            d = formula(fill.reshape(v.shape))
            if d is not None:
                d["mask"] = d["mask"] & ~bad
                d["exceptions"] = int(bad.sum())
                return d
    fin = np.isfinite(flat)
    q = _digits.find(flat if fin.all() else flat[fin], _ordi, detect) if effort >= 1 and fin.any() else None
    if q is not None:
        return _found("digits", dtype, shape, digits=q["D"], factor=q["c"], exceptions=int(flat.size - np.count_nonzero(fin)))
    rd = ranks(v)
    if rd is not None:
        return _found("ranks", dtype, shape, n_min=0, n_max=int(rd[1].size) - 1)
    return _found("plain", dtype, shape)


def explain(a, noise=NOISE):
    """one line: the rule found and what it costs, or why there is none"""
    v = np.ascontiguousarray(a)
    if str(v.dtype) not in _DT:
        return "no whole-number rule: not a float32 / float64 array"
    gr = grid(v) if v.size else None
    if gr is not None:
        n, M, g, base = gr
        return ("value = (%d + n * %d) / %d exactly (a decimal grid), n in 0..%d (%d bits of %d stored); no rounding correction"
                % (base, g, M, n.max(), int(n.max()).bit_length(), 8 * v.dtype.itemsize))
    r = detect(v, noise=noise)
    if r is None:
        rd = ranks(v)
        if rd is not None:
            return "no whole-number rule; %d distinct values among %d: coded as ranks in their ordered list" % (rd[1].size, v.size)
        return "no whole-number rule: the values do not sit on one grid (or there are too few of them)"
    n = r["n"]
    bits = max(int(n.max()).bit_length(), int(-n.min()).bit_length() if n.min() < 0 else 0)
    nz = float(np.mean(r["corr"] != 0))
    form = "n * %.17g" % r["step"] if r["form"] else "%.17g + n * %.17g" % (r["ref"], r["step"])
    return ("value = %s, n in %d..%d (%d bits of %d stored); rounding correction %s, %.2f %% of them nonzero"
            % (form, n.min(), n.max(), bits, 8 * v.dtype.itemsize, "one per level" if r["levels"] else "one per value", 100 * nz))
