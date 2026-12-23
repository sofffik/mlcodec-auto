"""Sums with a small third column, and sums that hold on half of the rows: tables on which a reviewer found false exact laws.
python study/small_column.py KIND SEED0 SEED1      KIND: flag (total = b + c + a column of 0 and 1), rare (a third column that is mostly 0), half (b is added on half of the rows)"""
import json, os, sys, warnings
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); warnings.simplefilter("ignore")
import numpy as np, mlcodec_auto as ma

kind, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
for seed in range(a, b):
    g = np.random.default_rng([seed, 5]); n = (100, 300, 2000)[seed % 3]; p = (.1, .3, .5)[seed // 3 % 3]; x, y = g.integers(0, 40, n), g.integers(0, 40, n)
    if kind == "flag": z = (g.random(n) < p) * 1; t = dict(b=x, c=y, flag=z, total=x + y + z)
    elif kind == "rare": z = g.poisson(p / 2, n); t = dict(a=x, b=y, c=z, total=x + y + z)
    else: t = dict(b=x, c=y, total=y + x * (g.random(n) < .5))
    print(json.dumps(dict(kind=kind, seed=seed, n=n, p=p, laws=[(l.formula, round(l.share, 4), l.rows, l.exact) for l in ma.laws(t)])), flush=True)
