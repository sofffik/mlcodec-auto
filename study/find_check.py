"""find() on every array of the three lists: known steps (truth.py part), false finds, bit checks, and learning on half the range."""
import os; exec(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "truth.py")).read())
import numpy as np, json, collections, os
print("module", ma.__file__); c = collections.Counter(); bad = []
for l in ("arrays", "holdout", "holdout3"):
    for m in map(json.loads, open("/content/%s/manifest.jsonl" % l)):
        p = "/content/%s/%s.npy" % (l, m["id"])
        if not os.path.exists(p): continue
        x = np.load(p); g = ma.find(x); ctl = m["group"] in ("control", "near"); k = ("control " if ctl else "") + x.dtype.name
        if g is None: c[k, "none"] += 1; continue
        n, on = g.index(x); ok = g.values(n)[on].tobytes() == x[on].tobytes(); c[k, "exact" if g.exact else "misses"] += 1; c[k, "BAD"] += not ok
        if ctl: print("  found on", m["id"], g.step, g.step_fraction, "%.3f on" % on.mean())
        h = ma.Grid.from_bytes(g.to_bytes()); c["bytes differ"] += h.values(n).tobytes() != g.values(n).tobytes()
        if g.exact and np.isfinite(x).all() and not (np.signbit(x) & (x == 0)).any() and not on.all(): bad.append(m["id"])
        if g.exact and x.dtype == np.float32 and x.size > 4000:                # learn on the lower half of the range, use on all
            u = np.unique(x[np.isfinite(x)]); q = ma.find(u[: u.size // 2]); c["half range: " + ("none" if q is None else "all right" if q.index(u)[1].all() else "misses")] += 1
print(dict(c)); print("exact but not all on:", bad)
