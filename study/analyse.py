"""Tables from the raw results: python analyse.py RAW_DIR [ours]   (dataset = one vote; an array counts by its bits a value)"""
import collections, json, math, os, sys
D = sys.argv[1]; OUR = sys.argv[2] if len(sys.argv) > 2 else "rules"
rd = lambda f: [json.loads(l) for l in open(os.path.join(D, f))] if os.path.exists(os.path.join(D, f)) else []
man = {}
for m in rd("manifest.jsonl"): man[m["id"]] = m
z = collections.defaultdict(dict); bad = []
for r in rd("sizes.jsonl") + rd("alp.jsonl") + rd("trained.jsonl") + rd("trained_idle.jsonl") + rd("mca.jsonl"):
    if r["id"] not in man: continue                                   # trained OpenZL ran twice on lists 1 and 2 (busy, idle machine): the smaller counts
    if "size" in r and r.get("exact"): z[r["id"]][r["codec"]] = min(8 * r["size"] / r["values"], z[r["id"]].get(r["codec"], 1e9))
    else: bad.append((r["codec"], r["id"], r.get("error", "NOT EXACT")[:60]))
for r in rd("breakdown.jsonl"):
    if "rules" in r and r["id"] in man: z[r["id"]].setdefault("rules", r["rules"])
BASE = ["pcodec8", "pcodec12", "openzl", "openzl-trained", "alp", "fpzip", "ndzip", "blosc2", "zstd19", "xz9e"]
ds = collections.defaultdict(list)
for i, m in man.items():
    if OUR in z[i]: ds[(m["group"], m["dataset"])].append(i)
rows = []
for k, ids in ds.items():
    cs = [c for c in BASE if all(c in z[i] for i in ids)]
    mean = {c: sum(z[i][c] for i in ids) / len(ids) for c in cs + [OUR]}
    fixed = min(cs, key=mean.get)                                     # the best single codec for the dataset
    per = sum(min(z[i][c] for c in BASE if c in z[i]) for i in ids) / len(ids)   # the best codec chosen per array
    rows.append((k[0], k[1], len(ids), mean, fixed, mean[OUR] / mean[fixed], mean[OUR] / per))
rows.sort(key=lambda r: r[5])
print("%-8s %-17s %3s %7s | %-14s %7s | ratio  vs per-array best" % ("group", "dataset", "arr", OUR, "best baseline", "bits"))
for g, d, n, m, f, q, q2 in rows: print("%-8s %-17s %3d %7.2f | %-14s %7.2f | %.3f  %.3f" % (g, d, n, m[OUR], f, m[f], q, q2))
for name, sel in (("all real", lambda g: g not in ("control", "near")), ("without weather, astro, medical, lidar", lambda g: g in ("fcb", "sdr", "sensors", "finance")), ("controls", lambda g: g == "control")):
    q = sorted(r[5] for r in rows if sel(r[0]))
    if q: print("%-40s %2d datasets | median %.4f | geometric mean %.4f | better by > 0.5 %%: %d, worse by > 0.5 %%: %d | worst %.3f" % (name, len(q), (q[(len(q) - 1) // 2] + q[len(q) // 2]) / 2, math.exp(sum(map(math.log, q)) / len(q)), sum(x < .995 for x in q), sum(x > 1.005 for x in q), q[-1]))
c = collections.Counter(b[0] + ": " + b[2] for b in bad); print("failed runs:", dict(c))
