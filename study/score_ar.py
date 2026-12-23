"""Scores laws_bench_ar.py output against the labels of the Real-AR benchmark (P = a true relation, N = an accidental one).   python score_ar.py RESULT.jsonl..."""
import json, sys, collections
A = [json.loads(l) for f in sys.argv[1:] for l in open(f)]
for kind in sorted({r["kind"] for r in A}):
    tp = fp = fn = other = eq = 0; L = [r for r in A if r["kind"] == kind]
    for r in L:
        P, N, S = {frozenset(t[0]) for t in r["truth"] if t[1] == "P"}, {frozenset(t[0]) for t in r["truth"] if t[1] != "P"}, {frozenset(q[0]) for q in r["laws"]}
        to = {}                                                # columns reported as equal: a law on one of them is the law on the other
        one = lambda c: c if to.get(c, c) == c else one(to[c])
        for q in r["laws"]:
            a, _, b = q[1].partition(" = ")
            if len(q[0]) == 2 and {a, b} == set(q[0]): to[one(b)] = one(a)
        E = {frozenset(map(one, x)) for x in S}; eq += sum(x not in S and len(set(map(one, x))) > 1 and frozenset(map(one, x)) in E for x in P)
        tp += len(P & S); fn += len(P - S); fp += len(N & S); other += len(S - P - N)
    print("%s: %d tables, %d of %d labelled laws found (recall %.3f), %d accidental ones taken for laws (precision on labelled %.3f), %d more found on a column reported as equal, %d reports on column sets without a label; failed: %s" % (kind, len(L), tp, tp + fn, tp / max(tp + fn, 1), fp, tp / max(tp + fp, 1), eq, other, dict(collections.Counter(str(r["fail"])[:60] for r in L if r["fail"]))))
