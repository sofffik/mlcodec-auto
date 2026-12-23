# Interface

**Contents:** [Laws](#laws) · [The grid alone](#the-grid-alone-without-a-blob) · [Lossless coding](#lossless-coding-of-arrays) · [Limits of the coding](#limits-of-the-coding)

## Laws

`ma.laws(table, names=None, approximate=True, budget=600000)` -> a list of `Law`: the exact ones first, each kind sorted by evidence.

- `table`: a dict of 1-D columns, a pandas DataFrame, or a 2-D array (then `names` says what to call the columns; without it `x0`, `x1`, ...). Missing values: nan, or a masked array.
- Left out with a warning: columns without numbers (text, dates, true / false); whole numbers of 2^53 and more, and columns that change only after their first 8 digits (subtract an offset from these first).
- `approximate=False`: only exact laws. `budget`: how many sets of terms each family of formulas may try; more finds more in wide tables and takes longer.

`ma.series_laws(x, name="x")` -> the laws of one series in its order (at least 60 values). Rounded series are hard for it: a parabola printed with 3 or 4 decimals was not found, unrounded it is.

`Law` has these fields:

| field | meaning |
|---|---|
| `formula` | the text; `=` for exact laws, `~` for approximate ones. Constants have 10 digits, or more when the law needs them |
| `target`, `inputs` | names of the columns: the one on the left, and the others |
| `share`, `rows` | the part of the rows on which it holds, and the number of rows that could be tested: rows that have all values and, for formulas with logarithms or divisions, values for which these mean something. Compare `rows` with the length of your table |
| `exact` | it holds within the rounding of the printed numbers. This includes rounding of the inputs: `y = a + b` in whole numbers may be off by one on some rows, if the numbers were rounded before they were added. So an error of one last digit in a sum of whole numbers may not show in `share` |
| `error` | for an approximate law: how many roundings wide the misses are, for 98 % of the rows that fit |
| `bits` | evidence left after all costs (at least 10 for `laws`; `whole numbers` and `decimals` of `series_laws` have 0) |
| `constants` | term -> number, `const` for the constant; for `power` and `angle` laws it is the logarithm of the printed factor |
| `kind` | see below |

Kinds of `laws`: `linear`, `squares` (sums of squares), `power` (products of powers), `angle` (products with sine, cosine, tangent), `function` (two columns), `mixed`, `equal` (two columns are the same),
`rounded` (a coarse column is the rounding of a formula, `month = round((day + 10) / 30)`), `alike` (two columns are close, which is no law).
Kinds of `series_laws`: `constant`, `whole numbers`, `decimals`, `grid`, `function of a grid`, `arithmetic`, `geometric`, `polynomial` (formulas in t), `period`, `mirror`, `recurrence` (from the last 1 to 3 values).

Settings from outside: `MLCODEC_AUTO_THREADS=n` (else all cores, 16 at most), `MLCODEC_AUTO_TALK=1` (print each family of formulas), and for tests `MLCODEC_AUTO_SLOW=1` (the judge in Python) and `MLCODEC_AUTO_PLAIN=1` (no AVX2).

Time: seconds for most tables on 8 cores, minutes for wide ones (7.5 minutes for 127 columns and 400,000 rows; memory in [GUIDE.md](GUIDE.md#6-time-and-memory)). `approximate=False` or a smaller `budget` is faster.

How a law is found and accepted:

1. Terms are built from the columns by a small vocabulary (the column itself, logarithm, square, reciprocal, root, exponential, sine, cosine, and products or ratios of two)
   and combined in order of complexity. When a family has more sets than `budget`, the columns nearest to each other are kept, so wide tables are not searched in full.
2. A set passes when a constant plus a combination of its terms is zero within the rounding of the numbers. How each column was rounded is read from its numbers.
3. The judge asks: do the misses look like rounding plus spoiled rows, or like an ordinary smooth error; does the law describe the table clearly better than a smooth relation
   with errors of free size (details in [MATHS.md](MATHS.md#6-the-judge); with too few rows to compare, only laws with factors of 1 or -1 and no constant are accepted: sums, differences, products, ratios); does every column carry weight; do the digits of the constants and the number of formulas tried leave at least 10 bits.
4. An approximate law needs another witness, since its misses say nothing: its constants, fitted freely, must come out as simple numbers, to more digits than they cost, and
   no term may be left out without loss.
5. The search is repeated on a twin of the table whose numbers were moved by 2 to 6 last digits. The best exact law of the twin is the bar for the table.
6. A law that follows from simpler ones is not listed. The same relation can be written in several ways: `gap = lumo - homo` and `lumo = homo + gap` are one law.

Not covered: terms outside the vocabulary (an unknown shift inside a power, an exponential of a ratio such as the dew point formula, a cosine of a difference of two columns);
laws of more than 4 terms other than plain sums; laws that hold on fewer than about half of the rows, or 60 % when constants must be fitted; a / (a + b); whole-number division and other truncated numbers in sums.

**Good to know before you use it:**

- A column with only one or two different values (a flag, a quantity of 1 or 2) takes no part in the search. `total = b + c + flag` is therefore not found.
- At least 12 rows are needed; with fewer the list is empty. Sums of 4 and more columns that do not stand side by side need about 40 rows.
- Codes for a missing value are removed: a largest or smallest value that stands on 3 or more rows, farther from the rest than the rest is wide (`9999`), counts as missing. `rows` shows it.
- Angles: the unit is guessed from the largest value (up to 2 pi: radians; up to 24: hours; up to 360: degrees). A column of degrees that never exceeds 24 is misread; convert it to radians first.
- Columns of Python objects (a list with `None`, `Decimal`) are left out with a warning; make them float with nan.
- A law on 80 to 100 % of the rows is worth a look at the other rows. When more than 20 % of the rows miss, and nearly all of them by only a few last digits, the law is not reported at all.
- A number in a formula that equals a column with one value is printed as the name of that column.

## The grid alone, without a blob

For a caller with a predictor and an entropy coder of its own (one model for many files, say):

```python
g = ma.find(distinct_values)       # None, or a Grid; collect the values from as many files as you like
n, on = g.index(x)                 # int64, and a mask: on where g.values(n) is x bit for bit. Keep x[~on] yourself
x = g.values(n)                    # any whole n, also outside the range seen
head = g.to_bytes(); g = ma.Grid.from_bytes(head)       # 5 to about 30 bytes
```

Fields: `dtype`, `step`, `reference`, `first_n`, `last_n` (what was seen, not a limit), `exact`, `corrections`, `step_fraction`, `step_range`.
`g["step"]` works too. A value is `dtype(reference + n * step)`: two separate float64 operations and one rounding, never a fused one, so the bits do
not depend on the machine. A step kept as float32 needs no other rule: `(float32(k) / 2048) * float32(pi)` is this formula with the step
`float32(pi) / 2048`, for |k| below 2^29.

Many steps rebuild the same values. For float32 `find` prefers a grid through 0 and then takes the step least likely to fit by chance: a simple
fraction (`5/68`), a simple multiple of pi, or a float32 number. That is a guess, not a proof: `step_range` tells how much freedom was left. For float64 the fitted step and
reference are returned, or shorter decimals next to them when those miss fewer values. Printed float64 decimals are `n / 100`, not `n * 0.01`: this
formula misses some of them by one last bit (the mask says which); `compress` has a form of its own for them. -0.0, nan and infinity are never on the grid.
Fewer than 16 distinct values give `None`: a step would fit them by chance. A grid that was rounded to float32 and then scaled is found only in part;
if the distinct values are few, a table of them is the better answer.

## Lossless coding of arrays

One array in, bytes and a description of the structure found out. No dependency on `mlcodec`.

```python
import mlcodec_auto as ma

blob, info = ma.compress(a)              # a: float32 / float64, any shape; the last axis is time or x
b = ma.decompress(blob)                  # same dtype, shape and bytes as a

info = ma.analyze(a)                     # the description alone, nothing coded
info = ma.describe(blob)                 # the description from the bytes, without decoding
```

`Structure` (what `info` is; every field is plain Python and `info.to_dict()` is JSON-ready):

| field | meaning |
|---|---|
| `kind` | `"decimal"`, `"scale"` (n x step), `"affine"` (reference + n x step), `"levels"` (few distinct values; `step` and `reference` are filled by `compress` when these values also lie on a grid), `"digits"` (every value has `digits` significant decimal digits, times `factor`), `"mixed"` (every value has its own number of decimals, or is a float32: columns joined from several sources; no step to report), `"none"` |
| `step`, `reference` | floats; for `decimal` also the exact fraction `step_fraction = (g, M)` |
| `unit` | a readable guess with its error, e.g. `"2*pi/4096"`, `"1/1000"`, `"2^-7"`, or `None` |
| `rounding` | the order that rebuilds the values: `"f64->f32"` or `"f64"`; else `None` |
| `corrections` | how many values need a stored correction; `0` = the formula alone rebuilds every bit |
| `exceptions` | how many values are off the grid and stored whole (nan, infinities, strays) |
| `step_range` | the interval of steps consistent with EVERY value, or `None` when no single-rounding grid fits |
| `n_min`, `n_max` | range of the whole numbers |
| `digits`, `factor` | for `digits` only: how many significant digits, and the number they were multiplied by (`1.0` = none, e.g. `23.06035` = a unit conversion) |
| `stored` | `True`: the blob is written with this structure; `False`: it was found, but the plain form was no larger and was written instead (`describe` then reports `none`); `None` from `analyze` |
| `bits_per_value`, `bits_plain` | with the structure, and without it (above 160,000 values `bits_plain` may be estimated from a sample) |

Options: `ma.compress(a, axis=0)` gives every slice along an axis its own structure (channels, levels, hours) and returns a list
in `info.parts`; `effort=0|1|2`; `threads=n`. `hint` is reserved and has no effect in this version.

A step no wider than the distance between neighbouring floats at the largest value is never reported (`none`): every array of that type and
range lies on such a grid. The blob may still use it when that saves bytes.

`ma.decompress(blob, max_bytes=N)` refuses a blob that claims a larger array before taking memory; set it for blobs from outside.

Guarantees: every blob is verified by a full rebuild before it is returned; a structure is used only when it makes the
result smaller; damaged bytes raise `ValueError`.

A build reads only its own format version (now 6) and refuses others with `ValueError`; the format is not fixed before 1.0. `digits` is reported for plain printed
numbers too, when their range is so wide that no common decimal grid is smaller.

## Limits of the coding

- Only `float32` and `float64`; other types raise `TypeError`. `axis` needs an array of two or more dimensions.
- The whole array is held in memory, several times over while it is coded and verified. Encoding is slow: about 2 MB/s on one core (`effort=0` is about twice as fast and 9 % larger on average); see [RESULTS_CODING.md](RESULTS_CODING.md).
- `describe` does not check the checksum (that needs the rebuilt values); only `decompress` proves a blob is intact.
- `analyze` reports what the search finds; `compress` may choose another form if that one is smaller. When the plain form is no larger, it is written, `info.stored` is False, and `describe` has nothing to report.
- `step` is a fitted value: for float32 of kind `scale` or `affine`, `step_range` gives every step that fits; for `decimal` and for float64 it is not filled. Data computed as `n * step` may be reported as `affine`, with `reference` equal to the smallest value.
- A field that does not apply is `None`. With `axis`, a field is `None` at the top level when the slices differ.
- Without the C libraries a numpy fallback is used for the coding: slower, larger output, and it cannot read blobs that were written with the C integer coder (it raises `ValueError`). `laws` needs the C libraries.
- The byte format may still change. It is not the format of `mlcodec`.
