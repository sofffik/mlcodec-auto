"""Rows with an error are the ones on which a law fails.   python examples/check_data.py"""
import numpy as np
import mlcodec_auto as ma

rng = np.random.default_rng(2)
net = np.round(rng.uniform(10, 900, 1000), 2)
tax = np.round(0.17 * net, 2)
gross = np.round(net + tax, 2)
gross[[17, 404, 860]] += [10, -3.5, 0.9]                      # three typing errors

for law in ma.laws({"net": net, "tax": tax, "gross": gross}):
    print(law, "| fails on", round((1 - law.share) * law.rows), "rows")
print("rows to look at:", np.flatnonzero(np.abs(gross - net - tax) > 0.011))
