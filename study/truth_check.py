"""Do the listed laws hold in the data at all?   python truth_check.py PACKAGE_DIR OUT TABLE.parquet...
Each formula of unseen3_formulas.json is evaluated row by row; the allowance is what the rounding of its columns explains (numerical derivatives). -> share of rows within it"""
import sys, os, json, numpy as np, pandas as pd, warnings; warnings.filterwarnings("ignore")
P, out = sys.argv[1:3]; sys.path[:0] = [P]; from mlcodec_auto import _engine as E, _laws as W
T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "unseen3_formulas.json"), encoding="utf8")); fo = open(out, "w")
for f in sys.argv[3:]:
    n = os.path.basename(f).rsplit(".", 1)[0]; D = pd.read_parquet(f)
    for q in T.get(n, []):
        x = {c: E._codes(W._read(D[c].to_numpy(float))) for c in q["cols"]}; h = {c: W._half(v) for c, v in x.items()}; go = lambda d: np.asarray(eval(q["formula"], {"np": np, "d": d}), float)
        r = go(x); a = sum(np.maximum(np.abs(go({**x, c: x[c] + h[c]}) - r), np.abs(go({**x, c: x[c] - h[c]}) - r)) for c in x); k = np.isfinite(r) & np.isfinite(a); size = 1e-9 * sum(np.abs(v) for v in x.values()); e = np.abs(r[k])
        s = float(np.mean(e <= 1.001 * a[k] + 1e-12 * size[k])) if k.any() else None; fo.write(json.dumps(dict(table=n, cols=q["cols"], rows=int(k.sum()), share=s, wide=float(np.quantile(e / (a[k] + 1e-300), .9)) if k.any() else None)) + "\n"); print(n, q["cols"], int(k.sum()), s and round(s, 3))
