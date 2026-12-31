# Guide: from an unknown table to its formulas

**Contents:** [Install](#1-install) · [A first table](#2-a-first-table) · [Your own file](#3-your-own-file) · [Read the answer](#4-read-the-answer) · [Find wrong rows](#5-find-the-wrong-rows) · [Time and memory](#6-time-and-memory) · [Where it fits](#7-where-it-fits) · [When something is odd](#8-when-something-is-odd) · [Questions](#9-questions)

## 1. Install

```
pip install mlcodec-auto
```

One line. The only package it needs is numpy, and pip brings it. Ready packages for Linux (x86-64 and ARM64), macOS and 64-bit Windows need no compiler. A small part is written in C and C++; where there is no ready package, it is built during the installation:

| system | what you need to build it |
|---|---|
| Windows, 64 bit | nothing: pip fetches a compiler (`ziglang`, about 80 MB) for the build. The first installation takes several minutes (9 on our laptop) |
| Linux | gcc or clang with C++17 (`sudo apt install g++`) |
| macOS | the command line tools (`xcode-select --install`). Tested with Python 3.9 on an Intel processor and 3.13 on an Apple one |

Python 3.9 or later. It runs **on the processor (CPU)**; no graphics card is needed, and none is used.

## 2. A first table

A shop's orders with six columns and no description. Two totals are typed wrong on purpose. The whole program is [examples/orders.py](../examples/orders.py):

```python
import mlcodec_auto as ma
for law in ma.laws(t):       # t: a dict of columns
    print(law)
```

```
vat = 0.17 * net   [linear; 100 % of 800 rows; 9201 bits]
total = ship + 1.17 * net   [linear; 99.75 % of 800 rows; 7473 bits]
net = qty * price   [power; 100 % of 800 rows; 461 bits]
```

So the tax is 17 %, the total is net + tax + shipping, and two rows of 800 do not follow. Nobody told the program what the columns mean.

## 3. Your own file

```python
import pandas as pd, mlcodec_auto as ma
d = pd.read_csv("table.csv", float_precision="round_trip")
for law in ma.laws(d):
    print(law)
```

`float_precision="round_trip"` matters: without it pandas may change the last digits, and exactness lives there. pandas is needed only to read the file. Columns of text are left out with a warning.

## 4. Read the answer

`total = ship + 1.17 * net   [linear; 99.75 % of 800 rows; 7473 bits]`

- `=` means exact: true within the rounding of the printed numbers. `~` means approximate, a weaker statement.
- `99.75 % of 800 rows`: the share of rows on which it holds. **Look at this first.** 800 is the number of rows that could be tested; compare it with the length of your table.
- `7473 bits`: the evidence left after all costs. At least 10 are needed; near 10 to 30, be careful.

As numbers: `law.formula`, `law.share`, `law.rows`, `law.bits`, `law.exact`, `law.constants`. All fields: [API.md](API.md).

## 5. Find the wrong rows

A law with a share of 95 to 99.9 % often points to errors. Work the formula out and look at the rows that miss:

```python
miss = abs(d.total - d.net - d.vat - d.ship) > 0.025      # a few halves of the last printed digit
print(d[miss])
```

In the example above these are rows 30 and 411, the two we had spoiled.

## 6. Time and memory

Measured on a laptop with 4 threads; the peak is for the whole process ([raw numbers](../results/laws/memory.txt)):

| table | time | peak memory |
|---|---|---|
| 10 columns, 1,000 rows | 0.7 s | 80 MB |
| 10 columns, 100,000 rows | 1.0 s | 180 MB |
| 20 columns, 100,000 rows | 4.1 s | 350 MB |
| 20 columns, 1,000,000 rows | 10 s | 1.4 GB |
| 60 columns, 100,000 rows | 39 s | 1.6 GB |

Columns cost more than rows: the search looks at most at some thousand rows, then checks each law on all of them. To make it faster: leave out columns you know, `approximate=False`, or a smaller `budget`.

## 7. Where it fits

On exact formulas between numeric columns, not on noisy trends. [USE_CASES.md](USE_CASES.md) goes field by field: what was verified on real tables, what is only plausible, and what to use instead.

## 8. When something is odd

| you see | why | what to do |
|---|---|---|
| `no working C compiler found` | Linux or macOS without a compiler | install one, see section 1 |
| the build works, but `import` fails inside the source folder | Python takes the folder instead of the installed package | run from another folder, or `python build_lib.py` once |
| an empty list | fewer than 12 different rows, or noise wider than the rounding, or a formula outside the vocabulary | see [what is not covered](API.md#laws) |
| `rows` is smaller than your table | missing values, codes such as 9999, zeros under a logarithm. A largest value that stands on many rows, far from the others (5000 among amounts of 10 to 500), is taken for such a code | clean the column, or accept it |
| a known law is missing | its columns were rounded or changed after the calculation; or a smooth relation explains the rows as well | give the columns with all their digits |
| `x = 0.1 * y` between columns with one digit | with so few digits several formulas fit | do not trust it without more digits |
| it takes minutes | many columns, above all columns with only one or two digits: these are looked at twice | see section 6 |

## 9. Questions

How it differs from PySR, a correlation matrix and other programs, whether a law can be trusted, how large a table may be, the licence: [FAQ.md](FAQ.md).
