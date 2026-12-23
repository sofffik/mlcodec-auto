"""Planted laws (plant.py) against the search.   python plant_run.py KIND ROWS SPOIL SEED0 SEED1"""
import sys, os, time, numpy as np
h = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.dirname(h), h]
from plant import make; from mlcodec_auto import _engine as E, _laws as W
kind, rows, spoil, a, b = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5]); hit = known = extra = noisy = tw = 0; S = []
for seed in range(a, b):
    t, truth = make(seed, rows, spoil, kind); n = list(t); V = np.array([W._read(np.asarray(t[k], float)) for k in n]); H = np.array([W._half(v) for v in V]); q = time.time(); L, bar, tl, J = E.find_laws(V, H, n); S.append(time.time() - q); tw += len(tl); F = [f for f, *_ in L]; pos = {k: i for i, k in enumerate(n)}
    true = [frozenset(pos[c] for c in x) for x in truth]; ok = [x in [f.cols for f in F] or E.implies(F, J.T, x) for x in true]; hit += sum(ok); known += len(true); miss = [x for x, y in zip(truth, ok) if not y]; ex = [(s, "%.2f %d bits l%d" % (f.share, f.bits, f.level)) for f, s, k, c in L if f.cols not in true]
    extra += sum(1 for x in ex if not x[1].endswith("l9")); noisy += sum(1 for x in ex if x[1].endswith("l9"))
    if miss or ex: print("  seed", seed, "missed", miss, "| not planted", ex)
print("%s rows %d spoil %.2f: found %d of %d | not planted: %d exact, %d noisy | on twins %d | %.1f s a table" % (kind, rows, spoil, hit, known, extra, noisy, tw, np.mean(S)))
