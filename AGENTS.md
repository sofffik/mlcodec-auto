# For coding agents

Purpose: `mlcodec_auto.laws(table)` finds exact formulas between numeric columns. `compress` / `decompress` code float arrays without loss.

- `mlcodec_auto/_engine.py`: the search and the judge in Python. `src_c/fdlj.cpp`: the same judge in C++. **Every rule exists twice; change both.** `tests/test_same.py` compares them.
- `mlcodec_auto/_laws.py`: reading of the rounding (`_half`), the text of a law, `laws()` and `series_laws()`. `src_c/fdlw.c`: the quick screen. `_core.py` and the rest: lossless coding.
- `study/`: scripts behind the numbers. `results/`: raw results. Do not edit raw results by hand.

Set up and test (Python 3.9 or later, a C++17 compiler; on Windows `pip install ziglang`):

```
pip install numpy
python build_lib.py
for t in laws same find api forms rules rules_damage; do python tests/test_$t.py; done
PYTHONPATH=. python examples/find_laws.py
```

Rules: no list of named laws in the code, no rule for one table. A change of the judge needs new random tables for the false-law tests (`study/fresh_rows.py`, `study/plant_run.py`) and a comparison law by law (`study/laws_diff.py`). Expectations are written down before a run (`study/PREREG_LAWS.md`).
Every number in the documents comes from a file in `results/`; the pictures come from `docs/images/make.py`.
Common mistakes: rebuilding while a process still holds the library (Windows refuses to delete it); reading CSV files without `float_precision="round_trip"`; calling an approximate law (`~`) exact.
