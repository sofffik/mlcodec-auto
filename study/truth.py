import json, numpy as np, mlcodec_auto as ma
ok = n = 0
for l in open("/content/arrays/manifest.jsonl"):
    r = json.loads(l)
    if not r.get("truth"): continue
    t = r["truth"]; st = t["step"] if isinstance(t, dict) else t
    x = np.load("/content/arrays/%s.npy" % r["id"]); f = ma.find(x); a = ma.analyze(x); n += 1
    q = None if f is None else f["step"] / st; m = None if a.step is None else a.step / st
    good = q is not None and abs(q - 1) < 1e-6; ok += good
    if not good or m is None or abs(m - 1) > 1e-6: print(r["id"], "find", q, "analyze", a.kind, m, "spacing/step", float(np.spacing(np.abs(x[np.isfinite(x)]).max())) / st)
print("TRUTH", ok, "of", n)
