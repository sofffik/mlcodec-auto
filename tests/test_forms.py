"""Every body of the stream: data that calls for it, the exact values back, and damaged copies that must never pass as good.
Needs the C libraries (python build_lib.py)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import numpy as np
from mlcodec_auto import _core as C, _fit
import mlcodec_auto as ma

rng = np.random.default_rng(int(sys.argv[1]) if len(sys.argv) > 1 else 5)
n = 1 << 16
failed = []


def check(name, ok, note=""):
    print("[%s] %s %s" % ("PASS" if ok else "FAIL", name, note), flush=True)
    if not ok: failed.append(name)


def form(name, a, want, inner=None, at_most=None, copies=150):
    """want: the body code expected (a tuple: any of them); at_most: bits a value"""
    b = C.encode(a, 1); h = 11 + 8 * a.ndim; body = b[h]
    want = want if isinstance(want, tuple) else (want,)
    bits = 8 * len(b) / a.size
    ok = body in want and (inner is None or b[h + (3 if body in (3, 4, 5, 7, 8, 9, 10, 11) else 2)] == inner) and (at_most is None or bits <= at_most)
    check("form %s: %s" % (want, name), ok and C.decode(b).tobytes() == a.tobytes(), "body %d, %.2f bits" % (body, bits))
    refused = exact = wrong = 0; other = ""
    for k in range(copies):
        c = bytearray(b); q = k % 4
        if q == 0: c[rng.integers(len(c))] ^= 1 << rng.integers(8)
        elif q == 1: c[h + rng.integers(min(60, len(c) - h))] = rng.integers(256)
        elif q == 2: c = c[:rng.integers(len(c))]
        else:
            for i in rng.integers(0, len(c), 6): c[i] = rng.integers(256)
        try:
            y = C.decode(bytes(c)); good = y.dtype == a.dtype and y.shape == a.shape and y.tobytes() == a.tobytes(); exact += good; wrong += not good
        except ValueError: refused += 1
        except Exception as e: other = other or "%s: %s" % (type(e).__name__, e)
        try: ma.describe(bytes(c))
        except ValueError: pass
        except Exception as e: other = other or "describe %s: %s" % (type(e).__name__, e)
    check("damage %s" % name, not wrong and not other, "%d refused, %d exact, %d wrong %s" % (refused, exact, wrong, other))


g = rng.standard_normal(n)
y, x = np.mgrid[0:256, 0:256]
field = np.sin(x / 40.0) * np.cos(y / 31.0) + 3e-6 * rng.standard_normal(x.shape)
form("noise", g, (0, 10), at_most=55.6)
form("f64 affine grid", (np.pi + rng.integers(0, 9000, n) * np.e / 1000).astype(np.float32), 1)
form("decimal grid", rng.integers(0, 90000, n) / 100, 2)
form("few levels", rng.choice(rng.standard_normal(900), n), (3, 11))
form("rows with gaps", np.where(rng.random((256, 256)) < .1, np.nan, rng.integers(0, 90000, (256, 256)) / 100), (4, 14))
form("float32 kept in float64", g.astype(np.float32).astype(np.float64), 5, at_most=28)
form("bfloat16 kept in float32, uneven", (np.exp(3 * g).astype(np.float32).view(np.uint32) & 0xFFFFF000).view(np.float32), (6, 3, 11))
form("gaps in one dimension", np.where(rng.random(n) < .18, np.nan, rng.integers(0, 90000, n) / 100), 7, at_most=14.6)
form("strays off a decimal grid", np.where(rng.random(n) < .1, rng.random(n) * 900, rng.integers(0, 90000, n) / 100), 7, at_most=22.5)
form("smooth field, two dimensions", field.astype(np.float32), 8)
form("smooth field, three dimensions", (np.stack([field * (1 + k / 50) for k in range(6)])).astype(np.float64), 8)
form("hidden records", (np.cumsum(1e-3 * rng.standard_normal((n // 37, 37)), 0) + 50 * rng.standard_normal(37)).ravel(), (0, 8), at_most=42)
form("the other byte order", np.cumsum(g).astype(np.float32).byteswap(), 9)
form("the other byte order, float64", field.byteswap(), 9)
form("magnitudes that follow each other, random signs", (np.exp(np.cumsum(g) / 900) * rng.choice([-1.0, 1.0], n)), 10)
form("values that come back", np.concatenate([g[:n // 2], g[rng.integers(0, n // 2, n // 2)]])[rng.permutation(n)], 11, at_most=48)
k = np.round(np.exp(rng.normal(2, 1.5, n)) * 1000).astype(np.int64) * np.where(rng.random(n) < .3, 1, 100)
b = C.encode(k / 1e8, 1); check("two scales in the whole numbers (stream kind 3)", b[19] == 2 and b[21] == 3 and C.decode(b).tobytes() == (k / 1e8).tobytes(), "%.2f bits" % (8 * len(b) / n))
form("two scales", k / 1e8, 2)

# significant digits, factors, nearly float32, whole numbers that come back or repeat far away
sig = lambda x, D: np.array([float("%.*e" % (D - 1, t)) for t in x.ravel()]).reshape(x.shape)
wide = g * np.exp(1.5 * rng.standard_normal(n))
form("seven significant digits", sig(wide, 7), 13, at_most=26.2)
form("five significant digits in float32", sig(wide, 5).astype(np.float32), 13, at_most=19.6)
form("six digits, then a unit conversion", sig(wide, 6) * 23.06035, 13, at_most=22.8)
_, s = ma.compress(sig(wide, 6) * 23.06035); check("the factor is told", s.kind == "digits" and s.digits == 6 and abs(s.factor / 23.06035 - 1) < 1e-14, "%s %s, corrections %s" % (s.digits, s.factor, s.corrections))
form("significant digits with gaps", np.where(rng.random(n) < .02, np.nan, sig(wide, 5)), 7, at_most=20.5)
form("float32 but for the last bit", (wide.astype(np.float32).astype(np.float64).view(np.int64) + rng.integers(-1, 2, n)).view(np.float64), 12, at_most=30)
o = sig(wide[:64 * 1001], 7).reshape(1001, 64); form("windows that overlap", np.concatenate([o[:-1], o[1:]], 1), 13, 4, at_most=14)
form("frames of coordinates", np.round(np.cumsum(rng.standard_normal((2400, 27)), 0).reshape(2400, 9, 3) * 1e-3 + rng.standard_normal((1, 9, 3)), 8), 2, 5, at_most=20)
d = rng.choice([1, 3, 6, 8, 11, 99], n, p=[.05, .1, .3, .2, .2, .15]); u = rng.uniform(-180, 180, n)
u = np.array([float(np.float32(a)) if k == 99 else round(a, int(k)) for a, k in zip(u, d)]); form("every value with its own precision", u, 14, at_most=39)
form("own precision, nan, infinity, minus zero", np.where(rng.random(n) < .01, rng.choice([np.nan, np.inf, -np.inf, -0.0], n), u), (7, 14))
form("a long record that repeats", np.tile(wide[:9001], 7) + 1e-9 * rng.standard_normal(7 * 9001), 8, at_most=33)
s = ma.analyze(np.where(rng.random(n) < .2, 0.0, 40 + rng.integers(0, 1 << 17, n) / 131072 * rng.choice([1, 1.1], n))); check("no factor invented inside one decade", s.kind != "digits" or s.factor == 1, "%s %s" % (s.kind, s.factor))
for name, y in (("normal", g), ("normal float32", g.astype(np.float32)), ("uniform", rng.random(n)), ("float32 in [1, 1000)", rng.uniform(1, 1000, n).astype(np.float32)), ("a walk", np.cumsum(g).astype(np.float32))):
    s = ma.analyze(y); check("no digits found in " + name, s.kind == "none", s.kind)

# the C decoders and the numpy ones give the same bits, for wild input too
from mlcodec_auto import _digits as G, _fdlr as F
same = True
for D, c, e0, dt in ((5, 1.0, -300, np.float64), (7, 23.06035, -20, np.float64), (14, 1.0, -30, np.float64), (4, 1.0, -44, np.float32), (6, .3048, 280, np.float64), (1, 1.0, -5, np.float32)):
    K = rng.integers(-60 * 9 * 10 ** (D - 1), 60 * 9 * 10 ** (D - 1), 30000); K[::97] = 0; corr = np.where(rng.random(30000) < .3, rng.integers(-9, 10, 30000), 0)
    with np.errstate(all="ignore"): y = C._unordi_py(C._ordi(G.values(*G.uncount(K, D, e0), D, c, np.dtype(dt))) + corr, dt)
    z = F.digits_inv(K, corr, D, c, e0, G._P10, dt); same &= y.tobytes() == z.tobytes()
for dt, z in ((np.float64, 7), (np.float32, 13), (np.float32, 0)):
    o = rng.integers(-1 << 17, 1 << 17, 30000); neg = rng.integers(0, 2, 30000)
    same &= F.unshift(np.abs(o), neg, z, dt).tobytes() == C._unordi_py((lambda q: np.where(q < 0, -((-(q + 1)) << z) - 1, q << z))(np.where(neg != 0, -np.abs(o) - 1, np.abs(o))), dt).tobytes()
check("C and numpy decoders agree bit for bit", bool(same))

# the interval fit: exact where a single rounding made the values, a proof of the contrary where it did not
r = 251.37 + rng.integers(0, 4000, n) * 0.0123456
_, s = ma.compress(r.astype(np.float32))
check("interval fit: no corrections and the true step inside step_range", s.corrections == 0 and s.step_range and s.step_range[0] <= 0.0123456 <= s.step_range[1], str(s.step_range))
_, s = ma.compress((np.float32(251.37) + (rng.integers(0, 4000, n) * 0.0123456).astype(np.float32)).astype(np.float32))
check("interval fit: a sum rounded twice is refused", s.step_range is None, "corrections %s" % s.corrections)
q = _fit.scale(rng.integers(0, 1 << 20, n)); check("no second scale in uniform whole numbers", q is None, str(q))
q = _fit.scale(np.cumsum(rng.integers(-9, 10, n))); check("no second scale in a walk of whole numbers", q is None, str(q))
print("form tests " + ("passed" if not failed else "FAILED: " + ", ".join(failed))); sys.exit(bool(failed))
