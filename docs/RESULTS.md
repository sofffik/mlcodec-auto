# Laws between the columns of a table

`mlcodec_auto.laws(table)` is given a table and nothing else: no list of named laws, no meaning of the columns, no hints. It has a fixed set of formula shapes and a small vocabulary of functions. Raw files: `results/laws/`. Expectations written before each run: `study/PREREG_LAWS.md`.

## The current version

Commit `e7f75a0`, 23 December 2026. Raw files: `results/laws/final_e7f75a0/`. These tables are no longer unseen; the honest first scores are in the next section. The column "before" is version `64956be`, whose false laws between numbers with one digit led to the last repair.

| test | tables | result | before | expected |
|---|---|---|---|---|
| list 3 (unseen at the second freeze) | 14 | 67 of 89 known laws, 54 named | 66, 53 named | 63 to 68 |
| lists 1 and 2 (unseen at the first freeze) | 35 | 74 of 115, 72 named | 74, 71 named | 71 to 77 |
| tables seen while the search was made | 34 | 125 of 156, 102 named | the same | 120 to 128 |
| related, coarsely rounded columns; exact laws checked on 5,000 new rows | 5,257 | **3 false** | 5 of 2,995 | at most 4 in 3,000 |
| `total = b + c + flag` and sums with a mostly empty third column (`study/small_column.py`); false is a sum without it on more than 99 % of the rows | 216 new, 216 old | **0 false exact**; 1 approximate (`total ~ b + c`, 100 rows, old tables) | 0 false exact; 3 approximate of 216 | as before |
| sums that hold on half of the rows; false is a sine, cosine, exponential or square | 60 new, 60 old | **0 false** | 0 of 120 | as before |
| planted tables without a law, 11 to 15 columns | 120 new, 120 old | **1 false**, in a new one | 0 of 120 | 0 of 120 |
| 60 and 120 columns without a law | 40 | **0 false** | 0 of 40 | 0 or 1 |
| 28 and 60 closely related columns, 20 to 50 rows, 1 or 2 digits (`study/wide_few.py`) | 40 new, 40 old | **0 false** | 3 of 40 | 0 or 1 of each 40 |
| smooth curves outside the vocabulary | 96 new, 96 old | **3 false** (7 reported; four are Gaussian curves, said correctly) | 2 of 96 | 1 to 4 of 96 |
| planted laws, 15 to 2,000 rows | 120 old | 332 of 366 found | 332 | 322 to 336 |
| the same, new tables | 120 new | 318 of 361 found | | not predicted |
| spreadsheets (Real-AR), 60 s a table, 876 clean and 876 with noise | 1,752 | 672 of 1,093 labelled formulas clean (0.615), 653 with noise (0.597); precision on labelled 0.957 and 0.956 | 664 and 640 of 1,093 | recall 0.55 to 0.66, 0.54 to 0.68 |

"New" tables were drawn from random numbers that no version had met; "old" ones are those of the version before, on which some rules were repaired.
Lists 1 and 2 hold one more table, `gwas-sumstats`; it is the same file as `ukb-height-gwas` among the seen ones, so it is not counted: 83 different tables in all. (The 35 are not quite the 35 of the first run: a geomagnetic table could no longer be downloaded, and one of gravitational waves came in.)

**Law by law against the version before.** On the 84 files no exact law was lost and three came in: `energy = 38.5 * impact-e^1.13` for fireballs, which turns the published formula for the impact energy round, and two conversions of errors of coordinates for the Kepler candidates.
One law is written in another form (`pchembl` with the natural logarithm). In the satellite magnetometer four approximate laws came out in other forms of the same relations.
On the 1,752 spreadsheets 7 labelled formulas were lost and 28 came in. Of the 7, 5 are in two tables that ran out of time (`H = B / A` and `I = D / A` in one clean table, `P = C - D`, `Q = E - J` and `S = G - N` in one noisy table).
The other two are `H = F + G` in a table of 50 rows, where `H = F + E * I` and `G = E * I` are reported and give it, and `I = G / F` in a noisy table of 784 rows, where `F = F * I + H` and `F = G + H` give it.

**Reported does not mean checked.** The laws of the current version were not all judged by hand. Known to be wrong as printed: `inningsPitched = 9 * strikeOuts / strikeoutsPer9Inn - 0.2` and `DXARABV = DXARATV + DXARLBV - DXARLTV` (99.4 %; the columns are codes).
Doubtful: `LBXVIDMS = LBXVD3MS + 1.4` (83.5 %). Odd: a sum of blood percentages with the constant 100.124 instead of 100, and `cos(COV_c_x0) ~ -0.000236 * x0ERR^2 + 1` in the supernovae. The two wrong ones and the doubtful one are explained in the next section.

**The false laws of this version.** On fresh rows: `c0 = c2` (14 rows; it holds on 79 % of them), `c1 = c2 + 6` (12 rows, one of them incomplete) and `y = a + b + c` (28 rows) for a total that was made as 0.93 a + 1.06 b + c plus noise. They hold on 69 to 93 % of 5,000 new rows. None is between numbers with one digit.
In a planted table without a law, `c8 = 7.4 * c6^2 + 10` was called exact on 95 % of 1,000 rows. The generator had made c8 as a square of c6 with about 2 % noise; both columns are whole numbers, and half a unit in c6 allows as much as the noise.
On curves: `sqrt(y) = -0.0704 * x + 0.5145 / y + 0.4848` and `sqrt(y) = -0.04776 * x + 0.51 / y + 0.489` for sums of two exponentials, and `x = 13.9 * ln|y| - 23.35 * cos(x deg) - 1.84` for the vapour pressure of water.
**Tests of the last reviewer.** An independent agent tried to break this version with tables of its own. Its scripts are in `study/review/`, the outputs in `results/laws/review_e7f75a0/`. "Before" is the same code with the reading of digits of the version before.

| test | tables | now | before |
|---|---|---|---|
| two related columns with one digit, about ten times apart, noise 15 to 50 %, 15 to 60 rows: false exact laws | 1,440 | **4** (three `x = 0.1 * y`, one `1/y^2 = 0.01 * 1/x^2`) | 65 |
| `a` and `y = a + b` of round amounts, `b` not in the table: false exact laws | 200 | **2** (`y^2 = 1.2 * a^2` on 48.5 % of 68 rows, `y = a + 50` on 56.5 % of 23 rows) | 0 |
| three other kinds of tables of round amounts without a law | 600 | 0 | 0 |
| sums and differences of round amounts over several decades, 15 to 100 rows: exact law found | 792 | 789 | not run |
| the same with all amounts in one decade (10 to 90, 100 to 900, 1000 to 9000, 0.1 to 0.9) | 120 | **30**; 22 only approximate, 68 not found | the same |
| products with a round amount: law found | 90 | 88, 6 of them written with squares | 88, 1 with squares |

So **numbers with one digit stay the weak spot**, in three ways. A false law between two rough columns is 16 times rarer than before, but not gone. The rough reading brought a new kind of false law, where a term of a sum is missing from the table. And in 4 of the 792 sum tables a second, false law stood beside the true one (`y = 1.1 * b + 10`, `b = 0.7 * y^1.04`, `y = a + b + 1`, `a = c + y - 1`, on 47 to 67 % of the rows).
**Sums of amounts of one decade are mostly missed**, as before this version: `1..9` are whole numbers and may be exact, but `10..90` are read only as rounded to tens. The reading depends on the scale, which it should not; columns of at most two digits need both readings at every scale. This is the next repair, and it is not in this version.
In 195 of 400 sum tables `rows` was below the length of the table, down to 60 %: the largest amount stood on many rows, far from the others, and was taken for a code of a missing value. The laws were found all the same.
The judge in C++ and the one in Python agreed in 1,678 of 1,680 comparisons of this reviewer; the two others are one fragile law (`y = a + 10` on 52.5 % of 40 rows) that only the Python judge accepts.

**Planted laws.** Another 72 exact formulas were reported there. We compared each with the planted ones by hand: 46 follow from them, or are a planted law without a term too small to see; 14 use a noisy copy of a column instead of the column;
9 have a constant in the place of small terms; and 3 are plainly wrong (`c11 = -0.39 * c0 * c11 + 0.44 * c6` and `c2 = 1.06 * sqrt(c6) + c5 - 2.5`, 15 rows; `sqrt(c3) = 0.9 * ln|c6| + 0.071 * c3 + 1.21`, 400 rows).

**Speed.** Median 3.3 s a table on list 3 (longest 110 s), 5.3 s on lists 1 and 2 (longest 220 s), 4.3 s on the seen tables (longest 453 s: 127 columns, 400,000 rows), on 8 cores. All 84 files took 2,083 s, 2,184 s with the version before. Side by side on the same machine, list 3 in one process, twice each: 208 and 209 s before, 213 and 214 s now (`results/laws/final_e7f75a0/speedcmp/`).
**Tables in which most columns have one or two digits take much longer**, because such columns are looked at twice and are tried as exact numbers too. Side by side on a laptop with 4 threads, tables of `study/wide_few.py`: 6.3 to 12.7 s, 7.3 to 14.5 s and 6.9 to 19.2 s with 28 columns, 29 to 53 s with 60 (`results/laws/final_e7f75a0/speed_rough.txt`; the machine was shared, and two pairs there are spoiled by other work). The last reviewer measured 11.7 to 52.6 s for the first of these tables with 2 threads.
The `sec` fields of the `wide_few` files of the two full runs show much more, medians of 27 and 303 s with 28 columns and of 82 and 931 s with 60, but these two runs were not made side by side.
Ten tables measured side by side on the same machine took 746.8 s before the work on speed, 222.8 s after a faster screen, and 104.8 s with the judge rewritten in C++ (`results/laws/speed/`).

**Three reviews before this version.** Separate agents checked the C++ code, the mathematics and logic, and the documents against the code. What they found and what was repaired:

- `y = a + b` came out with odd constants (`y = a + 0.999 * b + 0.03`) in 46 of 100 tables of 20 rows; after the repair in 8. (This count and those of the next points are from trial runs whose raw files were not kept.)
- `a + b + 1` or `a + b - 1` in whole numbers was reported as exactly `a + b`; two noisy readings printed as whole numbers were reported as equal. Both are refused now.
- Large whole numbers that differ in the last digits were called equal. Columns that float64 cannot tell apart are left out with a warning.
- A sum of more than 60 columns was lost; the C++ library was built for the processor of the machine it was built on.
- `total = b + c + flag`, with a flag of 0 or 1: `total = b + c` was reported on 100 % of the rows in 104 of 108 tables. Now such one-sided misses refuse the law, or it is given with its true share, or (in 3 of 216 tables) marked as approximate.
- Where a sum holds on half of the rows, 23 of 60 tables had a sine in the place of the sum. Now none of 60.
- Rows with a quantity of 0, 1 or 2 were not counted in products, so errors on them stayed unseen.
- A damaged blob could make `decompress` unpack more than `max_bytes`.

Four repairs had faults of their own: a sum of small counts was lost (`RingCount` in the solubility table), then the thermal energy `u298 = h298 - 0.00094418`, then `end_position = gene_length + start_position - 1`. The fourth was the reading of numbers with one or two digits: it lost sums of round amounts (`a + b + c` of 10, 200, 3000: 0 of 12 tables with 100 rows, 12 of 12 before). An independent check asked for this comparison, and the version was repaired before its results were read.
The comparison with the version before showed the first three, and the whole run was repeated from the start each time.
The price of the new rules: the sum of the two vitamins D, which had come with a doubtful constant of -0.05, is no longer found, and sums of several numbers that were cut off instead of rounded (ages in full years) may be refused.

## Tables no program had seen

A law counts when exactly its columns are named, or when the laws found give it. "Named" counts only the first kind; it is the fair number against the rivals, for which implied laws were not worked out.
So the fair line for list 3 is 52 against 16 and 13, not 66. A column that is another one in other units may stand in for it, for the rivals too; this is one law of the 52 (`URXUMS = 0.01 * URXUCR * URDACT`, listed with `URXUMA`). With exactly the listed columns it is 51.
The list of known laws comes from the documentation of the tables, not from the data.

| run | tables | ours, all | ours, named | Virtual 0.2.2 | TaCLe 1.2.2 |
|---|---|---|---|---|---|
| lists 1 and 2, first freeze `1c10a64` | 35 | **31 of 118** (list 1: 9 of 21, list 2: 22 of 97) | 30 | 15 of 115 | 7 of 115 |
| list 3, second freeze `0cf0a12` | 14 | **66 of 89** | 52 | 16 of 89 | 13 of 89 |
| lists 1 and 2 again, repaired version `c34911c` (no longer unseen) | 35 | 70 of 118 | 68 | | |

Mean over the tables with known laws, all: 0.49 in the first run, 0.54 after the repair, 0.66 on list 3; Virtual 0.12 and 0.17, TaCLe 0.08 and 0.07. Version `3b8bb78` gives the same 66 and the same sets of columns on list 3.

The rivals' numbers are from a second run. In the first one our runner had left out columns with holes (Virtual saw 3 of the 51 columns of the energy table), which the final reviewer found; it gave Virtual 8 of 119 and 9 of 89, TaCLe 3 of 119
and 13 of 89. Now every column takes part, in groups that are filled on the same rows, and nothing ran out of time (one table took Virtual 333 s, in several groups). The geomagnetic table could not be downloaded again, hence 115: its 3 listed laws do not hold in the data.
Predicted for the second run: Virtual 15 to 25 on list 3, TaCLe 13 to 20; both came in at or near the low end. Before the first run TaCLe had been expected at 3 to 8, so it did better than that.

**The first run was a failure against its prediction** (10 to 13 of 21 in list 1, 40 to 48 of 51 in the body scan, 20 to 28 in the rest of list 2). The body scan with 51 laws crashed the program; true laws whose misses are
a few roundings wide were refused; and some laws on the list do not hold in the data (dietary energy, sums of fatty acids, the geomagnetic field, cell volume). The repaired version reports 43 laws in the body scan and finds 35 of the
51 on the list, still below the prediction. 41 of the 43 are true relations of areas, densities, masses and percentages. Two are not (`DXALLBV = DXALABV - DXALATV + DXALLTV` and its twin for the right arm, 99.5 %): these columns are codes for
why a scan is invalid, 0 on about 95 % of the rows. The rest of list 2 (22 found) was within its prediction.

**The second run did better than predicted** (45 to 58). Every listed formula was then evaluated directly (`study/truth_check.py`): 78 of the 89 hold within the rounding of the printed numbers on at least 60 % of the rows.
Of these 78 the program found 65 (83 %). It also showed that four entries of the list were wrong: the fuel shares in the world energy table are not shares of `primary_energy_consumption` but of
fossil + low-carbon consumption (100 % of 6,379 rows).

The order: this list was written down (version `7eae104`), then the search was changed once more on the old tables (`0cf0a12`), then it was run once. The short ids name versions in our development history, which is not public; so the order, and that no value of the new tables had been looked at, is our word.

The other laws it reported on list 3 were judged one by one, by the AI agent that wrote the search and by a separate reviewing agent. Wrong as printed: `jday = 30 * month - 10` and `hour = dt - 0.5` (true only within the rounding of a whole month or hour; now printed as
`month = round(...)` and `hour = round(...)`) and `inningsPitched = 9 * strikeOuts / strikeoutsPer9Inn - 0.2` (the column counts
thirds of an inning as .1 and .2). Doubtful: `LBXVIDMS = LBXVD3MS + 1.4` (83.7 % of the rows; true only where vitamin D2 is below the detection limit) and the constant -0.05 in the sum of the two vitamins. Predicted: at most 3 wrong. The rest holds in the data. Three of them hold only
where another column is zero (`renewables_share_energy = low_carbon_share_energy` for countries without nuclear power, 58.8 % of the rows), and `af_alt = af_alt_controls`, approximate, only says that two columns are close (now called "alike"). Some are not
on the list, for example `af_alt_cases = 6.14884 * af_alt - 5.14884 * af_alt_controls` in the diabetes GWAS, which contains the share of cases among all people (1 / 6.14884 = 16.26 %).

## Tables seen while the search was made

34 tables (stars, asteroids, particle physics, genes, blood, molecules, nuclei, sensors, energy, climate). The program was improved on them, so this is no honest score.

| 34 tables | known laws found | named | laws reported | median time |
|---|---|---|---|---|
| ours, `0cf0a12` | 128 of 156 (106 of 123 without those named after a column pair, such as `x_per_capita`) | 101 (88) | 152 | 135 s |
| Virtual 0.2.2 | 23 of 123 | 23 | 97 | 2 s |
| TaCLe 1.2.2 (120 rows a table) | 9 of 123 | 9 | 2,287 | 0.4 s |

`40a8041` also found 128. Nothing on twins. Longest: 2,725 s (Gaia, 127 columns, 400,000 rows). The rivals were counted against the 123 only, with all columns. Most of TaCLe's reports are on Gaia, between columns that are
zero in all of its 120 rows; so its count of reports there says little.

Examples: Kepler's third law `a = per_y^(2/3)` on 400,000 asteroids; the Gaia magnitude zero points (25.687367 for G) and 12 of 13 laws among 127 columns; momenta and energies of electrons at CERN; `|beta| = se * |t|` on 2,000,000
variants; the constants 782.347, 7288.971 and 931494.1 keV in the table of nuclear masses; reactive and real power in a steel plant; gravity of a phone has length 1 (approximate, 88 % of the rows); all 13 unit conversions and one sum of two units and a formula for blood osmolality in NHANES.

## False laws

Version `3b8bb78` (the current one is in the first table), new random numbers. Raw files: `results/laws/false_laws_3b8bb78/`.

| test | tables | reported as exact but false | expected |
|---|---|---|---|
| closely related, coarsely rounded columns; an exact law is checked on 5,000 fresh rows (the reviewer's test, `study/fresh_rows.py`) | 492 | **1**: `m = 0.1 * p`, numbers with one digit, 26 rows, true on 69 % of the fresh rows | 0 to 2 |
| planted tables without a law, 100 and 1,000 rows | 120 | **0** | 0 to 1 |
| smooth curves with noise, not in the vocabulary | 96 | **2** (4 reported; the other two are Gaussian curves, said correctly as `ln y` = a parabola in x) | 1 to 3 |

So about 1 false exact law in 500 tables of the first kind (below 1 % at 95 % confidence), and 2 in 96 for smooth curves, which are the weak spot: a flat piece of a curve can be described within the rounding by another formula.

**Approximate reports.** On the 120 law-free tables there were 69 approximate reports. All 69 name the same true thing: a column that was made as a noisy copy of another one. They are called "alike" and are no laws. No approximate formula was reported there,
and none on the curves. The first freeze `1c10a64` reported 24 approximate laws on 60 law-free tables.

**Planted laws:** 329 of 366 found (90 %, as expected): 15 rows 70 of 91; 60 rows 90 of 94; 400 rows with 10 % spoiled 85 of 92; 2,000 rows 84 of 89. Another 30 exact formulas were reported that were not planted. We compared each with the planted
ones: 26 follow from them, or are a planted law without a term too small to see; **4 are wrong as laws**: they use a noisy copy of a column instead of the column itself (for example `c7 = (c8 - c2) / c4`, where c7 is c3 plus noise). They hold in the
table, but point to the wrong column.

History. Earlier counts, on earlier versions: `40a8041`, 563 fresh-row tables: no exact law was reported there at all, so none was ever checked on fresh rows. `1c10a64`, 60 law-free tables: 1 false exact law (`c1 = 7 c7 + 0.7 c7^2 + 1.5`, a noisy parabola), against
a prediction of at most 1 in 200. `0cf0a12`, 96 curves: 2 exact (raw file not kept). `1c10a64`, planted: 194 of 215 found, but one of six batches with 2,000 rows crashed (OverflowError, now guarded) and is not in that count.
A run on a Colab machine was lost when the machine was closed; the table above is a complete new run. An independent reviewer broke a still earlier version: on tables of 12 to 19 such rows 29 of 227 held a false "exact" law. The rule was then changed: a law is exact only if it
describes the table clearly better than a smooth relation with errors of free size; a draw is no proof. The claim "one false law in 1000 tables", once in the code, was withdrawn.

The program's own twin of every real table (numbers moved by a few last digits) gave no exact law in any run. That is no independent evidence: the program sets its bar with it, and the bar was 0 everywhere, so it changed no result on the lists above. On spreadsheets with numbers of 13 and more digits it did harm, see Real-AR below. Approximate laws
on the twin are dropped, not counted. The second twin promised in `study/PREREG_LAWS.md` as an independent count was not made; the tests above took its place.

Before `3b8bb78` a coarse column was often given as a straight line: `jday = 30 * month - 10`. The reviewer saw such a line in 9 of 10 tables of that kind with 1,000 or more rows. It is now said as what it is, `month = round((jday + 13) / 30)`.

## Spreadsheets: the Real-AR benchmark

876 spreadsheets with labelled formulas, from the authors of Auto-Relate (arXiv 2606.07060), each clean and with 10 % noise. "Accidental" are formulas that hold in the numbers but were labelled as not meant. Recall counts a law only when exactly its columns are
named. Scorer: `study/score_ar.py`; counts for every table: `results/laws/real_ar/` (earlier versions; `heldout.jsonl` holds the first run and the repeated tables together) and `results/laws/final_e7f75a0/real_ar_counts.jsonl` (current), without the names and labels, which belong to the benchmark. The scorer needs the labels; the sums can be made from the counts. Auto-Relate itself, as its paper reports for all tables: recall 0.85 clean, 0.87 with noise; precision 0.89 and 0.91. We did not run it, and our precision counts labelled formulas only, so the two precisions may not be the same thing.

| version, tables | limit a table | recall clean | recall noise | precision on labelled, clean / noise | ran out of time, clean / noise |
|---|---|---|---|---|---|
| `651a0c4`, all 876 | 60 s | 0.446 (487 of 1,093) | 0.190 (208) | 0.968 / 0.967 | 10 / 10 |
| `3b8bb78`, parts 2, 3, 6, 7 of 8 (438 tables) | 60 s | 0.453 (262 of 579) | 0.446 (258) | 0.949 / 0.977 | 92 / 145 |
| the same, tables out of time run again | 600 s | 0.568 (329) | 0.611 (354) | 0.948 / 0.952 | 10 / 17 |
| `de72a54` (fault repaired), parts 0, 1, 4, 5 of 8 (the other 438 tables) | 600 s | 0.634 (326 of 514) | 0.646 (332) | 0.967 / 0.960 | 7 / 14 |
| `64956be`, all 876 | 60 s | 0.608 (664 of 1,093) | 0.586 (640) | 0.957 / 0.955 | 29 / 40 |
| `e7f75a0` (current), all 876 | 60 s | 0.615 (672 of 1,093) | 0.597 (653) | 0.957 / 0.956 | 25 / 39 |

The last line is the current version; its tables had all been used before. The first line had been measured early and was left out of this document until the final reviewer asked for it; its prediction (0.5 to 0.7) was missed. For the second line 0.40 to 0.55 clean (held), 0.2 to 0.35 with noise (better) and a precision above 0.95 (just missed
on clean tables) were expected. The third line was not planned: it was added when the limit turned out to be the main loss. For the fourth line 0.58 to 0.65 clean, 0.60 to 0.68 with noise and a precision of 0.93 to 0.97 were expected;
all four held. These tables had been used once before, for the first line only, so they are nearly but not strictly unseen; and they are other tables than those of the third line, so the difference between the two lines is not the effect of the repair alone. One noisy table
failed with an error (`math domain error`). **We are clearly behind Auto-Relate on its own benchmark.**

All 18 accidental formulas on the clean tables of the third line hold on every row, for example `H = F + G` where another formula was meant. Besides the labelled ones there are 799 and 668 reports on columns without a label; nobody has judged these.

Why the 250 laws of the clean tables were missed: 114 hold within the rounding, but the program reported other laws on the same columns instead (108; often the same statement in another form, `K = 2 * L` and `D = H + 2 * L` for `D = H + K`; 17 of them only name a column that is equal)
or nothing (6); 64 have a column that is 80 % or more one value; 40 ran out of time; 32 have fewer than 12 different rows. The last three kinds are refused or lost by design: too little evidence, or too slow.
The 6 with nothing reported led to a **fault**: numbers of 13 and more digits could keep a law on the twin, which then set the bar and threw true laws out. Repaired in `de72a54`, with a test. On the lists of unseen and seen tables the twin had found nothing, so those results stand.

## Limits

- **Time.** Seconds for most tables, minutes for wide ones; Virtual and TaCLe take seconds. TaCLe was given 120 random rows of a table, as it does not finish on large ones, and both 300 s a job.
- The vocabulary: sums and products of up to four columns, longer plain sums, powers, logarithms, sines, reciprocals. Not found: a / (a + b), ratios of sums of three columns, exponentials of ratios (dew point), whole-number division, laws for one kind of rows only.
- Haemoglobin = haematocrit x concentration is true in the blood table and is not reported: with numbers this coarse a smooth relation with errors explains the rows as well.
- A formula that holds within the rounding need not be the formula the source used. With coarse numbers several fit; the shortest is printed.
- A steep function of a coarsely rounded column: half a unit of the column, times the slope, may allow more than the noise of the relation. Then a noisy relation is not told from an exact one (`c8 = 7.4 * c6^2 + 10` in a planted table, where c8 had 2 % noise).
- A term smaller than the last printed digit is left out. A column that varies little may be replaced by a constant (`c1^2 = c4^2 + c12^2 + 900`), and a column by its near copy.
- Approximate laws (`exact` False) say that the columns are tied this closely, with constants to the printed digits. They are weaker statements.
- The rivals were built for other aims: TaCLe for spreadsheets, Virtual for compression. Auto-Relate, the strongest rival we know, was not run on these tables: its public code has no licence and is made for its own spreadsheets.
- The lists of known laws were written by AI agents from the documentation of the tables; other people would write other lists.

## How it was made

Built with AI coding agents (Claude, OpenCode) under the direction of Sofia Budman. The reviews were made by separate agents that had not written the code; no person outside the project has checked it yet.
The commit ids in this document belong to the private history of the development; the public repository starts with the state described here.
