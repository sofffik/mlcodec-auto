"""The numbers of docs/RESULTS_CODING.md that are not in the tables of analyse.py: by array, by kinship of the lists, sign tests.
    python study/summary.py            (reads results/, prints)

KIN: datasets of list 3 that have a close relative (same kind of source and field) in lists 1 or 2, by the reviewer's judgement."""
import collections, json, os
from math import comb, exp, log
from statistics import median
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")
BASE = ["pcodec8", "pcodec12", "openzl", "openzl-trained", "alp", "fpzip", "ndzip", "blosc2", "zstd19", "xz9e"]
KIN = {"fastText", "GEOFON", "ESC-50", "ViT-weights", "BIDMC", "apnea-ecg", "MAGIC", "Beijing-air", "ASOS-metar"}
rd = lambda *p: [json.loads(l) for l in open(os.path.join(R, *p), encoding="utf8")] if os.path.exists(os.path.join(R, *p)) else []


def load(d, ours):
    """array -> codec -> bits a value; where a baseline was run twice (trained OpenZL), the smaller result"""
    man = {m["id"]: m for m in rd(d, "manifest.jsonl")}; z = collections.defaultdict(dict)
    for f in ("sizes", "alp", "trained", "trained_recheck", "trained_idle"):
        for r in rd(d, f + ".jsonl"):
            if "size" in r and r.get("exact") and r["id"] in man: b = 8 * r["size"] / r["values"]; q = z[r["id"]]; q[r["codec"]] = min(b, q.get(r["codec"], b))
    for r in rd(*ours):
        if r.get("exact") and r["id"] in man: z[r["id"]]["mca"] = 8 * r["size"] / r["values"]
    return man, z


def line(name, q):
    w, l = sum(x < .995 for x in q), sum(x > 1.005 for x in q); n = w + l
    p = min(1, 2 * sum(comb(n, k) for k in range(max(w, l), n + 1)) / 2 ** n) if n else 1
    print("%-46s n %3d median %.4f geo %.4f better %d worse %d worst %.3f sign p %.2g" % (name, len(q), median(q), exp(sum(map(log, q)) / len(q)), w, l, max(q), p))


for title, d, ours in (("list 1 first freeze", "dev", ("dev", "mca.jsonl")), ("list 1 now", "dev", ("after_fix", "dev_mca.jsonl")), ("list 2 first freeze", "heldout", ("heldout", "mca.jsonl")),
                       ("list 2 now", "heldout", ("after_fix", "list2_mca.jsonl")), ("list 3 second freeze", "list3", ("list3", "mca.jsonl")), ("list 3 now", "list3", ("after_fix", "list3_mca.jsonl"))):
    man, z = load(d, ours); ds = collections.defaultdict(list)
    for i, m in man.items():
        if "mca" in z[i]: ds[(m["group"], m["dataset"])].append(i)
    q = {}
    for k, ids in ds.items():
        cs = [c for c in BASE if all(c in z[i] for i in ids)]; q[k] = sum(z[i]["mca"] for i in ids) / min(sum(z[i][c] for i in ids) for c in cs)
    real = {k: v for k, v in q.items() if k[0] not in ("control", "near")}
    line(title + ", datasets", list(real.values()))
    a = {i: z[i]["mca"] / min(z[i][c] for c in BASE if c in z[i]) for i, m in man.items() if m["group"] not in ("control", "near") and "mca" in z[i]}
    line(title + ", arrays, best codec of each", list(a.values()))
    print("     worst arrays:", "; ".join("%s %.2f" % (i, v) for i, v in sorted(a.items(), key=lambda t: -t[1])[:6]))
    if "now" in title or d != "dev": print("     worst datasets:", "; ".join("%s %.3f" % (k[1], v) for k, v in sorted(real.items(), key=lambda t: -t[1])[:5]))
    if d == "list3": line("     with a relative in lists 1-2", [v for k, v in real.items() if k[1] in KIN]); line("     without", [v for k, v in real.items() if k[1] not in KIN])
    if d == "dev": print("     controls:", "; ".join("%s %.4f" % (k[1], v) for k, v in q.items() if k[0] in ("control", "near")))
