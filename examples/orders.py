"""The table of docs/GUIDE.md: a shop's orders without a description, with a few wrong rows.   python examples/orders.py"""
import numpy as np
import mlcodec_auto as ma

rng = np.random.default_rng(4)
n = 800
t = {"qty": rng.integers(1, 20, n).astype(float), "price": np.round(rng.uniform(2, 90, n), 2), "ship": np.round(rng.uniform(3, 15, n), 2)}
t["net"] = np.round(t["qty"] * t["price"], 2)
t["vat"] = np.round(0.17 * t["net"], 2)
t["total"] = np.round(t["net"] + t["vat"] + t["ship"], 2)
t["total"][[30, 411]] += [90, -5]                             # two typing errors

laws = ma.laws(t)
for law in laws:
    print(law)

law = next(q for q in laws if q.target == "total" or "total" in q.inputs)
print("\nchecked by hand:", law.formula)
miss = np.abs(t["total"] - t["net"] - t["vat"] - t["ship"]) > 0.025
print("rows to look at:", np.flatnonzero(miss))
