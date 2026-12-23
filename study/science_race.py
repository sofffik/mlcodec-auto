"""laws() and its rivals on the science tables.   python science_race.py PACKAGE_DIR TOOL TABLE,TABLE..."""
import sys, json, time, os
P, tool, names = sys.argv[1:4]; sys.path[:0] = [P, P + "/study"]; sys.argv = ["race.py", "x"]
exec(open(P + "/study/laws_race.py").read().split("if __name__")[0].replace('"/content/pkg5", "/content/pkg5/study"', "P, P + '/study'"))
truth = json.load(open(P + "/study/science_truth.json")); out = open("/content/sci_%s_%s.jsonl" % (tool, names.split(",")[0]), "w")
def autorelate(t, n):                                   # its own discovery of formulas, as its scripts call it
    raise NotImplementedError
for name in names.split(","):
    d = pd.read_csv("/content/sci/%s.csv" % name, float_precision="round_trip"); t = {c: d[c].to_numpy(float) for c in d.columns}; k = list(t)
    if tool == "ours": f, n = ours, len(d)
    elif tool == "tacle":                               # rows without holes, a small sample: it asks for every row
        g = d.dropna(); g = g if len(g) >= 30 else d.dropna(axis=1, thresh=int(.9 * len(d))).dropna(); g = g.sample(min(120, len(g)), random_state=1); t = {c: g[c].to_numpy(float) for c in g.columns}; f, n = tacle, len(g)
    else: g = d.dropna(axis=1, thresh=int(.5 * len(d))).dropna(); t = {c: g[c].to_numpy(float) for c in g.columns}; f, n = virt, min(len(g), 20000)
    q, s = limit(lambda: f(t, n), 400); L = [] if isinstance(q, str) else [(sorted(a), b) for a, b in q]
    pair = {}                                           # columns that are the same quantity in other units, by the list of known laws and by every tool's own finds alike
    for x in truth[name]:
        if len(x) == 2: pair[x[1]] = x[0]
    one = lambda a: frozenset(pair.get(c, c) for c in a)
    S = {frozenset(a) for a, _ in L}; U = {one(a) for a, _ in L if len(one(a)) > 1}; T = [frozenset(x) for x in truth[name]]
    out.write(json.dumps(dict(table=name, tool=tool, rows=n, cols=len(t), sec=s, fail=q if isinstance(q, str) else None, known=len(T), hit=sum(x in S or (len(x) > 2 and one(x) in U) for x in T), missed=[sorted(x) for x in T if not (x in S or (len(x) > 2 and one(x) in U))], laws=L)) + "\n"); out.flush()
print("SCIENCE DONE")
