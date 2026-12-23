"""laws() on the Real-AR benchmark of Auto-Relate (arXiv 2606.07060): 876 spreadsheet tables with labelled formulas.   python laws_bench_ar.py PART PARTS [SECONDS RESULT.jsonl...]
With results given, only the tables that ran out of time there are run again, with the new limit."""
import sys, json, time, zipfile, signal
import os; sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__)))]
import numpy as np, pandas as pd, mlcodec_auto as ma
def stop(*a): raise TimeoutError
signal.signal(signal.SIGALRM, stop)
part, parts = int(sys.argv[1]), int(sys.argv[2]); z = zipfile.ZipFile("/content/ar_data/datasets/AR.zip"); limit = int(sys.argv[3]) if len(sys.argv) > 3 else 60
old = [json.loads(l) for f in sys.argv[4:] for l in open(f)]; again = {(r["table"], r["kind"], r["rows"], json.dumps(r["truth"])) for r in old if r["fail"] == "time"}; out = open("/content/ar_%s%d.jsonl" % ("again_" if old else "", part), "w")
G = sorted(x[:-len("ground_truth.csv")] for x in z.namelist() if x.endswith("ground_truth.csv"))
n = -1
for d in G if old else G[part::parts]:
    g = pd.read_csv(z.open(d + "ground_truth.csv")); T = [(sorted({str(r[c]) for c in ("col1", "col2", "col3", "col4") if r[c] == r[c]}), r["sample_type"], str(r["formula"])) for _, r in g.iterrows()]
    for kind in ("clean_data", "dirty_data_mix_0.1"):
        if old:
            f = pd.read_csv(z.open(d + kind + ".csv"), low_memory=False)
            if (d[:40], kind, len(f), json.dumps(json.loads(json.dumps(T)))) not in again: continue
            n += 1
            if n % parts != part: continue
        t0 = time.time(); fail = None; L = []; t = {}
        try:
            signal.alarm(limit); f = pd.read_csv(z.open(d + kind + ".csv"), low_memory=False)
            t = {str(c): pd.to_numeric(f[c], errors="coerce").to_numpy(float) for c in f.columns}; t = {c: v for c, v in t.items() if np.isfinite(v).mean() > .5}
            L = ma.laws(t)
        except TimeoutError: fail = "time"
        except Exception as e: fail = "%s %s" % (type(e).__name__, str(e)[:80])
        finally: signal.alarm(0)
        out.write(json.dumps(dict(table=d[:40], kind=kind, rows=len(f), cols=len(t), sec=time.time() - t0, fail=fail, truth=T, laws=[(sorted(set(l.inputs) | {l.target}), l.formula, l.share) for l in L])) + "\n"); out.flush()
print("ARB DONE")
