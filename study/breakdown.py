"""Where the bits go and where the gain comes from, per array: python breakdown.py ARRAYS OUT.jsonl
   form chosen; bits of whole numbers and of corrections; the same array with every structure form switched off (plain);
   pcodec on OUR whole numbers + corrections (structure without our coder); interval certificate; time of the search."""
import json, os, struct, sys, time
os.environ["OMP_NUM_THREADS"] = "1"; os.environ["RAYON_NUM_THREADS"] = "1"
import multiprocessing as mp
import numpy as np


def one(q):
    A, m = q
    import mlcodec.rules as R, interval as I
    from pcodec import standalone, ChunkConfig
    pc = lambda x: len(standalone.simple_compress(np.ascontiguousarray(x).ravel(), ChunkConfig(compression_level=8)))
    a = np.load(os.path.join(A, m["id"] + ".npy")); r = dict(id=m["id"]); bits = lambda n: 8 * n / a.size
    try:
        t = time.perf_counter(); b = R.encode(a, threads=1); r["enc_s"] = time.perf_counter() - t
        p = 11 + 8 * a.ndim; r["body"] = b[p]; r["rules"] = bits(len(b)); r["plain"] = bits(len(R.encode(a, threads=1, forms=())))
        r["enc0"] = bits(len(R.encode(a, threads=1, effort=0)))
        t = time.perf_counter(); g = R.grid(a); r["grid_s"] = time.perf_counter() - t
        t = time.perf_counter(); d = R.detect(a); r["detect_s"] = time.perf_counter() - t
        if b[p] == 1: h = struct.unpack("<ddQBQQ", b[p + 3:p + 44]); r["ints_bits"], r["corr_bits"] = bits(h[2]), bits(h[4])
        if g: r["grid"] = [int(x) for x in g[1:]]; r["pco_ints"] = bits(pc(g[0].astype(np.int64)))
        if d:
            n, c = d["n"].ravel(), d["corr"]
            pv = (np.asarray(c)[n - d["nmin"]] if d["levels"] else c).ravel()
            r.update(step=d["step"], ref=d["ref"], form=d["form"], levels=bool(d["levels"]), corr_nonzero=float((pv != 0).mean()), corr_max=int(np.abs(pv).max()), nbits=int(n.max() - n.min()).bit_length(), worth=R._worth(d, a.itemsize))
            if not g: r["pco_ints"] = bits(pc(n.astype(np.int64)) + (pc(np.asarray(c).astype(np.int64)) if np.abs(c).max() else 0))
            if a.dtype == np.float32 and r["worth"]:
                x = a.ravel(); u, i = np.unique(n, return_index=True); r["one_value_a_level"] = bool((x[i][np.searchsorted(u, n)].view(np.uint32) == x.view(np.uint32)).all())
                t = time.perf_counter(); f = I.fit(x, n, d["step"]); r["fit_s"] = time.perf_counter() - t
                r["gap"] = f["gap"]; r["iv_step"] = f["step"]; r["iv_off"] = int((I.rebuild(n, f).view(np.uint32) != x.view(np.uint32)).sum())
        rk = R.ranks(a); r["distinct"] = int(rk[1].size) if rk else -1
    except Exception as e:
        r["error"] = "%s: %s" % (type(e).__name__, e)
    return r


if __name__ == "__main__":
    A, O = sys.argv[1:3]; M = [json.loads(l) for l in open(A + "/manifest.jsonl")]
    with mp.Pool(int(os.environ.get("JOBS", "6"))) as P, open(O, "w") as f:
        for r in P.imap_unordered(one, [(A, m) for m in M]): f.write(json.dumps(r) + "\n"); f.flush()
    print("BREAKDOWN DONE")
