"""The families of formulas in plain Python: what mlcodec_auto/_sets.py has to give, only slower"""
from itertools import combinations
import numpy as np

def _near(ids, k, most):
    """k columns out of ids, those within the widest window that gives at most `most` sets"""
    n = len(ids)
    if n < k or most < 1:
        return np.empty((0, k), int)
    from math import comb
    count = lambda w: sum(comb(min(w, n - 1 - i), k - 1) for i in range(n)); w = n - 1
    while w > k - 1 and count(w) > most:
        w = int(w * 0.9) if w > 10 else w - 1
    C = np.array([(i,) + q for i in range(n) for q in combinations(range(i + 1, min(n, i + w + 1)), k - 1)][: int(most)], int).reshape(-1, k)
    return np.array(ids)[C]


def _families(T, live, budget):
    """yields (list of atoms, sets of atom numbers, constants for the +-1 screen or None)"""
    def pack(sets):
        num = {}; S = [[num.setdefault(a, len(num)) for a in s] for s in sets]; return list(num), np.array(S, np.int32).reshape(len(S), len(S[0]) if S else 2)
    def unary(i):
        m = ["id", "log", "sq", "inv", "isq"]; lo, top = np.nanmin(T.V[i]), T.cache[i, "top"]
        return m + (["sqrt"] if lo >= 0 else []) + (["exp"] if 0.5 < top < 300 else []) + (["sin", "cos"] if T.unit[i] else [])
    one = lambda i, m="id": ((i, m),)
    pr = lambda i, j: ((i, "id"), (j, "id")); ra = lambda i, j: ((i, "id"), (j, "inv")); U = {i: unary(i) for i in live}
    P = _near(live, 2, budget / 60); L3 = [0.0, np.log(100), -np.log(100)]
    yield pack([(one(i), one(j)) for i, j in P]) + ([0.0],)
    yield pack([(one(i, a), one(j, b)) for i, j in P for a in U[i] for b in U[j] if (a, b) not in (("id", "id"), ("inv", "log"), ("log", "inv"))]) + (None,)
    for m, c in (("id", [0.0]), ("log", L3), ("sq", [0.0]), ("inv", [0.0])):
        yield pack([tuple(one(i, m) for i in s) for s in _near(live, 3, budget)]) + (c,)
    small = set(i for i in live if T.unit[i]); opt = {i: ["log"] + (["lsin", "lcos", "ltan"] if i in small else []) + (["lsinh"] if i in small and T.cache[i, "top"] < 20 else []) for i in live}
    C = _near(live, 3, budget / 25)
    yield pack([(one(i, a), one(j, b), one(l, c)) for i, j, l in C for a in opt[i] for b in opt[j] for c in opt[l] if (a, b, c) != ("log",) * 3]) + (None,)
    def turns(s): return [(s[r],) + tuple(q for t, q in enumerate(s) if t != r) for r in range(len(s))]
    yield pack([q for s in C for z, x, y in turns(s) for q in [(one(x), one(z, m), one(y)) for m in U[z] if m != "id"] + [(one(x, "log"), one(y, "log"), one(z))]]) + (None,)
    three = []
    for s in C:
        for y, a, b in turns(s):
            for p in (pr(a, b), ra(a, b), ra(b, a)):
                three += [(one(y), p), (one(a), p, one(y)), (one(b), p, one(y))]
    yield pack([(one(y, m), ((a, "sq"), (b, "isq"))) for m in ("sq", "isq") for s in C for y, a, b in [q for t in turns(s) for q in (t, (t[0], t[2], t[1]))]]) + ([1.0, -1.0],)
    yield pack([q for q in three if len(q) == 2]) + ([0.0, 1.0, -1.0],)
    yield pack([q for q in three if len(q) == 3]) + ([0.0],)
    yield pack([(one(j, q), one(i, a), one(i, b)) for i0, j0 in P for i, j in ((i0, j0), (j0, i0)) for a, b in combinations(U[i], 2) for q in ("id", "log") if not (q == "log" and i > j)]) + (None,)
    for m, c in (("id", [0.0]), ("log", L3), ("sq", [0.0])):
        yield pack([tuple(one(i, m) for i in s) for s in _near(live, 4, budget)]) + (c,)
    four = []
    for s in _near(live, 4, budget / 42):
        for y, a, b, c in turns(s):
            for x, v, w in ((a, b, c), (b, a, c), (c, a, b)):
                four += [(one(y), one(x), pr(v, w)), (one(y), one(x), ra(v, w)), (one(y), one(x), ra(w, v)), (one(y), pr(x, v), pr(x, w)), (one(y), ra(v, x), ra(w, x))]
    yield pack(four) + ([0.0],)


