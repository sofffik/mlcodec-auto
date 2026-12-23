# How it works, in plain words

You give the program a table of numbers. It gives back formulas that connect the columns, such as `hits = avg * atBats`, and says for each one how many rows agree and how strong the evidence is.
Nobody tells it what the columns mean or which formulas to expect. Column names are used only for printing.

<picture><source media="(prefers-color-scheme: dark)" srcset="images/how-dark.svg"><img alt="Five steps: read the numbers, build formulas, quick screen, strict judge, remove repeats" src="images/how-light.svg" width="920"></picture>

## 1. A printed number is an interval

Most numbers in a table are rounded. `43.1` means "somewhere between 43.05 and 43.15". So a true formula need not fit to the last digit, and it would be wrong to ask for that. (Counts are exact; this reading is tried first.)
The right question is: *can the formula be exactly true, given how the numbers were rounded?*

<picture><source media="(prefers-color-scheme: dark)" srcset="images/rounding-dark.svg"><img alt="A row agrees when the interval of the formula and the interval of the printed number overlap" src="images/rounding-light.svg" width="920"></picture>

The program first works out how each column was rounded (one decimal? four significant digits? whole numbers?) from the numbers themselves.

## 2. Build formulas from simple pieces

Each column can enter as it is, or as its logarithm, square, square root, reciprocal, exponential, sine or cosine. Two columns can be multiplied or divided.
Two to four such pieces are added up. That covers a lot: a product is a sum of logarithms, and a power law is too. Simple shapes come first, and a law that is already known and holds on nearly all rows is not searched again with more columns.

## 3. A quick screen

A table of 50 columns gives millions of candidates. Each gets a cheap test: take a few random rows, work out the numbers in the formula from them, and see whether *other* rows agree. Nearly all fail at once.

<picture><source media="(prefers-color-scheme: dark)" srcset="images/search-dark.svg"><img alt="Animation: on 892 asteroids a straight line agrees with 149 rows, a square root with 10, a = per_y^(2/3) with all 892" src="images/search-light.svg" width="920"></picture>

Three candidates on real orbits of asteroids: a fitted straight line agrees with 149 of 892 rows, a square root with 10, and `a = per_y^(2/3)`, Kepler's third law, with all 892.

## 4. A strict judge

With millions of candidates, some fit by luck. So the judge keeps an account in **bits**. Each bit halves the probability that such agreement comes about in a simple model of chance. A law needs 10 bits after all costs. The model is a simplification, so the real rate of false laws was measured on tables where the truth is known.

* **Income:** every row that agrees, if it would not have agreed by luck. Ten copies of one row count once.
* **Costs:** every digit of a constant (`782.347` costs more than `2`), every unusual function, and every formula tried before this one. Search longer, and the bar gets higher.

<picture><source media="(prefers-color-scheme: dark)" srcset="images/judge-dark.svg"><img alt="A law on 20 rows: 122.9 bits of evidence, minus 58.1 for constants, 11.2 for formulas tried and 3.9 for forms, leaves 49.8; 10 are needed" src="images/judge-light.svg" width="920"></picture>

In this example 20 rows were enough to find the constant 782.347 keV, which is the difference between the masses of a neutron and a hydrogen atom. (It depends on the sample: in our trials 20 other rows were enough in most cases, 12 rows never.)

Four more guards:

* **An ordinary rival.** Height and weight are related, but not by an exact law. If "roughly related, with errors" describes the numbers better than the exact formula does, the formula is not accepted. In small tables even a draw is not enough.
* **Every column must be needed.** If a column can be replaced by a guess from the others without harm, it does not belong in the law.
* **Misses must look like rounding.** If a formula misses nearly always to the same side, by more than one rounding can do, something is missing in it: `total = b + c` when the true sum has a third, small part.
* **A twin table.** The same search runs on a copy of the table whose numbers were moved by a few last digits. No exact law should hold there. Whatever is "found" there raises the bar for the real table.

## 5. Remove repeats

If `A = N + Z` and `NZ = N - Z` are known, then `A = NZ + 2 Z` is no news. A law that follows from simpler ones is left out.

## Exact and approximate laws

*Exact* laws are written with `=`. They hold within the printed digits, on the share of the rows that is printed with them.
*Approximate* laws are written with `~`. Their misses are usually wider than the rounding, or they fit within it but did not pass the strict test, so the fit alone proves little. They need another witness: the constants, left completely free, must come out as plain numbers. If a free fit gives
the powers 2.0003 and -0.9998, each known to about 0.0003, that is hardly luck. Approximate laws are weaker statements, and they are always marked.

## What a law does not say

A law is a fact about these rows. It does not say what causes what. It may hold only within the range of the table. And several formulas may fit when the numbers are coarse; the program prints the one that holds on most rows, and the simplest one when they differ by less than 0.5 % of the rows.

The formulas behind all this are in [MATHS.md](MATHS.md). What it found, and where it failed, is in [RESULTS.md](RESULTS.md).
