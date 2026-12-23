"""runs a script with _half as it was before c9d91e5 (significant digits tried from 3, not from 1): nothing is 'round' then, so no second look and no level 0 in the worth step"""
import sys, inspect, runpy
from mlcodec_auto import _laws as W
src=inspect.getsource(W._half); assert "range(1, 11)" in src; exec(src.replace("range(1, 11)","range(3, 11)"), W.__dict__)
sys.argv=sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")
