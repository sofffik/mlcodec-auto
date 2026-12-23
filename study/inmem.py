"""Small sources of the preregistered list, processed in memory (no dataset file on the laptop).
   python inmem.py OUT.jsonl source ...     sizes: rules, pcodec 8 / 12, zstd-19, xz -9e, fpzip, blosc2; plus the recovered step against the header."""
import json, os, sys, time
out, names = sys.argv[1], sys.argv[2:]
sys.argv = ["x", "."]
import numpy as np, datasets as D, bench as B
import mlcodec.rules as R
SRC = {"gfs": D.gfs, "ecmwf": D.ecmwf, "ecg": D.medical_ecg, "near": D.near, "control": D.control, "power": D.uci_power, "air": D.uci_air, "finance": D.binance, "sao": D.sao, "sdss": D.sdss}
C = ["rules", "pcodec8", "pcodec12", "zstd19", "xz9e", "fpzip", "blosc2"]
import fpzip as _f
f = open(out, "a")


def emit(group, dataset, name, a, truth=None, grid="?"):
    a = np.ascontiguousarray(a); a = a.astype(a.dtype.newbyteorder("="))
    r = dict(id="%s.%s.%s" % (group, dataset, name), group=group, dataset=dataset, dtype=str(a.dtype), values=a.size, distinct=int(np.unique(a).size), truth=truth, grid=grid, size={}, enc={}, dec={})
    for c in C:
        try:
            e, d = B.CODECS[c](); t = time.perf_counter(); b = e(a); t1 = time.perf_counter(); o = d(b, a); t2 = time.perf_counter()
            r["size"][c] = 8 * len(b) / a.size; r["enc"][c] = a.nbytes / 1e6 / (t1 - t); r["dec"][c] = a.nbytes / 1e6 / (t2 - t1)
            if np.asarray(o).tobytes() != a.tobytes(): r.setdefault("notexact", []).append(c)
            if c == "rules": r["body"] = b[11 + 8 * a.ndim]            # 0 plain 1 rule 2 decimal grid 3 ranks 4 exceptions
        except Exception as x: r.setdefault("err", {})[c] = str(x)[:120]
    t = time.perf_counter(); q = R.detect(a); g = R.grid(a); r["detect_s"] = time.perf_counter() - t
    if q: r["step"], r["ref"], r["corr_max"], r["levels"] = q["step"], q["ref"], int(np.abs(q["corr"]).max()), bool(q["levels"])
    if g: r["grid_M_g_base"] = [int(x) for x in g[1:]]
    if truth: s = r.get("step") or (g and g[2] / g[1]); r["step_ratio"] = s / truth["step"] if s else None
    f.write(json.dumps(r) + "\n"); f.flush()


D.emit = emit
for n in names:
    try: SRC[n]()
    except Exception as x: print("MISSING", n, type(x).__name__, x)
print("OK", names)
