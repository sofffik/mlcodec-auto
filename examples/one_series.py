"""One series: is there a rule from value to value?   python examples/one_series.py"""
import numpy as np
import mlcodec_auto as ma

t = np.arange(300)
for name, x in {"steps": 0.25 * t + 3, "wave": np.sin(0.1 * t),
                "decay": 5.0 * 0.99 ** t}.items():
    print(name, [law.formula for law in ma.series_laws(x)])
print("grid:", ma.find(np.random.default_rng(3).integers(0, 4096, 1000) * 0.0025 + 0.4012))
