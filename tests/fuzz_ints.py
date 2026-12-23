"""Random round trips, old stream versions and damaged streams of the integer coder: fuzz_ints.py SEED LIBRARY SECONDS"""
import sys, ctypes, os, time
import numpy as np
seed, lib, secs = int(sys.argv[1]), sys.argv[2], float(sys.argv[3])
l = ctypes.CDLL(os.path.abspath(lib)); l.fdli_bound.restype = ctypes.c_size_t; l.fdli_bound.argtypes = [ctypes.c_size_t, ctypes.c_int]
l.fdli_encode_v.restype = ctypes.c_size_t; l.fdli_encode_v.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int, ctypes.c_int, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]
l.fdli_decode.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int]; l.fdli_init()
r = np.random.default_rng(seed); t0 = time.time(); rt = dmg = silent = own = div = split = 0
while time.time() - t0 < secs:
    w = int(r.choice([1, 2, 4, 8])); sg = bool(r.integers(2)); dt = np.dtype(("i" if sg else "u") + str(w)); ii = np.iinfo(dt)
    n = int(r.choice([0, 1, 2, 5, 511, 512, 513, 3000, 20000, 262144, 262145, 300001], p=[.03, .03, .03, .05, .08, .08, .1, .2, .2, .06, .07, .07]))
    kind = int(r.integers(8)); bits = int(r.integers(1, 8 * w + 1))
    if kind == 0: a = r.integers(ii.min, ii.max, n, dtype=dt, endpoint=True)
    elif kind == 1: a = np.cumsum(r.integers(-9, 10, n)).astype(np.int64).astype(dt)
    elif kind == 2: a = (r.standard_normal(n) * 2.0 ** (bits - 3)).astype(np.int64).astype(dt)
    elif kind == 3: a = np.where(r.random(n) < .2, ii.max, (r.standard_normal(n) * 2.0 ** (bits - 3)).astype(np.int64).astype(dt)).astype(dt)
    elif kind == 4: g = int(r.integers(2, max(3, min(ii.max // 2, 2 ** min(bits, 62))))); a = (r.integers(0, max(1, (int(ii.max) - int(ii.min)) // g), n, dtype=np.uint64) * np.uint64(g) + np.uint64(int(ii.min) & (2 ** 64 - 1))).astype(dt)
    elif kind == 5: a = np.full(n, r.integers(ii.min, ii.max, dtype=dt), dt)
    elif kind == 6: a = np.sort(r.integers(ii.min, ii.max, n, dtype=dt, endpoint=True))
    else: a = r.choice(np.array([ii.min, ii.max, 0, 1], dt), n)
    if n > 30000 and r.random() < .6: k = int(r.integers(n)); a[:k] = a[:k] // 2 ** int(r.integers(0, 4 * w)); a[k // 2:k] = a[:1]
    a = np.ascontiguousarray(a); st = int(r.choice([0, 1, 3, 17, 360])); ver = int(r.choice([2, 3, 4], p=[.1, .1, .8]))
    o = np.empty(l.fdli_bound(n, w), np.uint8); m = l.fdli_encode_v(a.ctypes.data, n, w, sg, st, o.ctypes.data, o.size, ver); assert m, ("enc", dt, n, kind)
    b = np.empty_like(a); rc = l.fdli_decode(o.ctypes.data, m, b.ctypes.data, n, w); assert rc == 0 and a.tobytes() == b.tobytes(), ("rt", dt, n, kind, st, ver, rc)
    rt += 1; div += int(o[36] and o[7] != 255); split += int(o[37]); nb = int(np.frombuffer(o[32:36].tobytes(), np.uint32)[0]); hd = 48 + 4 * nb + 8 * int(o[36]) + nb * int(o[37]); sp = int(o[37]); own += int(o[7] != 255 and m > hd and o[hd] >= 8)
    if n > 20000 and r.random() < .7: continue
    for _ in range(25):
        c = o[:m].copy(); q = int(r.integers(4))
        if q == 0: c[r.integers(m)] ^= 1 << r.integers(8)
        elif q == 1: k = r.integers(0, m, 8); c[k] = r.integers(0, 256, 8)
        elif q == 2: c = c[:r.integers(m)].copy()
        elif m > hd: k = r.integers(hd, min(m, hd + 200), 4); c[k] = r.integers(0, 256, 4)
        c = np.ascontiguousarray(c); rc = l.fdli_decode(c.ctypes.data, c.size, b.ctypes.data, n, w); dmg += 1
        if rc == 0 and a.tobytes() != b.tobytes(): silent += 1; print("SILENT", dt, n, kind, ver, q)
print("seed", seed, lib, "round trips", rt, "with own bins", own, "with divisor", div, "split", split, "| damaged", dmg, "silent", silent)
