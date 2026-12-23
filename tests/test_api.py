"""Direct test: python tests/test_api.py. The public calls of mlcodec_auto (docs/API.md)."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import mlcodec_auto as ma
from mlcodec_auto import _fdlr, _ints

print("C libraries: fdlr %s, fdli %s" % (_fdlr.available(), _ints.available()))
rng = np.random.default_rng(5)
FAILS = []


def check(name, ok, note=""):
    print("[%s] %s%s" % ("PASS" if ok else "FAIL", name, (" " + note) if note else ""))
    ok or FAILS.append(name)


def same(b, a):
    return b.dtype == a.dtype and b.shape == a.shape and b.tobytes() == a.tobytes()


def trip(a, **kw):
    """-> None, or what went wrong"""
    a = np.asarray(a)
    try:
        blob, info = ma.compress(a, **kw)
        if not same(ma.decompress(blob), a):
            return "not the same array"
        json.dumps(info.to_dict())
        d = ma.describe(blob)
        for x, y in zip([d] + (d.parts or []), [info] + (info.parts or [])):      # what the blob holds and what was reported
            if info.parts and y is info and any(not p.stored for p in info.parts):
                continue                                                          # the summary counts slices found but not stored
            if not y.stored and x.kind not in ("none", None):
                return "stored is False, but the blob holds a structure"
            for f in ("kind", "step", "reference", "corrections", "exceptions", "n_min", "n_max") if y.stored else ():
                if getattr(x, f) != getattr(y, f):
                    return "describe differs in " + f
        if not kw.get("axis") and info.bits_plain is not None and info.bits_per_value > info.bits_plain:
            return "larger than the plain form"
        ma.analyze(a, **({"axis": kw["axis"]} if "axis" in kw else {}))
    except Exception as e:
        return "%s: %s" % (type(e).__name__, e)
    return None


def group(name, arrays, **kw):
    bad = []
    for i, a in enumerate(arrays):
        r = trip(a, **kw)
        if r:
            bad.append("#%d %s %s: %s" % (i, np.asarray(a).dtype, np.shape(a), r))
    check("exact: %s (%d arrays)" % (name, len(arrays)), not bad, "; ".join(bad[:3]))


F = (np.float32, np.float64)
k = rng.integers(0, 5000, 6000)
group("decimal", [(k / 100.0).astype(t) for t in F])
group("n * step", [(rng.integers(-40000, 40000, 6000) * 0.0031415).astype(t) for t in F])
group("ref + n * step", [(-38.4 + k * 0.00119).astype(t) for t in F])
group("few levels", [rng.choice(rng.standard_normal(7), 6000).astype(t) for t in F])
group("noise", [rng.standard_normal(6000).astype(t) for t in F])
group("constants", [np.full(1000, v, t) for t in F for v in (0.0, -0.0, 2.5, np.nan)])
group("empty", [np.zeros(s, t) for t in F for s in (0, (3, 0), (0, 4, 2))])
group("0-d and 1 value", [np.array(v, t) for t in F for v in (-1.25, np.nan)] + [np.array([0.1], t) for t in F])

special = []
for t in F:
    fi = np.finfo(t)
    tiny = fi.smallest_subnormal
    odd = np.array([np.nan, -np.nan, np.inf, -np.inf, 0.0, -0.0, tiny, -tiny, fi.tiny / 2], t)
    ints = np.int32 if t is np.float32 else np.int64
    odd.view(ints)[1] += 5                                   # a nan with a payload
    a = (rng.integers(0, 3000, 4000) * 0.5).astype(t)
    a[rng.integers(0, a.size, 20)] = rng.choice(odd, 20)
    special += [odd, a, np.tile(odd, 200), rng.integers(1, 5000, 3000).astype(t) * tiny]
    with np.errstate(over="ignore"):                         # some of these overflow to infinity, on purpose
        special += [np.array([fi.max, -fi.max, fi.max / 2] * 50, t), (rng.standard_normal(3000) * float(fi.max) / 8).astype(t),
                    (rng.integers(-1000, 1000, 3000) * float(fi.max) / 2000).astype(t)]
group("nan / inf / -0.0 / subnormals / huge", special)

base = (-38.4 + rng.integers(0, 5000, (4, 5, 6, 50)) * 0.00119)
for t in F:
    nd = [base.ravel()[:600].astype(t), base[0, 0].astype(t), base[0].astype(t), base.astype(t)]
    group("1-D to 4-D %s" % t.__name__, nd)
    group("non-contiguous %s" % t.__name__, [nd[3][:, ::2, :, ::3], nd[2].T, nd[1][::-1], np.asfortranarray(nd[2])])
    group("big-endian %s" % t.__name__, [x.astype(x.dtype.newbyteorder(">")) for x in nd])
    for axis in (0, 1):
        group("axis=%d %s" % (axis, t.__name__), nd[1:] + [nd[2].astype(nd[2].dtype.newbyteorder(">")), np.zeros((0, 3), t), np.zeros((3, 0), t)], axis=axis)
group("effort 0 and 2", [(k / 100.0), (-38.4 + k * 0.00119).astype(np.float32)], effort=0)
group("effort 2", [(k / 100.0), (-38.4 + k * 0.00119).astype(np.float32)], effort=2, threads=2)


# ---- info fields for known steps
def info(name, a, **want):
    blob, s = ma.compress(a)
    got = {f: getattr(s, f) for f in want}
    ok = all(abs(got[f] - v) <= 1e-6 * abs(v) if isinstance(v, float) else got[f] == v for f, v in want.items())
    check("info: " + name, ok and same(ma.decompress(blob), a), "" if ok else "got %r" % got)


n = rng.integers(0, 4096, 20000)
n[0], n[1], n[2] = 0, 4095, 1
info("thousandths", n / 1000.0, kind="decimal", step=0.001, reference=0.0, step_fraction=(1, 1000), unit="1/1000",
     rounding="f64", corrections=0, exceptions=0, n_min=0, n_max=4095)
info("2^-7, float32", (n / 128.0).astype(np.float32), kind="scale", step=2.0 ** -7, unit="2^-7", rounding="f64->f32", corrections=0)
info("2*pi/4096", n * (2 * np.pi / 4096), kind="scale", step=2 * np.pi / 4096, reference=0.0, unit="2*pi/4096",
     rounding="f64", corrections=0, exceptions=0, n_min=0, n_max=4095)
info("pi/180/1000, float32", (n * (np.pi / 180 / 1000)).astype(np.float32), kind="scale", unit="pi/180/1000")
info("ref -38.4, step 0.00119 (a decimal grid)", (n * 119 - 3840000) / 100000.0,
     kind="decimal", step=0.00119, reference=-38.4, step_fraction=(119, 100000), unit="119/100000", corrections=0)
info("ref + n * step, no decimal", np.pi + n * (np.e / 1000), kind="affine", step=np.e / 1000, unit=None, rounding="f64")
info("few levels", rng.choice(rng.standard_normal(7), 6000), kind="levels", step=None, n_min=0, n_max=6)
info("noise", rng.standard_normal(6000), kind="none", step=None, unit=None, rounding=None)
a = n / 1000.0
a[[5, 50, 500]] = np.nan, np.inf, -np.inf
info("three exceptions", a, kind="decimal", exceptions=3, corrections=0)
a = n * (2 * np.pi / 4096)
a[100:110] = np.nextafter(a[100:110], np.inf)
info("ten values one ulp off", a, kind="scale", corrections=10)

a = np.stack([n / 1000.0, n / 128.0, n / 100.0])
blob, s = ma.compress(a, axis=0)
check("info: axis gives one Structure per slice", [p.unit for p in s.parts] == ["1/1000", "2^-7", "1/100"] and [p.kind for p in s.parts] == ["decimal", "scale", "decimal"]
      and s.step is None and [p.unit for p in ma.analyze(a, axis=0).parts] == ["1/1000", "2^-7", "1/100"])


# ---- damaged bytes
def damaged(name, a, **kw):
    a = np.asarray(a)
    blob = ma.compress(a, **kw)[0]
    r = np.random.default_rng(3)
    refused = exact = wrong = other = 0
    first = ""
    for t in range(500):
        c = bytearray(blob)
        i = int(r.integers(0, len(c))) if t % 5 else int(r.integers(0, min(len(c), 40)))   # a fifth aim at the header
        if t % 2 == 0:
            c[i] ^= 1 << int(r.integers(0, 8))
        else:
            c = c[:i]
        try:
            out = ma.decompress(bytes(c))
            if same(out, a):
                exact += 1
            else:
                wrong += 1
        except ValueError:
            refused += 1
        except Exception as e:
            other += 1
            first = first or "%s: %s" % (type(e).__name__, e)
        try:
            ma.describe(bytes(c))
        except ValueError:
            pass
        except Exception as e:
            other += 1
            first = first or "describe %s: %s" % (type(e).__name__, e)
    check("damaged %s: %d refused, %d exact, %d wrong, %d other errors" % (name, refused, exact, wrong, other),
          not wrong and not other, first)


damaged("decimal grid", (n[:6000] / 1000.0))
damaged("rule", (np.pi + n[:6000] * (np.e / 1000)).astype(np.float32))
damaged("levels", rng.choice(rng.standard_normal(7), 3000))
damaged("noise", rng.standard_normal(2000).astype(np.float32))
a = n[:6000] / 1000.0
a[::701] = np.nan
damaged("exceptions", a)
damaged("axis=1", (n[:6000] / 100.0).reshape(100, 60), axis=1)
damaged("empty 2-D", np.zeros((3, 0)))
damaged("empty axis", np.zeros((0, 5), np.float32), axis=0)
damaged("big-endian", (n[:3000] / 1000.0).astype(">f8"))

for bad in (np.arange(100), np.arange(100, dtype=np.uint8), np.zeros(10, np.float16), np.zeros(10, np.complex64)):
    for name, f in (("compress", ma.compress), ("analyze", ma.analyze), ("compress axis", lambda x: ma.compress(x.reshape(10, -1), axis=0))):
        try:
            f(bad)
            ok = False
        except TypeError:
            ok = True
        check("%s refuses %s with TypeError" % (name, bad.dtype), ok)

# found by the independent review of 2026-12-22: numbers next to the ends of float64, and random bits, among printed ones
import warnings
warnings.simplefilter("error")
for tiny in (np.finfo(float).tiny, 1e-308, -2e-308, 5e-324, 1.7e308, -1.7976931348623157e308):
    for step in (.1, .01, 1 / 3):
        a = rng.integers(0, 1000, 3000) * step
        a[5] = tiny
        err = trip(a); check("an extreme value %g among multiples of %.3g" % (tiny, step), err is None, err or "")
bits = np.frombuffer(rng.bytes(8 * 3000), np.float64)
for share in (.001, .01, .1):
    err = trip(np.where(rng.random(3000) < share, bits, np.array([float("%.5g" % t) for t in rng.standard_normal(3000)]))); check("random bits among printed numbers, %g" % share, err is None, err or "")

# data without structure in a narrow range: float32 has a spacing of its own there, which is no finding
for name, a in (("uniform 1000..1001", rng.uniform(1000, 1001, 20000)), ("288 + 5 N", 288 + 5 * rng.standard_normal(20000)), ("101325 + 300 N", 101325 + 300 * rng.standard_normal(20000)), ("uniform 0.5..1", rng.uniform(.5, 1, 20000)), ("walk at 1e6", 1e6 + np.cumsum(rng.standard_normal(20000))), ("200 values", rng.uniform(1000, 1001, 200)), ("200 values at 288", 288 + 5 * rng.standard_normal(200))):
    f = a.astype(np.float32)
    for kind, x in (("float32", f), ("float32 in float64", f.astype(np.float64)), ("float64", a)):
        b, i = ma.compress(x)
        got = (i.kind, i.step, ma.analyze(x).kind, ma.find(x), ma.describe(b).kind)
        check("no step in %s, %s" % (name, kind), i.step is None and got[2] in ("none", "levels") and got[3] is None and got[4] in ("none", "levels"), "" if i.step is None and got[2] in ("none", "levels") and got[3] is None else str(got)[:200])
b, _ = ma.compress(np.zeros(1 << 20))
try: ma.decompress(b, max_bytes=1 << 20); ok = False
except ValueError: ok = True
check("max_bytes refuses a larger array", ok and ma.decompress(b, max_bytes=8 << 20).size == 1 << 20)

print("api tests " + ("FAILED: " + ", ".join(FAILS) if FAILS else "passed"))
raise SystemExit(1 if FAILS else 0)
