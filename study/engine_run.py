"""The law search on whole tables.   python engine_run.py PACKAGE_DIR OUT PROCESSES TABLE...   (csv or parquet)   -> one JSON line a table"""
import sys, time, json, os, traceback
import numpy as np, pandas as pd
from multiprocessing import Pool
P, out, procs = sys.argv[1:4]; sys.path[:0] = [P, P + '/study']; from mlcodec_auto import _engine as E, _laws as W
from truths import known
def one(f):
    name = os.path.basename(f).rsplit(".", 1)[0]; d = pd.read_parquet(f) if f.endswith("parquet") else pd.read_csv(f, float_precision="round_trip"); r = dict(table=name, rows=len(d))
    try:
        cols = [c for c in d.columns if d[c].notna().sum() > 10]; V = np.array([W._read(d[c].to_numpy(float)) for c in cols]); t = time.time(); H = np.array([W._half(v) for v in V]); L, bar, tw, J = E.find_laws(V, H, cols)
        K = known(name, cols); F = [q[0] for q in L]; pos = {c: i for i, c in enumerate(cols)}
        r.update(implied=[x for x in K if all(c in pos for c in x) and E.implies(F, J.T, [pos[c] for c in x])], cols=len(cols), names=cols, sec=round(time.time() - t, 1), bar=round(bar), twin=[(E.text(q, cols, J.T)[0], q.share, q.rows, round(q.bits)) for q in tw], laws=[(sorted(cols[i] for i in q.cols), s, k, q.share, q.rows, round(q.bits), q.level, round(q.wide, 1)) for q, s, k, c in L])
    except Exception: r.update(fail=traceback.format_exc()[-600:])
    return r
if __name__ == "__main__":
    fo = open(out, "a")
    with Pool(int(procs)) as pool:
        for r in pool.imap_unordered(one, sys.argv[4:]): fo.write(json.dumps(r) + "\n"); fo.flush(); print(r["table"], r.get("sec"), len(r.get("laws", [])), r.get("fail", ""), flush=True)
    print("ENGINE DONE", flush=True)
