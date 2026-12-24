"""Checks run against an installed mlcodec-auto wheel, from a folder outside the checkout."""
import os
import sys

import numpy as np
import mlcodec_auto as ma

path = ma.__file__
assert "site-packages" in path, "imported the checkout, not the installed package: " + path
lib = os.path.join(os.path.dirname(os.path.abspath(path)), "_lib")
files = sorted(os.listdir(lib)); print("mlcodec_auto/_lib:", ", ".join(files))
ext = {"win32": ".dll", "darwin": ".dylib"}.get(sys.platform, ".so")
for name in ("fdli", "fdlr", "fdlw"):
    assert any(f.startswith(("lib" + name + ".", name + ".")) and f.endswith(ext) for f in files), (name, files)

g = np.random.default_rng(1); a, b = np.round(g.uniform(1, 9, (2, 500)), 2)
laws = ma.laws(dict(a=a, b=b, y=np.round(a + b, 2)))
print(laws[0]); assert laws[0].formula == "y = a + b", laws

x = np.round(g.uniform(0, 100, 10000), 2)
blob, info = ma.compress(x); assert np.array_equal(ma.decompress(blob), x)
print("laws and lossless round trip: ok,", len(blob), "bytes for", x.nbytes)
