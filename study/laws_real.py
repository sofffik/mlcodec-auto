"""Every table of the three lists (arrays of one dataset with the same rows): which laws hold.   python laws_real.py OUT DIR ... [--only a,b]"""
import collections, json, os, sys, time
import numpy as np, mlcodec_auto as ma
A = sys.argv[1:]; only = A.pop(A.index("--only") + 1).split(",") if "--only" in A else None; A = [a for a in A if a != "--only"]
with open(A[0], "a", encoding="utf8") as o:
    for d in A[1:]:
        g = collections.defaultdict(list)
        for m in map(json.loads, open(os.path.join(d, "manifest.jsonl"), encoding="utf8")): g[m["group"], m["dataset"], int(np.prod(m["shape"]))].append(m["id"])
        for (grp, ds, n), ids in sorted(g.items()):
            if len(ids) < 2 or (only and ds not in only): continue
            r = np.random.default_rng(0); k = np.sort(r.permutation(n)[:60000]) if n > 60000 else np.arange(n)
            t = {i.split(".", 2)[-1]: np.load(os.path.join(d, i + ".npy"), mmap_mode="r").reshape(-1)[k] for i in ids[:24]}
            for shuffled in (0, 1):
                if shuffled: t = {c: v[r.permutation(v.size)] for c, v in t.items()}
                a = time.time(); L = ma.laws(t); s = time.time() - a
                o.write(json.dumps(dict(dataset=ds, group=grp, columns=len(t), rows=int(k.size), shuffled=shuffled, seconds=s, laws=[dict(kind=q.kind, formula=q.formula, share=q.share, rows=q.rows, bits=q.bits) for q in L])) + "\n"); o.flush()
                print("%s %s %d columns %.1f s" % ("SHUFFLED" if shuffled else "TABLE", ds, len(t), s), *("\n    " + str(q) for q in L), flush=True)
print("REAL DONE")
