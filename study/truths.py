"""The laws known for a table: from the lists written by hand, or, for the Our World in Data tables, from the names of the columns"""
import json, os
here = os.path.dirname(os.path.abspath(__file__)); T = {}
for f in ("science_truth.json", "big_truth.json", "unseen_truth.json", "unseen2_truth.json", "unseen3_truth.json"): T.update(json.load(open(os.path.join(here, f))))
def known(name, cols):
    t = T.get(name) or []
    if t != "names": return [x for x in t if all(c in cols for c in x)]
    out = []
    for c in cols:                                            # X_per_million = X / population * 1e6, X_per_gdp = X / gdp
        for end, by in (("_per_million", "population"), ("_per_thousand", "population"), ("_per_hundred", "population"), ("_per_capita", "population"), ("_per_gdp", "gdp")):
            x = c[:-len(end)] if c.endswith(end) else None
            for q in (x, x + "_consumption" if x else None, "total_" + x if x else None):
                if q in cols and by in cols: out.append([c, q, by]); break
    return out
