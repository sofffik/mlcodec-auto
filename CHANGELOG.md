# Changes

## 0.5.1 (2026-12-30)

- Published on PyPI: `pip install mlcodec-auto`. Links on the PyPI page point to the files of this version. The code of the package is the same as in 0.5.0.

## 0.5.0 (2026-12-24)

- `laws(table)` and `series_laws(x)`: the search for laws between columns and in a series.
- The judge of the laws is written in C++ and works on several threads; a plain Python version is kept and compared with it in the tests.
- Approximate laws are marked, need simple constants as a witness, and are refused when their error is as large as the numbers.
- The simplest numbers win when they lose no more than a few rows: `HCT = 0.1 * RBC * MCV`, not `0.1004 * RBC * MCV^0.999`.
- Plain sums of many columns (tested up to 90 terms), and plain sums in small tables: `y = a + b` in 20 rows comes out as such, not as `y = a + 0.999 * b + 0.03`.
- An exact law needs misses of the size that rounding makes, to both sides: `a + b + 1` or `a + b - 1` is not called `a + b`, nor is `a + b + flag`.
- Numbers printed with one or two significant digits are read as such, so `x = 0.1 * y` between two rough columns is no longer called exact; sums of amounts that are round by nature are still found when the amounts span more than one decade. Tables of such columns take 2 to 4.5 times longer.
- The share of a product counts all rows, also those with a quantity of 0, 1 or 2.
- Columns without numbers, and numbers too large for float64, are left out with a warning.
- `decompress`: `max_bytes` holds for sets of arrays too.
- `find(values)`: the grid behind numbers, without a blob.
- The byte format of `compress` is version 6 and may still change.
- Tests on GitHub on Linux, Windows and macOS.
- Companies can evaluate the package free for 60 days, see [COMMERCIAL.md](COMMERCIAL.md).
