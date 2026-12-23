"""Real-AR results without the labels and table names of the benchmark, which are not ours to pass on: one line of counts per table.
    python ar_counts.py RESULT.jsonl... > COUNTS.jsonl          (score_ar.py prints the sums from the full results)"""
import json, sys
for f in sys.argv[1:]:
    for l in open(f, encoding="utf8"):
        r = json.loads(l); P, N = ({frozenset(t[0]) for t in r["truth"] if (t[1] == "P") == k} for k in (True, False)); S = {frozenset(q[0]) for q in r["laws"]}
        print(json.dumps(dict(kind=r["kind"], rows=r["rows"], cols=r["cols"], sec=round(r["sec"], 2), fail=r["fail"], labelled=len(P), found=len(P & S), accidental=len(N), taken=len(N & S), unlabelled=len(S - P - N))))
