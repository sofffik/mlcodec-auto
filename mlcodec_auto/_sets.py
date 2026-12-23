"""The sets of terms the search tries, family by family, as arrays. tests/families_plain.py says the same in a few plain lines; tests/test_same.py compares the two."""
from itertools import combinations
from math import comb

import numpy as np


FUNCS = (
    "id", "log", "sq", "inv", "isq", "sqrt", "exp", "sin", "cos",
    "lsin", "lcos", "ltan", "lsinh",
)
FIDX = {name: i for i, name in enumerate(FUNCS)}
ID, LOG, SQ, INV, ISQ = 0, 1, 2, 3, 4


def _near(ids, k, most):
    """k columns out of ids, those within the widest window that gives at most `most` sets"""
    n = len(ids)
    if n < k or most < 1:
        return np.empty((0, k), int)
    count = lambda w: sum(comb(min(w, n - 1 - i), k - 1) for i in range(n))
    w = n - 1
    while w > k - 1 and count(w) > most:
        w = int(w * 0.9) if w > 10 else w - 1

    if k == 1:
        C = np.arange(n, dtype=np.int64).reshape(n, 1)[:int(most)]
        return np.array(ids)[C]

    offs = np.array(list(combinations(range(1, w + 1), k - 1)), dtype=np.int64)
    i = np.arange(n, dtype=np.int64)
    mask = (i[:, None] + offs[:, -1][None, :]) < n
    ii = np.broadcast_to(i[:, None], mask.shape)[mask]
    oo = np.broadcast_to(offs[None, :, :], (n, offs.shape[0], k - 1))[mask]
    C = np.empty((ii.shape[0], k), dtype=np.int64)
    C[:, 0] = ii
    C[:, 1:] = ii[:, None] + oo
    C = C[:int(most)]
    return np.array(ids)[C]


def _families(T, live, budget):
    """yields (list of atoms, sets of atom numbers, constants for the +-1 screen or None)"""
    live = list(live)
    ncols_total = int(T.V.shape[0])
    live_arr = np.asarray(live, dtype=np.int64)
    L = len(live)
    base = 13 * L
    table_size = base * (base + 1)

    max_col = max([ncols_total] + ([max(live) + 1] if L else []))
    pos_lookup = np.full(max_col, -1, dtype=np.int64)
    if L:
        pos_lookup[live_arr] = np.arange(L)

    def to_pos(cols):
        return pos_lookup[cols].astype(np.int32)

    def pack_codes(codes):
        if codes.size == 0:
            return [], np.empty((0, 2), np.int32)
        flat = np.ascontiguousarray(codes, dtype=np.int32).reshape(-1)
        flags = np.zeros(table_size, dtype=bool)
        flags[flat] = True
        counts = np.cumsum(flags, dtype=np.int32)
        S = (counts[flat] - 1).reshape(codes.shape)
        used = np.flatnonzero(flags)
        atoms = []
        for c in used.tolist():
            if c < base:
                atoms.append(((int(live_arr[c // 13]), FUNCS[c % 13]),))
            else:
                low = c % base
                hi = c // base - 1
                atoms.append((
                    (int(live_arr[low // 13]), FUNCS[low % 13]),
                    (int(live_arr[hi // 13]), FUNCS[hi % 13]),
                ))
        return atoms, S

    def make_option_matrix(lists, width):
        mat = np.full((L, width), -1, dtype=np.int16)
        for p, lst in enumerate(lists):
            if lst:
                mat[p, :len(lst)] = lst
        return mat

    def unary_names(i):
        m = ["id", "log", "sq", "inv", "isq"]
        lo, top = np.nanmin(T.V[i]), T.cache[i, "top"]
        if lo >= 0:
            m.append("sqrt")
        if 0.5 < top < 300:
            m.append("exp")
        if T.unit[i]:
            m += ["sin", "cos"]
        return m

    U_idx = [[FIDX[name] for name in unary_names(int(c))] for c in live]
    A = make_option_matrix(U_idx, 9)

    L3 = [0.0, np.log(100), -np.log(100)]
    # ---- 1
    P = _near(live, 2, budget / 60)
    Ppos = to_pos(P).reshape(-1, 2)

    yield pack_codes((Ppos * 13).astype(np.int32)) + ([0.0],)

    # ---- 2
    Rp = Ppos.shape[0]
    fi = A[Ppos[:, 0]] if Rp else np.full((0, 9), -1, np.int16)
    fj = A[Ppos[:, 1]] if Rp else np.full((0, 9), -1, np.int16)
    valid = (fi >= 0)[:, :, None] & (fj >= 0)[:, None, :]
    excl = (
        ((fi == ID)[:, :, None] & (fj == ID)[:, None, :])
        | ((fi == INV)[:, :, None] & (fj == LOG)[:, None, :])
        | ((fi == LOG)[:, :, None] & (fj == INV)[:, None, :])
    )
    valid &= ~excl
    code_a = (Ppos[:, 0] * 13).astype(np.int32)[:, None, None] + fi.astype(np.int32)[:, :, None]
    code_b = (Ppos[:, 1] * 13).astype(np.int32)[:, None, None] + fj.astype(np.int32)[:, None, :]
    ca = np.broadcast_to(code_a, valid.shape)[valid]
    cb = np.broadcast_to(code_b, valid.shape)[valid]
    codes = np.stack((ca, cb), axis=1) if ca.size else np.empty((0, 2), np.int32)
    yield pack_codes(codes) + (None,)

    # ---- 3..6
    C3pos = to_pos(_near(live, 3, budget)).reshape(-1, 3)
    for m, c in (("id", [0.0]), ("log", L3), ("sq", [0.0]), ("inv", [0.0])):
        codes = (C3pos * 13 + FIDX[m]).astype(np.int32)
        yield pack_codes(codes) + (c,)

    # ---- 7
    small = set(i for i in live if T.unit[i])
    opt_idx = []
    for i in live:
        o = ["log"]
        if i in small:
            o += ["lsin", "lcos", "ltan"]
            if T.cache[i, "top"] < 20:
                o += ["lsinh"]
        opt_idx.append([FIDX[n] for n in o])
    O = make_option_matrix(opt_idx, 5)

    Cpos = to_pos(_near(live, 3, budget / 25)).reshape(-1, 3)
    B = O[Cpos] if Cpos.shape[0] else np.full((0, 3, 5), -1, np.int16)
    fi = B[:, 0, :]
    fj = B[:, 1, :]
    fl = B[:, 2, :]
    valid = (
        (fi >= 0)[:, :, None, None]
        & (fj >= 0)[:, None, :, None]
        & (fl >= 0)[:, None, None, :]
    )
    log_all = (
        (fi == LOG)[:, :, None, None]
        & (fj == LOG)[:, None, :, None]
        & (fl == LOG)[:, None, None, :]
    )
    valid &= ~log_all
    c0base = (Cpos[:, 0] * 13).astype(np.int32)[:, None, None, None]
    c1base = (Cpos[:, 1] * 13).astype(np.int32)[:, None, None, None]
    c2base = (Cpos[:, 2] * 13).astype(np.int32)[:, None, None, None]
    c0 = np.broadcast_to(c0base + fi.astype(np.int32)[:, :, None, None], valid.shape)[valid]
    c1 = np.broadcast_to(c1base + fj.astype(np.int32)[:, None, :, None], valid.shape)[valid]
    c2 = np.broadcast_to(c2base + fl.astype(np.int32)[:, None, None, :], valid.shape)[valid]
    if c0.size:
        codes = np.stack((c0, c1, c2), axis=1)
    else:
        codes = np.empty((0, 3), np.int32)
    yield pack_codes(codes) + (None,)

    # ---- 8
    TURNS3 = np.array([[0, 1, 2], [1, 0, 2], [2, 0, 1]])
    Tpos = Cpos[:, TURNS3]  # M, turn, (z, x, y)
    Z = Tpos[:, :, 0].reshape(-1)
    X = Tpos[:, :, 1].reshape(-1)
    Y = Tpos[:, :, 2].reshape(-1)
    R = Z.shape[0]
    Um = np.full((L, 8), -1, dtype=np.int16)
    for p, lst in enumerate(U_idx):
        rem = [f for f in lst if f != ID]
        if rem:
            Um[p, :len(rem)] = rem
    mf = Um[Z] if R else np.full((0, 8), -1, np.int16)
    full = np.empty((R, 9, 3), dtype=np.int32)
    x13 = (X * 13).astype(np.int32)
    y13 = (Y * 13).astype(np.int32)
    z13 = (Z * 13).astype(np.int32)
    full[:, :8, 0] = x13[:, None]
    full[:, :8, 1] = z13[:, None] + mf.astype(np.int32)
    full[:, :8, 2] = y13[:, None]
    full[:, 8, 0] = x13 + LOG
    full[:, 8, 1] = y13 + LOG
    full[:, 8, 2] = z13
    valid8 = np.ones((R, 9), dtype=bool)
    valid8[:, :8] = mf >= 0
    codes = full[valid8] if R else np.empty((0, 3), np.int32)
    yield pack_codes(codes) + (None,)

    # ---- 9
    T3 = Cpos[:, TURNS3]  # M, turn, (y, a, b)
    M = Cpos.shape[0]
    y0 = T3[:, :, 0]
    a0 = T3[:, :, 1]
    b0 = T3[:, :, 2]
    YY = np.repeat(y0[:, :, None], 2, axis=2).reshape(-1)
    AA = np.stack((a0, b0), axis=2).reshape(-1)
    BB = np.stack((b0, a0), axis=2).reshape(-1)
    parts = []
    for mname in ("sq", "isq"):
        fm = FIDX[mname]
        cm = np.empty((YY.shape[0], 2), dtype=np.int32)
        cm[:, 0] = YY * 13 + fm
        cm[:, 1] = (AA * 13 + SQ) + base * (1 + BB * 13 + ISQ)
        parts.append(cm)
    codes = np.concatenate(parts, axis=0)
    yield pack_codes(codes) + ([1.0, -1.0],)

    # ---- 10 and 11 (from "three")
    if M:
        Y = T3[:, :, 0]
        Aa = T3[:, :, 1]
        Bb = T3[:, :, 2]
        p0 = (Aa * 13 + ID) + base * (1 + Bb * 13 + ID)
        p1 = (Aa * 13 + ID) + base * (1 + Bb * 13 + INV)
        p2 = (Bb * 13 + ID) + base * (1 + Aa * 13 + INV)
        Pcodes = np.stack((p0, p1, p2), axis=2).astype(np.int32)
        codes10 = np.empty((M, 3, 3, 2), dtype=np.int32)
        codes10[:, :, :, 0] = (Y * 13)[:, :, None]
        codes10[:, :, :, 1] = Pcodes
        codes10 = codes10.reshape(-1, 2)
    else:
        codes10 = np.empty((0, 2), np.int32)
    yield pack_codes(codes10) + ([0.0, 1.0, -1.0],)

    if M:
        codes11 = np.empty((M, 3, 3, 2, 3), dtype=np.int32)
        codes11[:, :, :, 0, 0] = (Aa * 13)[:, :, None]
        codes11[:, :, :, 1, 0] = (Bb * 13)[:, :, None]
        codes11[:, :, :, :, 1] = Pcodes[:, :, :, None]
        codes11[:, :, :, :, 2] = (Y * 13)[:, :, None, None]
        codes11 = codes11.reshape(-1, 3)
    else:
        codes11 = np.empty((0, 3), np.int32)
    yield pack_codes(codes11) + ([0.0],)

    # ---- 12
    comb_a = np.full((L, 36), -1, dtype=np.int16)
    comb_b = np.full((L, 36), -1, dtype=np.int16)
    for p, lst in enumerate(U_idx):
        for qi, (fa, fb) in enumerate(combinations(lst, 2)):
            comb_a[p, qi] = fa
            comb_b[p, qi] = fb
    orient = np.empty((Rp, 2, 2), dtype=np.int32)
    if Rp:
        orient[:, 0, 0] = Ppos[:, 0]
        orient[:, 0, 1] = Ppos[:, 1]
        orient[:, 1, 0] = Ppos[:, 1]
        orient[:, 1, 1] = Ppos[:, 0]
    flatP = orient.reshape(-1, 2)
    S12 = flatP.shape[0]
    pi = flatP[:, 0]
    pj = flatP[:, 1]
    if S12:
        fa = comb_a[pi]
        fb = comb_b[pi]
        validC = fa >= 0
        log_allowed = live_arr[pi] <= live_arr[pj]
        codes12 = np.empty((S12, 36, 2, 3), dtype=np.int32)
        qf = np.array([ID, LOG], dtype=np.int32)
        codes12[:, :, :, 0] = (pj * 13).astype(np.int32)[:, None, None] + qf[None, None, :]
        codes12[:, :, :, 1] = (pi * 13).astype(np.int32)[:, None, None] + fa.astype(np.int32)[:, :, None]
        codes12[:, :, :, 2] = (pi * 13).astype(np.int32)[:, None, None] + fb.astype(np.int32)[:, :, None]
        valid12 = np.empty((S12, 36, 2), dtype=bool)
        valid12[:, :, 0] = validC
        valid12[:, :, 1] = validC & log_allowed[:, None]
        codes12 = codes12[valid12]
    else:
        codes12 = np.empty((0, 3), np.int32)
    yield pack_codes(codes12) + (None,)

    # ---- 13..15
    C4pos = to_pos(_near(live, 4, budget)).reshape(-1, 4)
    for m, c in (("id", [0.0]), ("log", L3), ("sq", [0.0])):
        codes = (C4pos * 13 + FIDX[m]).astype(np.int32)
        yield pack_codes(codes) + (c,)

    # ---- 16
    Spos = to_pos(_near(live, 4, budget / 42)).reshape(-1, 4)
    M4 = Spos.shape[0]
    if M4:
        IDX4 = np.array([
            [0, 1, 2, 3],
            [1, 0, 2, 3],
            [2, 0, 1, 3],
            [3, 0, 1, 2],
        ])
        T4 = Spos[:, IDX4]  # M4, turn, (y, a, b, c)
        Y = T4[:, :, 0]
        Aa = T4[:, :, 1]
        Bb = T4[:, :, 2]
        Cc = T4[:, :, 3]
        X = np.stack((Aa, Bb, Cc), axis=2)
        V = np.stack((Bb, Aa, Aa), axis=2)
        W = np.stack((Cc, Cc, Bb), axis=2)
        Y13 = (Y * 13).astype(np.int32)
        X13 = (X * 13).astype(np.int32)
        V13 = (V * 13).astype(np.int32)
        W13 = (W * 13).astype(np.int32)
        codes4 = np.empty((M4, 4, 3, 5, 3), dtype=np.int32)
        codes4[:, :, :, 0, 0] = Y13[:, :, None]
        codes4[:, :, :, 0, 1] = X13
        codes4[:, :, :, 0, 2] = V13 + base * (1 + W13 + ID)
        codes4[:, :, :, 1, 0] = Y13[:, :, None]
        codes4[:, :, :, 1, 1] = X13
        codes4[:, :, :, 1, 2] = V13 + base * (1 + W13 + INV)
        codes4[:, :, :, 2, 0] = Y13[:, :, None]
        codes4[:, :, :, 2, 1] = X13
        codes4[:, :, :, 2, 2] = W13 + base * (1 + V13 + INV)
        codes4[:, :, :, 3, 0] = Y13[:, :, None]
        codes4[:, :, :, 3, 1] = X13 + base * (1 + V13 + ID)
        codes4[:, :, :, 3, 2] = X13 + base * (1 + W13 + ID)
        codes4[:, :, :, 4, 0] = Y13[:, :, None]
        codes4[:, :, :, 4, 1] = V13 + base * (1 + X13 + INV)
        codes4[:, :, :, 4, 2] = W13 + base * (1 + X13 + INV)
        codes4 = codes4.reshape(-1, 3)
    else:
        codes4 = np.empty((0, 3), np.int32)
    yield pack_codes(codes4) + ([0.0],)

