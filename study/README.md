# The scripts behind the numbers

These scripts made the numbers in [docs/RESULTS.md](../docs/RESULTS.md) and [docs/RESULTS_CODING.md](../docs/RESULTS_CODING.md), and most numbers can be repeated with them. Some paths point to the rented machine they ran on. They are not part of the installed package, and many expect data files that must be downloaded first.

## Search for laws: running it on tables

| File | What it does |
|---|---|
| `engine_run.py` | Runs the law search on whole CSV or parquet tables: `PACKAGE_DIR OUT PROCESSES TABLE...`. |
| `engine_try.py` | Tries the law search on small synthetic tables and prints found laws. |
| `laws_real.py` | Finds laws in grouped array tables, real and shuffled: `OUT DIR ... [--only a,b]`. |
| `laws_bench_ar.py` | Runs the law search on Real-AR benchmark tables with timeouts: `PART PARTS [SECONDS RESULT.jsonl...]`. |

## False laws and planted laws

| File | What it does |
|---|---|
| `laws_synth.py` | Tests law search on planted laws and lawless synthetic tables: `[parts] [part] [seed]`. |
| `plant.py` | Generates test tables with planted formulas and scores discovered laws. |
| `plant_run.py` | Runs planted-law trials against the search: `KIND ROWS SPOIL SEED0 SEED1`. |
| `curves_try.py` | Tests smooth curve relations outside the vocabulary for false laws: `SEED0 SEED1`. |
| `wide_try.py` | Generates wide lawless tables to check false exact law reports: `COLUMNS SEED0 SEED1`. |
| `small_column.py` | Sums with a small third column, and sums that hold on half of the rows: `flag\|rare\|half SEED0 SEED1`. |
| `wide_few.py` | Wide tables with few rows and 1 or 2 digits, closely related columns, no law: `COLUMNS SEED0 SEED1`. |
| `memory.py` | Peak memory and time of one search on a random table: `COLUMNS ROWS` (needs psutil). |
| `fresh_rows.py` | Checks exact laws from first rows against fresh rows: `PART SECONDS TAG [KIND,KIND...]`. |
| `junk_try.py` | Runs law discovery on noisy near-relation synthetic tables and prints findings. |

## Fetching the public tables

| File | What it does |
|---|---|
| `big_get.py` | Downloads large public tables and saves numeric columns as parquet files. |
| `science_get.py` | Downloads science tables selected by `sys.argv[1:]` or all, keeping numeric columns. |
| `unseen_get.py` | Downloads public tables named in `sys.argv[1:]` or all, keeping numeric columns. |
| `unseen2_get.py` | Downloads second unseen public tables named in `sys.argv[1:]` or all, keeping numeric columns. |
| `unseen3_get.py` | Downloads the fourteen third-list public tables selected by `sys.argv[1:]` or all. |

## Other programs

| File | What it does |
|---|---|
| `rivals_run.py` | Runs TaCLe and Virtual rivals on CSV or parquet tables: `PACKAGE_DIR OUT PROCESSES FILE...`. |
| `laws_race.py` | Runs ours, TaCLe, and Virtual on synthetic tables; `look` inspects examples, else `sys.argv[2]`. |
| `science_race.py` | Runs ours, TaCLe, or Virtual on science tables: `PACKAGE_DIR TOOL TABLE,TABLE...`. |

## Scoring and tables for the documents

| File | What it does |
|---|---|
| `analyse.py` | Builds bit-per-value tables from raw codec results: `RAW_DIR [ours]`. |
| `summary.py` | Prints additional RESULTS numbers: per-array ratios, kinship groups, and sign tests. |
| `tables.py` | Generates TABLES.md from raw result files showing every codec's bits per value. |
| `readme_table.py` | Makes the README data table from engine result files: `RESULT.jsonl...`. |
| `score_laws.py` | Counts known laws found in result files: `[-v] RESULT.jsonl...`. |
| `score_ar.py` | Scores Real-AR output against labelled true and accidental relations: `RESULT.jsonl...`. |
| `ar_counts.py` | Turns Real-AR results into counts per table, without the benchmark's names and labels: `RESULT.jsonl...`. |
| `truth_check.py` | Checks listed unseen3 formulas against tables within rounding: `PACKAGE_DIR OUT TABLE.parquet...`. |
| `laws_diff.py` | Compares two law-table result dumps and reports differences: `OLD.jsonl NEW.jsonl`. |
| `truths.py` | Loads hand-written known law lists and derives Our World in Data name-based laws. |
| `big_truth.json` | Hand-written known law column sets for the large public tables. |
| `science_truth.json` | Hand-written known law column sets for the science tables. |
| `unseen_truth.json` | Known law column sets for the first unseen table list. |
| `unseen2_truth.json` | Known law column sets used to score the second unseen list. |
| `unseen3_truth.json` | Known law column sets for the third unseen list. |
| `unseen3_formulas.json` | Formulas and reasons defining the expected laws of the third unseen list. |

## Lossless coding of arrays

| File | What it does |
|---|---|
| `datasets.py` | Downloads first preregistered datasets, cuts fixed pieces, writes arrays and manifest: `OUT_DIR [group ...]`. |
| `holdout.py` | Downloads second-list held-out arrays and manifest: `OUT_DIR [group ...]`. |
| `holdout3.py` | Downloads third-list arrays and manifest: `OUT_DIR [group or source name ...]`. |
| `bench.py` | Measures size and time of codecs on manifest arrays: `ARRAYS OUT.jsonl [--codecs a,b,...] [--jobs N] [--time]`. |
| `alp_run.py` | Runs ALP's own benchmark program on arrays and records its size estimate: `ARRAYS OUT.jsonl`. |
| `breakdown.py` | Reports per-array bit breakdown, structure choices, and timings: `ARRAYS OUT.jsonl`. |
| `inmem.py` | Runs small preregistered sources in memory and records codec sizes and speeds: `OUT.jsonl source ...`. |
| `interval.py` | Computes step and reference from rounding intervals, with exact rebuild certificate. |
| `interval_try.py` | Tests interval fitting against package detection on sources named in `sys.argv[1:]`. |
| `truth.py` | Checks recovered step against manifest truth for arrays, printing TRUTH count. |
| `find_check.py` | Checks find() on three array lists: bits, exactness, false finds, half-range learning. |
| `build_tools.sh` | Builds OpenZL, ALP, and ndzip command-line baselines under the `WORK` directory. |

## GPU

| File | What it does |
|---|---|
| `gpu_proto.py` | Implements GPU step search and grid rebuild, compared with CPU: `DEVICE [log2 sizes ...]`. |
| `gpu_bench.py` | Benchmarks nvCOMP codecs and GPU grid compression on arrays: `ARRAYS_DIR OUT.jsonl [id-substring ...]`. |
| `gpu_cards.py` | Runs G-ALP and ndzip-cuda published GPU programs: `ARRAYS_DIR OUT.jsonl GPUBIN_DIR [id-substring ...]`. |

## Other

What was expected before each run is in the `PREREG` files.

| File | What it does |
|---|---|
| `PREREG.md` | Preregistered dataset list, sampling rules, and predictions before the first study. |
| `PREREG2.md` | Preregistered held-out dataset list, rules, and predictions for unseen data. |
| `PREREG3.md` | Preregistered third list of unseen datasets with sources, fields, and predictions. |
| `PREREG_LAWS.md` | Preregistered expectations for law finding on planted, lawless, and real tables. |

## Tests of the last reviewer

`review/`: tables an independent reviewer made to break version `e7f75a0`; run from the root with `PYTHONPATH=.`. Outputs: `results/laws/review_e7f75a0/`.

| File | What it does |
|---|---|
| `review/b_one.py` | Two related columns with one digit, about ten times apart: false exact laws. `SEED0 SEED1` |
| `review/b_hidden.py` | Round amounts with a term of the sum missing from the table, and independent columns: false exact laws. `SEED0 SEED1` |
| `review/b_sums.py`, `review/b_sums2.py` | Sums and differences of round amounts over several decades: is the law found. `SEED0 SEED1` |
| `review/b_decade.py`, `review/b_decade2.py` | The same with all amounts in one decade, and where the loss ends. |
| `review/b_prod.py` | Products with a round amount. `SEED0 SEED1` |
| `review/b_same.py` | The Python judge against the C++ judge on rough, whole and decimal columns. |
| `review/run_old.py` | Runs one of these scripts with the reading of digits of the version before: `run_old.py SCRIPT ARGS`. |
