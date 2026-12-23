"""Generate test tables with planted formulas and score discovered laws."""

import numpy as np
import pandas as pd


def _sig_decimals(values, sig):
    """Decimals needed so typical nonzero magnitude keeps about sig significant digits."""
    a = np.abs(np.asarray(values, dtype=np.float64))
    a = a[a > 0]
    if a.size == 0:
        return 3
    med = float(np.median(a))
    return int(sig - 1 - np.floor(np.log10(med)))


def _base_column(rng, rows):
    """Draw and round one random base column; return values, decimals, and kind."""
    kind = ["uniform", "normal", "lognormal", "integers", "exponential", "angle"][
        int(rng.integers(6))
    ]
    scale = 10.0 ** rng.uniform(-1.0, 3.0)
    if kind == "uniform":
        vals = rng.uniform(0.0, 1.0, rows) * scale
    elif kind == "normal":
        vals = rng.normal(0.0, 1.0, rows) * scale
    elif kind == "lognormal":
        vals = rng.lognormal(0.0, 1.0, rows) * scale
    elif kind == "integers":
        hi = max(10, int(round(100.0 * scale)))
        vals = rng.integers(0, hi, rows).astype(np.float64)
    elif kind == "exponential":
        vals = rng.exponential(1.0, rows) * scale
    else:
        vals = rng.uniform(-1.4, 1.4, rows)

    if kind == "integers":
        decimals = 0
        vals = np.round(vals, 0)
    else:
        drawn = int(rng.integers(1, 6))
        need = _sig_decimals(vals, 3)
        decimals = int(np.clip(max(drawn, need), 1, 5))
        vals = np.round(vals, decimals)
    return vals.astype(np.float64), decimals, kind


def _apply_law(kind, params, args):
    """Evaluate a planted law kind on input arrays."""
    a = args[0] if len(args) > 0 else None
    b = args[1] if len(args) > 1 else None
    c = args[2] if len(args) > 2 else None
    if kind == 0:
        return a + b
    if kind == 1:
        return a + b + c
    if kind == 2:
        return a - b
    if kind == 3:
        return a - b + c
    if kind == 4:
        return a * b
    if kind == 5:
        return a * b * c
    if kind == 6:
        return a / b
    if kind == 7:
        return params[0] * a
    if kind == 8:
        return a * params[0] + params[1]
    if kind == 9:
        return params[0] * a * (b ** 2)
    if kind == 10:
        return 100.0 * (a - b) / b
    if kind == 11:
        return a * (b - c)
    if kind == 12:
        return a * b + c
    if kind == 13:
        return np.log10(a)
    if kind == 14:
        return np.sqrt(a ** 2 + b ** 2)
    if kind == 15:
        return np.sqrt(a ** 2 + b ** 2 + c ** 2)
    if kind == 16:
        return params[0] * (a ** 1.5)
    if kind == 17:
        return a * np.cos(b)
    if kind == 18:
        return a * np.sin(b)
    if kind == 19:
        return a + 5.0 * np.log10(b) - 5.0
    if kind == 20:
        return args[0] + args[1] + args[2] + args[3] + args[4]
    raise ValueError("unknown law kind")


def _draw_law(rng, base_vals, base_kinds, used_sets, rows):
    """Draw one random law and return its record, or None if it must be skipped."""
    n = len(base_vals)
    kind = int(rng.integers(21))
    positive = [i for i, v in enumerate(base_vals) if np.all(v > 0)]
    angles = [i for i, k in enumerate(base_kinds) if k == "angle"]

    def pick(m, pool=None):
        """Pick m distinct indices from a pool, or return None if too small."""
        pool = list(range(n) if pool is None else pool)
        if len(pool) < m:
            return None
        return [int(i) for i in rng.choice(pool, size=m, replace=False)]

    def k4():
        """Return a random four-digit positive constant."""
        return float(rng.integers(1000, 10000))

    params = ()
    if kind == 0:
        idx = pick(2)
        if idx is None:
            return None
        inputs = idx
    elif kind == 1:
        idx = pick(3)
        if idx is None:
            return None
        inputs = idx
    elif kind == 2:
        idx = pick(2)
        if idx is None:
            return None
        inputs = idx
    elif kind == 3:
        idx = pick(3)
        if idx is None:
            return None
        inputs = idx
    elif kind == 4:
        idx = pick(2)
        if idx is None:
            return None
        inputs = idx
    elif kind == 5:
        idx = pick(3)
        if idx is None:
            return None
        inputs = idx
    elif kind == 6:
        idx = pick(2)
        if idx is None:
            return None
        inputs = idx
    elif kind == 7:
        idx = pick(1)
        if idx is None:
            return None
        inputs = idx
        params = (k4(),)
    elif kind == 8:
        idx = pick(1)
        if idx is None:
            return None
        inputs = idx
        params = (k4(), float(rng.integers(-9999, 10000)))
    elif kind == 9:
        idx = pick(2)
        if idx is None:
            return None
        inputs = idx
        params = (k4(),)
    elif kind == 10:
        idx = pick(2)
        if idx is None:
            return None
        inputs = idx
    elif kind == 11:
        idx = pick(3)
        if idx is None:
            return None
        inputs = idx
    elif kind == 12:
        idx = pick(3)
        if idx is None:
            return None
        inputs = idx
    elif kind == 13:
        if not positive:
            return None
        inputs = [int(rng.choice(positive))]
    elif kind == 14:
        idx = pick(2)
        if idx is None:
            return None
        inputs = idx
    elif kind == 15:
        idx = pick(3)
        if idx is None:
            return None
        inputs = idx
    elif kind == 16:
        if not positive:
            return None
        inputs = [int(rng.choice(positive))]
        params = (k4(),)
    elif kind in (17, 18):
        if not angles:
            return None
        t = int(rng.choice(angles))
        others = [i for i in range(n) if i != t]
        if not others:
            return None
        a = int(rng.choice(others))
        inputs = [a, t]
    elif kind == 19:
        if not positive or n < 2:
            return None
        b = int(rng.choice(positive))
        others = [i for i in range(n) if i != b]
        a = int(rng.choice(others))
        inputs = [a, b]
    else:  # kind == 20, sum of 5
        idx = pick(5)
        if idx is None:
            return None
        inputs = idx

    key = frozenset(inputs)
    if key in used_sets:
        return None
    with np.errstate(all="ignore"):
        raw = _apply_law(kind, params, [base_vals[i] for i in inputs])
    raw = np.asarray(raw, dtype=np.float64)
    if not np.all(np.isfinite(raw)):
        return None

    sig = int(rng.integers(4, 8))
    decimals = _sig_decimals(raw, sig)
    rounded = np.round(raw, decimals).astype(np.float64)
    if not np.all(np.isfinite(rounded)):
        return None
    min_distinct = 20.0 if rows >= 40 else rows / 2.0
    if np.unique(rounded).size < min_distinct:
        return None
    return {
        "kind": kind,
        "params": params,
        "inputs": inputs,
        "decimals": decimals,
        "values": rounded,
    }


def _trap_columns(rng, base_vals, base_dec):
    """Build the two non-law trap columns from rounded base columns."""
    rows = len(base_vals[0]) if base_vals else 0
    n = len(base_vals)
    i = int(rng.integers(n))
    d = base_dec[i]
    sd = rng.uniform(8.0, 40.0) * (10.0 ** (-d))
    t1 = np.round(base_vals[i] + rng.normal(0.0, sd, rows), d).astype(np.float64)

    j = int(rng.integers(n))
    x = base_vals[j]
    if rng.random() < 0.5:
        c0 = rng.uniform(-5.0, 5.0)
        c1 = rng.uniform(0.2, 1.5)
        c2 = rng.uniform(0.002, 0.02)
        y = c0 + c1 * x + c2 * (x ** 2)
    else:
        p = rng.uniform(0.5, 2.5)
        c = rng.uniform(0.5, 5.0)
        y = c * (np.abs(x) + 1.0) ** p
    rel_noise = rng.uniform(0.005, 0.03)
    y = y * (1.0 + rng.normal(0.0, rel_noise, rows))
    d2 = _sig_decimals(y, 4)
    t2 = np.round(y, d2).astype(np.float64)
    return [t1, t2]


def _generate(seed, rows, spoil=0.0, kind="laws"):
    """Build table, truth, and law metadata deterministically from seed."""
    if kind not in ("laws", "none", "holes"):
        raise ValueError("kind must be 'laws', 'none', or 'holes'")
    rng = np.random.default_rng(seed)

    n_base = int(rng.integers(5, 10))
    base_vals = []
    base_dec = []
    base_kinds = []
    for _ in range(n_base):
        v, d, k = _base_column(rng, rows)
        base_vals.append(v)
        base_dec.append(d)
        base_kinds.append(k)

    cols = {f"b{i}": v for i, v in enumerate(base_vals)}
    for idx, arr in enumerate(_trap_columns(rng, base_vals, base_dec)):
        cols[f"t{idx}"] = arr

    law_records = []
    if kind in ("laws", "holes"):
        n_laws = int(rng.integers(2, 5))
        used_sets = set()
        while len(law_records) < n_laws:
            rec = _draw_law(rng, base_vals, base_kinds, used_sets, rows)
            if rec is None:
                continue
            used_sets.add(frozenset(rec["inputs"]))
            out_id = f"l{len(law_records)}"
            cols[out_id] = rec["values"]
            law_records.append({**rec, "out_id": out_id})
    else:
        for j in range(4):
            v, _, _ = _base_column(rng, rows)
            cols[f"x{j}"] = v

    internal_ids = list(cols.keys())
    shuffled = [internal_ids[int(i)] for i in rng.permutation(len(internal_ids))]
    mapping = {cid: f"c{i}" for i, cid in enumerate(shuffled)}
    table = {f"c{i}": cols[cid] for i, cid in enumerate(shuffled)}

    truth = []
    info = []
    for rec in law_records:
        in_names = [mapping[f"b{i}"] for i in rec["inputs"]]
        out_name = mapping[rec["out_id"]]
        truth.append(sorted(in_names + [out_name]))
        info.append(
            {
                "kind": rec["kind"],
                "params": rec["params"],
                "inputs": in_names,
                "output": out_name,
                "decimals": rec["decimals"],
            }
        )

    if kind in ("laws", "holes") and spoil > 0:
        k_spoil = max(0, min(rows, int(round(float(spoil) * rows))))
        if k_spoil > 0 and rows > 1:
            for rec in info:
                arr = table[rec["output"]]
                targets = rng.choice(rows, size=k_spoil, replace=False)
                sources = (targets + rng.integers(1, rows, size=k_spoil)) % rows
                orig = arr.copy()
                arr[targets] = orig[sources]

    if kind == "holes":
        k_holes = max(0, min(rows, int(round(0.10 * rows))))
        if k_holes > 0:
            for cid in table:
                idx = rng.choice(rows, size=k_holes, replace=False)
                table[cid][idx] = np.nan

    return table, truth, info


def make(seed, rows, spoil=0.0, kind="laws"):
    """Return a planted table and its truth list for the given parameters."""
    table, truth, _ = _generate(seed, rows, spoil=spoil, kind=kind)
    return table, truth


def score(truth, found):
    """Compare found law column lists with truth and report hit, known, extra."""
    truth_tuples = {tuple(sorted(t)) for t in truth}
    found_tuples = [tuple(sorted(f)) for f in found]
    found_set = set(found_tuples)
    hit = sum(1 for t in truth if tuple(sorted(t)) in found_set)
    known = len(truth)
    extra = [list(f) for f, ft in zip(found, found_tuples) if ft not in truth_tuples]
    return {"hit": int(hit), "known": int(known), "extra": extra}


def main():
    """Print sample truths and rows, and assert the main invariants."""
    for seed in range(5):
        for rows in (15, 120, 4000):
            table, truth, info = _generate(seed, rows, 0.0, "laws")
            print(f"seed={seed} rows={rows} truth={truth}")
            cols = sorted(table, key=lambda s: int(s[1:]))
            preview = pd.DataFrame({c: table[c][:3] for c in cols})
            print(preview.to_string(index=False))

            table2, truth2 = make(seed, rows)
            assert truth2 == truth and set(table2) == set(table)
            for name in table:
                assert table2[name].shape == (rows,)
                assert table2[name].dtype == np.float64
                assert np.array_equal(table[name], table2[name], equal_nan=True)
                assert table[name].ndim == 1 and len(table[name]) == rows
                assert np.all(np.isfinite(table[name]))

            for law in truth:
                assert law == sorted(law)
                assert all(name in table for name in law)
            for rec in info:
                for name in rec["inputs"] + [rec["output"]]:
                    assert name in table
                args = [table[name] for name in rec["inputs"]]
                expected = _apply_law(rec["kind"], rec["params"], args)
                got = table[rec["output"]]
                tol = 0.5 * (10.0 ** (-rec["decimals"])) * (1.0 + 1e-9) + 1e-9
                assert np.allclose(got, expected, rtol=0.0, atol=tol), (
                    seed,
                    rows,
                    rec,
                    float(np.max(np.abs(got - expected))),
                )

            spoiled_table, spoiled_truth = make(seed, rows, spoil=0.25)
            assert spoiled_truth == truth and set(spoiled_table) == set(table)
            law_cols = {rec["output"] for rec in info}
            for name in table:
                if name not in law_cols:
                    assert np.array_equal(spoiled_table[name], table[name])

            holes_table, holes_truth = make(seed, rows, kind="holes")
            assert holes_truth and all(len(v) == rows for v in holes_table.values())
            expected_nan = int(round(0.10 * rows))
            for v in holes_table.values():
                assert int(np.isnan(v).sum()) == expected_nan
                assert np.all(np.isfinite(v[~np.isnan(v)]))

            none_table, none_truth = make(seed, rows, kind="none")
            assert none_truth == []
            for v in none_table.values():
                assert len(v) == rows and v.dtype == np.float64
                assert np.all(np.isfinite(v))

            assert score(truth, truth) == {
                "hit": len(truth),
                "known": len(truth),
                "extra": [],
            }
            assert score(truth, truth + [["zz"]]) == {
                "hit": len(truth),
                "known": len(truth),
                "extra": [["zz"]],
            }
    print("all checks passed")


if __name__ == "__main__":
    main()
