# Finding laws: what is expected, written before the search was coded or run (2026-12-22)

`ma.laws(table)` is to return formulas that rebuild a column from other columns, or a series from its own past, with the share of
rows that agree within the rounding of the printed numbers. Fitted on some rows, counted on others.

## Planted laws (synthetic, `study/laws_synth.py`)

Families: equal columns, y = a x + b, sum / difference of 2 and of 3-6 columns, product, ratio, power law, square root of a sum of squares, log / exp / square / root / reciprocal
of a column, value = f(n * step); series: arithmetic, geometric, polynomial, period, mirror, linear recurrence of order 1-3 (a sampled sine is one), quadratic map.
Random constants; numbers as float32, float64, or printed with 2-5 decimals; 0, 1 or 5 % of the rows spoiled; 6 unrelated columns beside.

Expected: at least 90 % of the planted laws found with 0 and 1 % spoiled, at least 75 % with 5 %.

## No law planted

Noise, correlated columns (0.5 to 0.9999), random walks, smooth series, rounded and not; and real tables with every column shuffled by itself.
Expected: at most 1 false law in 200 tables.

## Real tables: laws known from the meaning of the columns

| table | law | expected |
|---|---|---|
| QM9 | gap = lumo - homo | found |
| Jena-climate | VPdef = VPmax - VPact | found |
| Jena-climate | rh = 100 VPact / VPmax | found |
| Jena-climate | H2OC = 1000 VPact / p | found |
| Jena-climate | Tpot = (T + 273.15) (1000 / p)^0.286 | missed: an unknown shift inside a power |
| CERN-dimuon | pt1^2 = px1^2 + py1^2 | found |
| CERN-dimuon | E1^2 = px1^2 + py1^2 + pz1^2 + m^2 | found |
| CERN-dimuon | sinh(eta1) = pz1 / pt1 | found |
| CERN-dimuon | tan(phi1) = py1 / px1 | found |
| Hurricane | X.log10 = log10(X.bin), 3 fields | found where the field is not zero |
| OPSD | BE wind = BE offshore + BE onshore | found |
| Argo | ADJUSTED = raw, 3 pairs | found, for part of the rows |

Everything else that is reported on real tables is looked at one by one and called right, trivial or false.
These tables are known to the package's author; a list of tables not seen before comes after the code is frozen.

## Against TaCLe and Virtual (written before the run, 2026-12-22)

Question: are they not doing the same thing? `study/laws_race.py`, fresh seed, 84 tables with one planted law among noise columns and 30 tables with none.
TaCLe 1.2.2 (MIT) needed three repairs to run: names newer numpy dropped, an endless loop in its ordering of templates, the orientation of the table given by hand, and rows no longer tried as columns;
it gets only its formulas between columns and 120 rows. Virtual 0.2.2 (MIT) gets 5000 rows; a regression of it counts when half of the rows agree within 2 units of the last digit.

Expected: TaCLe finds equal, sums, differences and products when nothing is spoiled, and few with 1 % spoiled rows (it asks for every row); Virtual finds everything
linear, spoiled or not; neither finds ratios with other than its own templates, powers, roots, logs, exponents, squares. On the kinds that all three know we are not better on clean tables.

Result (84 planted, 30 without a law; `results/laws/race_*.jsonl`): ours 81 with 5000 rows and 74 with 120; TaCLe 19 (120 rows); Virtual 21 (5000 rows).
Tables without a law where one was reported: 0, 0, 0 and 1. Median seconds per table: 6.2, 2.7, 0.6, 1.5.
Held: TaCLe finds equal, sum2, diff2, product on clean tables (12 of 12, as we do) and few with 1 % spoiled rows (4 of 42); neither knows powers, roots of sums of squares, logs, exponents.
Did not hold: Virtual with its default settings loses the linear laws on spoiled rows (1 of 15). With all its models it takes minutes per table and did find the one
spoiled table finished so far (98.6 % of rows, 93 s), so "cannot" would be wrong for it. TaCLe has ratios after all (as a product solved for a factor).
Ours: with 120 rows none of the 6 sums of 3-6 columns is found; ratios and 1/n printed with 2 digits are missed.
The planted kinds were chosen by us, so this race shows what the others do not cover, not who is better on other people's tables.

## Real-AR, the benchmark of Auto-Relate (written before the run, 2026-12-22)

876 real spreadsheet tables with formulas labelled true (P) or accidental (N), scored as their script does: a formula counts by its set of columns.
Theirs: precision 0.89, recall 0.85 on clean tables; 0.91, 0.87 with 10 % noise. Expected for ours, unchanged: worse. Recall 0.5-0.7 clean and less with noise,
because half of the tables have under 130 rows, and because we list an independent set of laws and leave out those that follow from others. Precision 0.8-0.95.

## Science tables (written before any program saw them, 2026-12-22)

`study/science_get.py` fetches 16 public tables, `study/science_truth.json` lists the 66 laws known to hold in them from the documentation of the data or from
the science, as sets of columns. Biology and medicine: five NHANES 2017-18 tables, PDB crystals. Genetics: gnomAD gene constraint, UCSC refGene, GIANT height.
Chemistry and nuclear physics: ESOL molecules, AME2020. Physics and astronomy: exoplanets, HYG stars, CERN dielectron. Five tables have no law known to me.
A set counts as found when a law with exactly these columns is reported; a column that is a pure change of unit of another one may stand in for it.
Any other law is judged by hand: follows from known ones, true but not listed, or false.

Expected, ours: 45-55 of 66. Missed for certain: the binding energy (products inside a sum), the dielectron mass, absmag = mag - 5 log10(dist) + 5 unless a space for it
is added; doubtful: the exoplanet laws, whose columns come from different papers. False laws: at most 3 in the 16 tables.
Expected, others: TaCLe only sums and differences without a constant (3-6), Virtual the changes of unit and sums (20-30), Auto-Relate sums and unrounded ratios (3-8).

## Large tables, many domains (written before any program saw the values, 2026-12-22)

What changes in the program: no threshold set by hand decides what a law is. (1) Formulas are built from a small vocabulary of functions in order of complexity, until a
budget of sets is used up. (2) A law must describe the target in fewer bits than the same formula with a free error ("merely close") and than the formula without any one
of its inputs; constants and the number of formulas tried are paid for. (3) The same search runs on a twin of the table whose numbers are moved by a few last digits: every
closeness survives there, no exact law does, so the best "law" of the twin is the bar. (4) A law that follows from others is recognised by rebuilding a table from the others.

`study/big_get.py`: 19 tables, 569 to 2,000,000 rows, 6 to 127 columns, from astronomy (Gaia, SDSS, JPL asteroids, pulsar candidates), space weather and satellites, phone and
industrial sensors, genetics, genomes, chemistry (ChEMBL, QM9), biology (bean shapes, cell nuclei), epidemiology, climate, earthquakes. `study/big_truth.json`: laws known from the documentation;
"names": every column X_per_million / thousand / hundred / capita / gdp with X and population / gdp. Five tables have no law known to me.
A false law is counted without judgement: anything found on a second twin of each table (other random numbers than the program's own twin).
Expected: 40-50 of the 58 listed by hand. Missed for certain: Tisserand's parameter, the period of satellites, the power factors, probably Alfven Mach number and beta (they contain the helium ratio).
At most 2 laws on the 19 twins.

Correction after the first run: SDSS err_r = 1.0857 / (flux * sqrt(ivar)) was a mistake of the list (the survey uses asinh magnitudes, checked directly: holds for 0.03 % of the rows); taken off the list, 57 laws remain.

## Unseen tables (written 2026-12-22 before any value was looked at; only names and numbers of columns were printed)

`study/unseen_get.py` (written by a helper agent from a list of topics, read before use): 23 public tables no program of ours had touched, from astronomy, seismology, genetics, proteins, chemistry,
materials, medicine, weather and industrial sensors. `study/unseen_truth.json`: 21 laws known to me from the documentation. The GWAS table it also fetched is one already used and is left out.
A law counts when the program names exactly these columns or when the laws it names give it. Everything else it reports is judged by hand afterwards, one by one: true, trivial, or false.
The code is frozen before the run (commit named in the results).
Expected: 10-13 of 21. Missed for certain: the three dew point / absolute humidity formulas (exponential of a ratio is not in the vocabulary), the Kepler mission laws that mix catalogues
(koi_prad, koi_teq, koi_srho) are likely to be missed or found only for a part of the rows. At most 2 false laws in all 23 tables. Virtual 4-7, TaCLe 1-2.

## Second list of unseen tables (written 2026-12-22 before any value was looked at; only column names and row counts were printed)

`study/unseen2_get.py`: written by a helper agent from a list of topics, read before use. Twelve tables richer in laws: Higgs candidates, spectral lines of iron, body scans, diet, RNA counts, supernovae, robot poses, planet
candidates, galaxy rotation, globular clusters, a solar-wind magnetometer (and a geomagnetic observatory, whose download has not arrived at the time of writing). Laws from the documentation: `study/unseen2_truth.json`.
The body scan alone holds 51 of them, so the result is also given as the mean over tables and without that table.
Expected: body scan 40-48 of 51 (percent fat of all regions, sums; bone density = content / area; the sums of six columns may be missed); elsewhere 20-28 of 43 (47 with the observatory).
Missed for certain: transverse mass and angular distance of the Higgs table, corrected supernova brightness, distance of clusters from the galactic centre, phi of the magnetometer (needs a quadrant, tan may give it).
RNA counts: several samples in one table, each with its own factor: missed. Wrong laws: at most 3 in the 12 tables. No limit on time was set; the two tables with over 90 columns may take very long, that will be said.

Added before the run on both unseen lists (2026-12-22): an independent reviewer broke the search on small tables of closely related, coarsely rounded columns. Since then a law counts as exact only when it describes the table
clearly better than a smooth relation with errors of free size does; a draw is no proof. Other changes: candidates are ranked by evidence, float32 numbers printed as text are read as float32, codes for missing values are left
out, repeated rows are counted for the share but not as evidence. The expectations above were not changed.

## Third list of unseen tables (written 2026-12-22 before any value was looked at; only names of columns and row counts were printed)

The first run on lists 1 and 2 (commit 1c10a64) found 31 of 118 laws, crashed on one table, and showed two weaknesses that were then repaired; so those lists are no longer unseen. This list is for the repaired version.
`study/unseen3_get.py`, `study/unseen3_formulas.json`: 14 tables, 89 laws, chosen and written down by a helper agent from the documentation, read before use. Eclipsing binary stars, fireballs, a radiation station, household power,
buildings, a simulated power grid, protein binding, diabetes GWAS, two NHANES sets, fluid properties, world energy, baseball statistics.
On lists 1 and 2 several listed laws did not hold in the data. So `study/truth_check.py` evaluates every listed formula directly; the result is given for all 89 and for those that hold within rounding on at least 60 % of the rows.
Expected: 45-58 of 89. Missed for certain: ratios with sums of three and more columns (obp, babip, plate appearances), a / (a + b), whole-number division (innings), the fireball energy, p-value from beta and se, the free energy of binding.
At most 3 wrong laws among all reported in the 14 tables. TaCLe 3-8, Virtual 8-15.

## False laws, repeated on the second freeze (written before the run)

The counts of false laws were made on `40a8041` and `1c10a64`. They are repeated on `0cf0a12` with new random numbers: fresh rows (8 parts of 15 minutes), planted tables without a law (seeds 700 to 759, 100 and
1,000 rows), planted laws (seeds 700 to 729; 15, 60 and 400 rows with 10 % spoiled), smooth curves (seeds 300 to 395).
Expected: fresh rows 0 to 2 false exact laws; no law planted 0 to 1; curves 1 to 3 exact, at most 1 approximate; about 90 % of the planted laws found.

## After the final review (written before these runs, 2026-12-23)

The review found that the rivals had not been given all columns of tables with holes, that only our side got credit for implied laws, and that the Real-AR result had not been reported. Changes to the
program: how a law is said (a coarse column as a rounding, "~" for approximate ones, "alike" for columns that are only close) and a guard against infinity. Which columns a law names should not change.

1. List 3 again: the same 66 of 89 (the search is the same). Any difference is reported.
2. Rivals with every column of every table (`views` in `study/rivals_run.py`), all three sets: Virtual on list 3 from 9 to 15-25 of 89, because the energy table is a sum table; TaCLe 13-20.
   Ours is compared by laws named exactly (51 of 89), without the implied ones.
3. Real-AR, the held-out parts 2, 3, 6, 7 of 8, once: recall 0.40-0.55 clean, 0.2-0.35 with 10 % noise (the stricter rule for few rows costs recall), precision on the labelled pairs above 0.95.
   Auto-Relate itself: 0.89 / 0.85 clean, 0.91 / 0.87 with noise. It is built for this benchmark; we expect to lose clearly on recall.

Added after the runs: the sentence "no threshold set by hand decides what a law is" in the first section says too much. The bar for a law is in bits and the same for all formulas, but the margin for "exact" (10 bits), the search budget, the least share
of rows (40 %) and the width at which two columns are only called alike were chosen by hand. The second twin named there was not made.

## A fault in the twin (written before the run, 2026-12-23)

Looking into laws missed on the held-out half of Real-AR showed a fault: the twin was moved by less than the 1e-12 the judge forgives computed numbers. For numbers of 13 and more digits a law could survive on the twin, set the bar, and throw
true laws out. Now the twin is moved by at least 2e-12. Tables with shorter numbers get the same twin as before, bit for bit, and the twin had found nothing in any run on the lists of unseen and seen tables, so those results stand.
The other half of Real-AR (parts 0, 1, 4, 5 of 8), last used for the first version `651a0c4`, is run once with a limit of 600 s a table.
Expected: recall 0.58 to 0.65 clean, 0.60 to 0.68 with 10 % noise; precision on the labelled ones 0.93 to 0.97. (Second half before the fix, same limit: 0.568 and 0.611, 0.948 and 0.952. At most 64 of its 1,158 laws are in tables where nothing at all was reported.)

## The final run (written before it, 2026-12-23)

After two independent reviews the judge was changed: plain constants win in small tables (`y = a + b`, no longer `a + 1.001 * b - 0.03`), misses that rounding allows but does not make are refused (`a + b` when the sum is always one off),
many small misses are noise and no exceptions, whole numbers are compared without slack. Expected of the final version: list 3, 64 to 70 of 89; lists 1 and 2, 70 to 78 of 115; seen tables 120 to 130 of 156; false exact laws on fresh rows at most 6 in 2,618 tables;
0 in 120 tables without a law, 0 or 1 in 40 wide ones; curves 1 to 4 of 96; planted 330 to 345 of 366; Real-AR at 60 s a table: recall 0.58 to 0.66 clean, 0.60 to 0.68 with noise.

## Once more (written before the run, 2026-12-23)

A third reviewer found false exact laws on ordinary tables: `total = b + c`, 100 % of the rows, where `total = b + c + flag` with a flag of 0 or 1 (104 of 108 tables), and sines where a sum holds on half of the rows (23 of 60).
Now: misses beyond one rounding that always go to the same side refuse a law; the constant of a sum of whole numbers is a whole number; a longer law that only imitates a shorter one is dropped; the share of a product counts the rows with 0, 1 and 2 too.
A law of truncated numbers (ages, `floor`) may be lost by this. Expected: list 3, 62 to 68 of 89; lists 1 and 2, 70 to 75 of 115; seen tables 118 to 126 of 156; false exact laws on fresh rows at most 6 in 3,026 tables; 0 in 120 tables without a law, 0 or 1 in 40 wide ones;
curves 1 to 4 of 96; planted 322 to 336 of 366; Real-AR at 60 s a table: recall 0.55 to 0.66 clean, 0.57 to 0.68 with noise; `study/small_column.py`: a false law on more than 99 % of the rows in at most 4 of 108 tables with a flag, sines or exponentials in at most 3 of 60 half sums.

**Result of that run, and the last change.** Version `90ed4a9` gave 66 of 89, 74 of 115, 124 of 156; planted 332; fresh rows 5 in 3,026; curves 2 false of 4; but `study/small_column.py`: a false law in 14 of 216 tables with a small column (all but one with 100 rows)
and sines, cosines or squares in 13 of 60 half sums. It also lost a true law, `u298 = h298 - 0.000944` (the thermal energy kT), and would have lost `kelvin = celsius + 273.15`. Changed: a constant gets a second try from the middle of the misses; a sum of whole numbers with too few misses is judged without rounding;
a formula that does no better than the plain sum of the same columns is dropped. The run is then repeated from the start, with the same expectations, except: seen tables 119 to 127, small column at most 4 of 216, half sums at most 3 of 60.

**Result.** Version `f953b87`: 0 false laws in the 276 tables of `study/small_column.py`, 66 of 89, 71 of 115, 124 of 156, planted 330, fresh rows 4 in 2,986. But three true laws were lost, among them `end_position = gene_length + start_position - 1`: the rule against imitations did not look
at how strictly the plain sum was read. Repaired, and everything is run once more. Expected: lists 1 and 2, 74 again; the rest as before.

**Result.** Version `64956be`: everything within the expectations; the numbers are in docs/RESULTS.md, "The current version".

**Wide tables with few rows** (asked for by an independent check of the packages, 2026-12-23, after version `64956be`; written before the run). `study/wide_few.py`: 20 tables with 28 columns and 20 with 60, 20 to 50 rows, 1 or 2 digits, groups of four closely related columns, no law.
In narrow tables with one digit about 3 in 100 had a false law. Expected here: a false exact law in 2 to 6 of the 40 tables. More than 6 would mean that the price for the formulas tried does not keep up with the width.

**Result.** 3 of 40 tables (2 of 20 with 28 columns, 1 of 20 with 60), all `x = 0.1 * y` with one digit: as expected, and no growth with the width.

**A fault behind these three, and the run after it.** The independent check pointed out that 22 to 24 bits for such laws cannot be right. The cause: numbers with one or two significant digits (20, 300, 1000) were never read as such, only from three digits on. They passed for whole numbers exact to 1, so every round coincidence counted as a precise hit.
Now 1 to 10 significant digits are read. As this touches the reading of every column, everything is run again from the start, with a third set of random tables that has not been used before. Expected: list 3, 63 to 68 of 89; lists 1 and 2, 71 to 77 of 115; seen tables 120 to 128 of 156;
fresh rows at most 4 false in 3,000; `wide_few.py` 0 or 1 of the 40 old and 0 or 1 of 40 new tables; 0 of 120 tables without a law; 0 or 1 of 40 wide ones; curves 1 to 4 of 96; planted 322 to 336 of 366; small columns as before; Real-AR at 60 s: 0.55 to 0.66 clean, 0.54 to 0.68 with noise.

**Stopped and repaired before any result was read.** The independent check warned that sums of amounts that are round by nature could be lost with this reading, and a small test showed it: `a + b + c` of round amounts was found in 12 of 12 tables of 100 rows before and in 0 of 12 after.
The judge accepts such a sum, but the quick screen looked at it too roughly. Now columns with one or two significant digits pass the screen twice, as printed roughly and as exact numbers, and the same judge decides. In the small test all sums are found again.
The run starts from the beginning with this version; the expectations above stand. In addition every law that is lost against version `64956be` on the lists and on Real-AR is named, not only counted.

**Result.** Version `e7f75a0`, all numbers in docs/RESULTS.md, "The current version". Held: list 3 (67), lists 1 and 2 (74), seen tables (125), fresh rows (3 false in 5,257), wide tables with few rows (0 of 40 old, 0 of 40 new), wide tables (0 of 40), curves (2 false of the 96 old ones, 1 of 96 new ones), planted laws (332 of 366), small columns, Real-AR (0.615 and 0.597).
**Failed: "0 of 120" for planted tables without a law.** The 120 old tables gave none, the 120 new ones gave one: `c8 = 7.4 * c6^2 + 10` on 95 % of 1,000 rows. The generator puts noisy copies and noisy functions of columns into these tables. Here both columns are whole numbers, and half a unit in c6, times the slope of the square, allows more than the 2 % noise does. So within the rounding the formula is not refuted, and the misses look like rounding. The expectation was written from the old seeds, where this case had not come up.
What follows: for a steep function of a coarsely rounded column the program cannot tell a noisy relation from an exact one. This is written into the limits; no rule was added for it after the run.
Law by law against `64956be`: no exact law lost on the 84 files; on Real-AR 7 labelled formulas lost (5 by the time limit, 2 given by other laws reported) and 28 gained.
After the run an independent reviewer found, with tables of its own, what the small test before the run had not covered: sums of round amounts that all lie in one decade (10 to 90) are found in 30 of 120 tables only, as with the version before; and the rough reading gives a new kind of false law when a term of a sum is missing from the table (2 of 200). Both are in docs/RESULTS.md. No rule was changed after the run.
