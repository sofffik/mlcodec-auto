"""A small table with three formulas in it. The program gets the numbers only.   python examples/find_laws.py"""
import numpy as np
import mlcodec_auto as ma

rng = np.random.default_rng(1)
width, height = np.round(rng.uniform(2, 9, 500), 2), np.round(rng.uniform(1, 5, 500), 2)
price = np.round(rng.uniform(10, 30, 500), 1)
table = {"width": width, "height": height, "price": price,
         "area": np.round(width * height, 2),
         "diagonal": np.round(np.hypot(width, height), 3),
         "cost": np.round(width * height * price, 1)}

for law in ma.laws(table):
    print(law)
