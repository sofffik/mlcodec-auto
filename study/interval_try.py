import struct, sys, time
W = sys.argv[1:]; sys.argv = ["x", "."]
import numpy as np, datasets as D, interval as I, mlcodec.rules as R
def emit(group, ds, name, a, truth=None, grid="?"):
    a = np.ascontiguousarray(a)
    b = R.encode(a, threads=1); p = 11 + 8 * a.ndim; body = b[p]
    t0 = time.perf_counter(); q = R.detect(a); t1 = time.perf_counter()
    if q is None: print("%-26s no rule, body %d" % (name, body)); return
    n = q["n"].ravel(); v = a.ravel(); ln = cln = 0
    if body == 1: _, _, ln, _, cln, cs = struct.unpack("<ddQBQQ", b[p + 3:p + 3 + 41])
    u, w = I.per_level(v, n); t2 = time.perf_counter(); r = I.fit(w, u, q["step"]); t3 = time.perf_counter()
    bad = int((I.rebuild(n, r).view(np.uint32) != v.view(np.uint32)).sum())
    print("%-26s body %d levels %6d | ints %6.3f corr %6.3f bits/val | LSQ step err %.1e, values off %5.1f %% | interval gap %9.2e step err %.1e evals %d, values off %d of %d | detect %.0f ms, fit %.1f ms" % (
        name, body, u.size, 8 * ln / a.size, 8 * cln / a.size, abs(q["step"] / truth["step"] - 1) if truth else -1, 100 * float((np.asarray(q["corr"])[n - q["nmin"]] != 0).mean() if q["levels"] else (q["corr"] != 0).mean()),
        r["gap"], abs(r["step"] / truth["step"] - 1) if truth else -1, r["evals"], bad, a.size, 1e3 * (t1 - t0), 1e3 * (t3 - t2)), flush=True)
D.emit = emit
for w in W: getattr(D, w)()
