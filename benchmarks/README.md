# Benchmarks

How the numbers of this repository were measured, and where the raw results are. The results themselves are explained in
[docs/RESULTS.md](../docs/RESULTS.md) (laws) and [docs/RESULTS_CODING.md](../docs/RESULTS_CODING.md) (lossless coding).

| question | runner | raw results | expected beforehand |
|---|---|---|---|
| Which known laws are found in public tables? | [`engine_run.py`](../study/engine_run.py), [`score_laws.py`](../study/score_laws.py) | [`results/laws/final_e7f75a0/`](../results/laws/final_e7f75a0): `seen`, `unseen12`, `unseen3` | [`PREREG_LAWS.md`](../study/PREREG_LAWS.md) |
| The same on tables never seen before | the same | [`unseen_frozen.jsonl`](../results/laws/unseen_frozen.jsonl), [`unseen3_frozen.jsonl`](../results/laws/unseen3_frozen.jsonl) | the same |
| What do other programs find? (Virtual 0.2.2, TaCLe 1.2.2) | [`rivals_run.py`](../study/rivals_run.py) | [`unseen_rivals_all_columns.jsonl`](../results/laws/unseen_rivals_all_columns.jsonl), [`unseen3_rivals_all_columns.jsonl`](../results/laws/unseen3_rivals_all_columns.jsonl) | the same |
| How often is an exact law false? | [`fresh_rows.py`](../study/fresh_rows.py), [`plant_run.py`](../study/plant_run.py), [`small_column.py`](../study/small_column.py), [`wide_try.py`](../study/wide_try.py), [`wide_few.py`](../study/wide_few.py), [`curves_try.py`](../study/curves_try.py) | [`final_e7f75a0/`](../results/laws/final_e7f75a0): `hold_*`, `none_*`, `small_*`, `wide_*`, `curves_*` | the same |
| Tables made by an independent reviewer to break it | [`study/review/`](../study/review) | [`results/laws/review_e7f75a0/`](../results/laws/review_e7f75a0) | |
| Spreadsheets (Real-AR) | [`laws_bench_ar.py`](../study/laws_bench_ar.py), [`score_ar.py`](../study/score_ar.py) | [`real_ar_counts.jsonl`](../results/laws/final_e7f75a0/real_ar_counts.jsonl) | the same |
| Time and memory | [`memory.py`](../study/memory.py) | [`memory.txt`](../results/laws/memory.txt), [`speed_rough.txt`](../results/laws/final_e7f75a0/speed_rough.txt), [`speedcmp/`](../results/laws/final_e7f75a0/speedcmp) | |
| Lossless coding against ten other coders | [`bench.py`](../study/bench.py), [`tables.py`](../study/tables.py) | [`dev/`](../results/dev), [`heldout/`](../results/heldout), [`list3/`](../results/list3), [`speed/`](../results/speed), [all data sets](../results/TABLES.md) | [`PREREG.md`](../study/PREREG.md), [`PREREG2.md`](../study/PREREG2.md), [`PREREG3.md`](../study/PREREG3.md) |

[study/README.md](../study/README.md) lists every script.

## Rules

- What was expected was written down before the run. Predictions that failed are reported too.
- Tables on which the program was improved are kept apart from tables that no version had seen. Quote the unseen ones: 31 of 118 known laws in the first test, 66 of 89 in the second.
- The other programs got every column of every table. A first run in which our runner had left out columns with holes was thrown away and repeated.
- The tables are not in the repository. The `*_get.py` scripts download them from their publishers, so a table that has changed since may give other results ([sources](../docs/DATA.md)).
- Times were measured on shared machines: 8 cores for the public tables, a laptop with 4 threads for time and memory. Compare only numbers of the same row.

## Repeat a small part

From the main folder, with the C and C++ part built (`python build_lib.py`). No download:

```
PYTHONPATH=. python study/small_column.py flag 0 3
```

It makes three tables with `total = b + c + flag`, where the flag is 0 or 1 and takes no part in the search, and prints the laws. `total = b + c` must come with its true share of the
rows, here 89 to 93 %, and never with 100 %.
