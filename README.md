# mlcodec-auto

**Imagine a table from a spacecraft, a health survey or a power grid: a million rows, dozens of columns, and no description.**
Some of its columns are computed from others, by formulas that nobody wrote down. mlcodec-auto finds many of these formulas from the numbers alone. Given the orbits of 400,000 asteroids, it prints Kepler's third law: the formula by which the catalogue derives the period from the distance, recovered from the printed numbers.

mlcodec-auto is an equation-discovery tool for people who must understand or check a numeric table: it finds exact formulas between the columns, without a list of known laws. It does not find every formula, and it is not for noisy trends: see [Limits](#limits).

Python 3.9+ · runs on the CPU, no graphics card needed · needs only numpy · C and C++ inside · alpha version · free for noncommercial use · by [Sofia Budman](https://github.com/sofffik)

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/laws-dark.svg"><img alt="Four laws found by the program, drawn on the data: Kepler's third law for asteroids, radius and temperature of stars, binding energy of nuclei, haematocrit" src="docs/images/laws-light.svg" width="920"></picture>

The dots are samples of public tables (NASA/JPL, Torres et al. 2010, AME2020, CDC). The lines are formulas the program printed when it was given nothing but the numbers. (The name comes from the sibling project mlcodec: a law counts only if it describes the table in fewer bits.)

## Try it

```
pip install git+https://github.com/sofffik/mlcodec-auto
```

One line; numpy comes with it. The C and C++ part is built during the installation: Linux and macOS need gcc or clang with C++17, on Windows pip fetches a compiler itself (ziglang, about 80 MB), and the first installation takes several minutes: 9 on our laptop. Then, to run the examples:

```
git clone https://github.com/sofffik/mlcodec-auto
python mlcodec-auto/examples/find_laws.py
```

[Tested on GitHub](https://github.com/sofffik/mlcodec-auto/actions/workflows/tests.yml) with Python 3.9 and 3.13 on Linux, Windows and macOS (3.9 on an Intel processor, 3.13 on an Apple one).

The example makes a table of 500 rows (width, height, price, area, diagonal, cost), rounds the numbers and gives them to `ma.laws(table)`. It prints:

```
cost = price * area   [mixed; 100 % of 500 rows; 4169 bits]
diagonal^2 = width^2 + height^2   [squares; 100 % of 500 rows; 3521 bits]
area = width * height   [power; 100 % of 500 rows; 3432 bits]
```

After each formula stand the share of the rows on which it holds and the evidence left after all costs, in bits; a law needs 10. On four columns of the orbits of 400,000 asteroids (mean distance `a`, period in years `per_y`, farthest distance `ad`, eccentricity `e`) it prints Kepler's third law:

```
a = per_y^0.6666666667   [power; 99.99 % of 400000 rows; 2771 bits]
e = ad / a - 1   [mixed; 99.99 % of 400000 rows; 1506 bits]
```

**Contents:** [Try it](#try-it) · [What it is for](#what-it-is-for) · [How it works](#how-it-works) · [Use](#use) · [What it was tested on](#what-it-was-tested-on) · [Limits](#limits) · [When not to use it](#when-not-to-use-it) · [Documents](#documents) · [Licence](#licence)

## What it is for

- **Understanding a table** that came without documentation: which columns are computed from which, and how.
- **Checking data**: a law that holds on 99.7 % of the rows points at the other 0.3 %. (An error of one last digit in a sum of whole numbers may pass as rounding.)
- **Finding constants**: unit factors, zero points, and physical constants to the digits the table allows.

It finds sums, products, powers, squares, reciprocals, roots, logarithms, exponentials, angles and mixtures of them. There is no list of named laws inside: simple shapes are filled with columns, in order of complexity.

## How it works

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/how-dark.svg"><img alt="Five steps: read the numbers, build formulas, quick screen, strict judge, remove repeats; guards against false laws" src="docs/images/how-light.svg" width="920"></picture>

A printed number is an interval: `43.1` means 43.05 to 43.15. The program asks whether a formula can be **exactly** true within these intervals. With millions of candidates some fit by luck, so every formula
must earn more evidence than it costs, counted in bits: each digit of a constant and each formula tried has its price. Each printed law shows the share of rows on which it holds and the evidence left.

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/search-dark.svg"><img alt="Animation of the search on 892 asteroids: a straight line agrees with 149 rows, a square root with 10, a = per_y^(2/3) with all 892" src="docs/images/search-light.svg" width="920"></picture>

The animation shows three of the candidates on real orbits: a fitted straight line agrees with 149 of 892 rows, a square root with 10, and `a = per_y^(2/3)` with all 892.

In plain words with pictures: [docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md). With formulas: [docs/MATHS.md](docs/MATHS.md). Step by step, from the installation to wrong rows in your own file: [docs/GUIDE.md](docs/GUIDE.md).

## Use

```python
import mlcodec_auto as ma

laws = ma.laws(table)                      # a dict of columns, or a 2-D array
law = laws[0]
law.formula, law.share, law.rows, law.bits, law.exact

ma.laws(table, approximate=False)          # only laws that hold within the printed digits
ma.series_laws(x)                          # one series: a step, a formula in t, a period, x[t] from x[t-1] ...
ma.find(values)                            # the grid behind numbers: step and reference
blob, info = ma.compress(a)                # arrays of floats, coded without loss with the grid that was found
```

- `=` marks an **exact** law: it holds within the rounding of the printed numbers.
- `~` marks an **approximate** law: the misses are usually wider than the rounding, but the freely fitted constants came out as plain numbers. A weaker statement.
- **Read the share of rows first.** A law may hold on about half of the rows only.

All functions and fields: [docs/API.md](docs/API.md).

## What it was tested on

Public tables, a few of them simulated. "Known laws" are formulas from the documentation of the tables, listed before the run; the program never sees the list. A known law counts when it is named or follows from the laws found.
The program was improved while looking at most of these tables. **On tables it had never seen** it found 31 of 118 known laws in the first test (35 tables, one of them crashed it), and, after repairs, 66 of 89 in the second test on 14 new tables. 52 of these 66 are named directly, the others follow from the laws found.

| data | tables | largest | known laws found | laws reported, exact + approximate | for example |
|---|---|---|---|---|---|
| Stars, planets, galaxies | 18 | 400,000 x 127 | 49 of 70 | 63 + 16 | Kepler's third law `a = per_y^(2/3)` on 400,000 asteroids; magnitude and brightness `mag = -2.5 log10(flux) + 25.687`; radius, temperature and power of a star (Stefan-Boltzmann); distance, x, y, z |
| Space weather, sun, earth | 9 | 561,024 x 55 | 18 of 25 | 14 + 7 | electric field = speed x magnetic field; Alfven Mach number; radiation balance; earthquake magnitude from the moment |
| Particles, nuclei, atoms | 6 | 800,000 x 33 | 23 of 27 | 20 + 3 | momenta from angles; binding energy of nuclei with the constant 782.347 keV; enthalpy `H = U + p V`; energy of a spectral line from its wavelength |
| Chemistry, materials | 8 | 133,885 x 19 | 5 of 9 | 4 + 4 | `lumo = homo + gap`; `pchembl` from the logarithm of a concentration, `ln(value) = -2.3026 * pchembl + 20.72`; mass of an atom from density and volume (approximate) |
| Genes, proteins | 10 | 2,000,000 x 7 | 11 of 13 | 15 + 3 | `abs(beta) = se * abs(t)` on 2,000,000 variants; observed = expected x ratio; gene length from its ends; the share of patients in a study (16.3 %) |
| Medicine, body | 13 | 642,069 x 49 | 81 of 117 | 100 + 1 | body mass index; blood osmolality; unit conversions (88.4 for creatinine, 38.67 for cholesterol); total = fat + lean mass |
| Sensors, machines, energy | 11 | 1,412,865 x 12 | 47 of 59 | 65 + 2 | gravity of a phone has length 1 (approximate); a rotation (quaternion) has length 1; power factor from active and reactive power; producers + consumers = 0 |
| Sport, plants, food, animals | 8 | 8,095 x 60 | 32 of 40 | 41 + 0 | `ops = obp + slg`; hits = average x at-bats; shape factors of beans |
| **all** | **83** | | **266 of 360** | **322 + 36** | |

28 of the 83 tables gave no law. For 21 of them we knew none (flowers, penguins, wine, one list of earthquakes, a wind turbine); in the other 7 a known law was missed.
"Reported" does not mean checked: of the 322 exact laws at least two are known to be wrong as printed, and one is doubtful ([which](docs/RESULTS.md#the-current-version)).

**Does it invent laws?** Rarely. These tables were made so that they hold no exact law, or so that a law can be checked on new rows:

| test | tables | false exact laws |
|---|---|---|
| closely related, coarsely rounded columns; each law checked on 5,000 new rows | 5,257 | 3, in tables of 12 to 28 rows |
| 11 to 15 columns without a law | 240 | 1: a square with 2 % noise, called exact on 95 % of the rows |
| sums with a small third column (0 or 1, or mostly 0), and sums that hold on half of the rows | 552 | 0 |
| 60 and 120 columns without a law | 40 | 0 |
| 28 and 60 closely related columns, 20 to 50 rows, 1 or 2 digits | 80 | 0 |
| smooth curves with formulas the program does not know | 192 | 3 |
| two related columns with one digit, about ten times apart (tables of the last reviewer) | 1,440 | 4 |
| round amounts, one term of a sum missing from the table (the same reviewer) | 800 | 2 |

Earlier versions printed wrong laws on real tables too: 2 of 43 in a table of body scans and 3 on the 14 unseen tables. One of each is still printed by the current version. Smooth curves are the weak spot: a flat piece of a curve can be described within the rounding by another formula.

**Does it find laws that were hidden on purpose?** 650 of 727 planted formulas, in tables of 15 to 2,000 rows, some with 10 % spoiled rows.

**Against other programs**, on the 14 unseen tables:

<picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/rivals-dark.svg"><img alt="Known laws named, of 89: mlcodec-auto 52, Virtual 16, TaCLe 13" src="docs/images/rivals-light.svg" width="920"></picture>

On 876 spreadsheets (the Real-AR benchmark) it finds 61 % of the labelled formulas within 60 s a table, and 60 % when the tables have 10 % noise. Auto-Relate, made for spreadsheets, reports 85 % and 87 % in its paper: **there this program is behind**.

All runs, with the predictions written before them and those that failed: [docs/RESULTS.md](docs/RESULTS.md).

## Limits

- It misses formulas outside its vocabulary (`a / (a + b)`, the dew point), laws that hold only for one kind of rows, and tables with fewer than about 12 different rows.
- Columns with only one or two different values (flags) take no part.
- It refuses a law that a smooth relation with errors explains as well. So haemoglobin = haematocrit x concentration is not reported in the blood table, though it is true.
- Wide tables are not searched in full: beyond a budget the columns that stand near each other are preferred.
- With coarse numbers several formulas fit; the simplest is printed, and it need not be the one the source used. Numbers with only one digit are the weakest ground: do not trust a law between them without more digits or more rows. Sums of round amounts that all lie in one decade (10 to 90) are mostly missed.
- Time: seconds for most of the 83 tables above (median 3 to 5 s on 8 cores), 7.5 minutes for the largest, 127 columns and 400,000 rows. Tables in which most columns have one or two digits take 2 to 4.5 times longer than they did. Memory: 80 MB for a small table, 1.4 GB for 20 columns and a million rows ([table](docs/GUIDE.md#6-time-and-memory)).
- A law is a fact about these rows, not a cause.

## When not to use it

- A noisy relation without an exact formula: use regression, or symbolic regression such as PySR.
- Formulas in spreadsheets: Auto-Relate reports more of them found.
- Text keys and dependencies such as "the postcode gives the town": use a data profiler.

## Documents

| | |
|---|---|
| [GUIDE.md](docs/GUIDE.md) | step by step: install, a first table, your own file, wrong rows, time and memory, questions |
| [USE_CASES.md](docs/USE_CASES.md) | field by field: verified, plausible, not suitable |
| [FAQ.md](docs/FAQ.md) | short answers: other programs, trust, size of tables, licence |
| [HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md) | the idea in plain words, with pictures |
| [MATHS.md](docs/MATHS.md) | the formulas, and what is proved and what is only measured |
| [API.md](docs/API.md) | functions, fields, limits of the lossless coding |
| [RESULTS.md](docs/RESULTS.md) | the laws found, false laws, other programs |
| [RESULTS_CODING.md](docs/RESULTS_CODING.md) | the lossless coding against ten other coders |
| [benchmarks/](benchmarks/README.md) | which script and which raw file stand behind each number |
| [NEW_OR_NOT.md](docs/NEW_OR_NOT.md) | what is published by others, and what we have not found elsewhere |
| [DATA.md](docs/DATA.md) | where the tables of the tests come from |
| [CHANGELOG.md](CHANGELOG.md) | the versions |

The code: `mlcodec_auto/` is the package, `src_c/` its C and C++ part, `tests/` the tests, `examples/` four short programs, `study/` the scripts behind the numbers ([index](study/README.md)), `results/` the raw results.

## Tests

```
python build_lib.py                   # once: builds the C and C++ part in the source tree
python tests/test_laws.py             # the laws
python tests/test_same.py             # the C and C++ code against the plain Python it stands for
python tests/test_find.py             # the grid of the numbers
python tests/test_api.py              # the lossless coding; also test_forms.py, test_rules.py, test_rules_damage.py
```

## Licence

PolyForm Noncommercial 1.0.0: free for personal use, study, research and noncommercial organisations. Companies can evaluate it free for 60 days, without production use. Other commercial use needs a [written licence](COMMERCIAL.md). See [LICENSE.md](LICENSE.md). To cite, see [CITATION.cff](CITATION.cff).

Copyright (c) 2026 Sofia Budman ([sofffik](https://github.com/sofffik)). Built with AI coding agents under the author's direction. Related: [mlcodec](https://github.com/sofffik/mlcodec), lossless compression of model weights and numeric arrays.
