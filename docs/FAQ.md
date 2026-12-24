# Questions

What to do when something looks odd is in the [guide](GUIDE.md#8-when-something-is-odd).

## Choosing a tool

### How do I find out which columns of a CSV file are calculated from other columns?

`pip install` this package, read the file with pandas and call `ma.laws(df)`. It prints the formulas it finds between numeric columns, with the share of rows on which each one
holds. You do not name a target column, and you do not have to know what the columns mean. [The guide](GUIDE.md#3-your-own-file) has the lines to copy.

### How do I find wrong rows in a table?

Look for a law with a share of 95 to 99.9 %. The rows on which it fails are the ones to check. [examples/orders.py](../examples/orders.py) finds two typing errors in 800 orders
this way. Errors that follow no formula are not found.

### How is it different from symbolic regression, such as PySR?

Symbolic regression looks for the best formula for one column that you choose, with errors of any size. This program looks at all columns at once and asks which formulas can be
exactly true for rounded numbers. For noisy data take symbolic regression.

### How is it different from a correlation matrix?

A correlation says that two columns move together. A law gives the formula, also with three or more columns, and says on how many rows it is true. `area = width * height` can
hold on every row while both correlations are far from 1.

### How does it compare with Auto-Relate, TaCLe and Virtual?

On 14 tables that none of the programs had seen, it named 52 of 89 known laws, Virtual 16 and TaCLe 13. On spreadsheets it is behind: it found 61 % of the labelled formulas of the Real-AR
benchmark within 60 s a table, and Auto-Relate reports 85 % in its paper. We did not run Auto-Relate. Details: [RESULTS.md](RESULTS.md).

### Does it find dependencies such as "the postcode gives the town"?

No. It works with numbers. Use a data profiler for keys, categories and text.

## Trust

### Is a printed law true?

It is true for the rows that are named, within their rounding. It can still be an accident: in 5,257 made-up tables with closely related columns 3 exact laws were false, and smooth curves and
numbers with one digit are the weak spots ([table of false laws](RESULTS.md#the-current-version)). Check a law that matters on new rows.

### What is the difference between `=` and `~`?

`=` is exact: it holds within the rounding of the printed numbers. `~` is approximate: the misses are wider, but the fitted constants came out as plain numbers. Never quote a `~` law as
exact.

### Does a law show a cause?

No. It is a fact about these rows. Kepler's third law comes out of the asteroid table because the catalogue computes the period from the distance.

### Why was a formula that I know not found?

The usual reasons: fewer than 12 different rows; a column that was changed or rounded after the calculation; a formula outside the vocabulary, such as `a / (a + b)`; sums of round amounts that all
lie between 10 and 90; or a smooth relation that explains the rows as well. [Limits](../README.md#limits).

## Using it

### How large may the table be?

The largest one tested has 400,000 rows and 127 columns and took 7.5 minutes on 8 cores. A million rows and 20 columns took 10 s and 1.4 GB on a laptop
([time and memory](GUIDE.md#6-time-and-memory)). Columns cost more than rows.

### Does it use the GPU?

No. Neither the search nor the lossless coding uses a graphics card. A separate study in [RESULTS_CODING.md](RESULTS_CODING.md#on-a-gpu) measured what a card could bring for the coding; that code is
not part of the package.

### Is my data sent anywhere?

No. Everything runs on your machine, and the program makes no network connections.

### Why does the installation take so long on Windows?

The C and C++ part is compiled during the installation, with a compiler that pip fetches. The first time took 9 minutes on our laptop. Do not stop it.

### Is it free?

For personal use, study, research and noncommercial organisations, yes. Companies can evaluate it free for 60 days, without production use. Other commercial use needs a paid licence, see
[COMMERCIAL.md](../COMMERCIAL.md).
