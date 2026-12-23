# The mathematics

This page states what the program computes. The code is in `src_c/fdlw.c` (screen), `src_c/fdlj.cpp` (judge) and `mlcodec_auto/_engine.py` (the same judge in Python, kept as a check). For the idea without formulas see [HOW_IT_WORKS.md](HOW_IT_WORKS.md).

**Contents:** [1 Rounding](#1-numbers-and-their-rounding) · [2 Laws](#2-what-a-law-is) · [3 Allowance](#3-the-allowance-of-a-row) · [4 Families](#4-families-of-formulas) · [5 Screen](#5-the-screen) · [6 Judge](#6-the-judge) · [7 Approximate laws](#7-approximate-laws) · [8 Twin](#8-the-twin) · [9 Repeats](#9-laws-that-follow-from-others) · [10 What is proved](#10-what-is-proved-and-what-is-measured)

## 1. Numbers and their rounding

A printed value $x$ stands for the interval $[x-h,\ x+h]$. The half width $h$ is read from the column itself. Four ways to print a column are compared by the average number of digits they need: a fixed number of decimals, a fixed number of
significant digits, a number of digits of its own for every value, and "not printed" (a full float). The cheapest wins; numbers that do not fit are exceptions with their own digits. A column whose numbers have one or two significant digits and different sizes (10, 200, 3000) looks the same whether it was
rounded to that many digits or is exact and round by nature. For such a column the screen of section 5 runs twice, with the half widths as read and with the smallest half width of the column for all its values, and the judge of section 6 also tries the reading without any rounding.
A column of one decade (10 to 90) has one half width for all values and does not get the second reading; this is a known gap ([RESULTS.md](RESULTS.md#the-current-version)). For a column with $d$ decimals $h = \tfrac12 10^{-d}$; for a
float32 column $h$ is half the spacing of float32 numbers at $x$; for a full float64 column it is $2^{-40}$ of the largest value, because computed numbers carry the errors of their computation.

## 2. What a law is

An **atom** $A_j$ is a column under one of the functions $x,\ \ln|x|,\ x^2,\ 1/x,\ 1/x^2,\ \sqrt x,\ e^x,\ \sin x,\ \cos x$ (and the logarithms of sine, cosine, tangent, hyperbolic sine), or a product of two such factors. A **law** is a relation

$$\sum_{j=1}^{m} c_j A_j(x) + c_0 = 0 ,\qquad c_t = 1 \text{ for one atom } t .$$

With logarithms this covers products and powers: $\ln a = \tfrac23 \ln P$ is $a = P^{2/3}$.

## 3. The allowance of a row

For the true values the sum is zero; for the printed ones it is not. To first order the rounding of the columns can move it by

$$T = \sum_{i} h_i \left| \sum_j c_j \frac{\partial A_j}{\partial x_i} \right| + \varepsilon \sum_j |c_j A_j| ,$$

where $\varepsilon$ covers the arithmetic of the computer. A row **agrees** when $|R| \le T$, with $R = \sum c_j A_j + c_0$. A column that enters two atoms moves both together, so its derivatives are added before the absolute value is taken.

Several readings of the rounding are tried: no rounding at all; whole-number columns taken as exact, in tables that have other columns too; only the column whose rounding matters most (the maximum over $i$ instead of the sum); all columns; one single column rounded. Each law keeps the reading that explains most rows; when two explain about as many (within 0.5 %), the one with the shorter formula.
Measured against its own reading the misses must also have the right size: rounding errors spread evenly over $[-h, h]$ have the variance $h^2/3$, so with several rounded columns the typical miss is $\sqrt{\sum_i (h_i g_i)^2/3}$ ($g_i$ the derivative by column $i$). A law whose misses are more than $1.4 + 1.5/\sqrt n$ times as large is refused: in whole numbers $a+b\pm1$ always stays within the allowance of $y=a+b$ but is not that law.

Rounding errs to both sides. Among the misses that are larger than 1.5 times what the most important column alone can cause, if 80 % or more have the same sign, and this is no accident ($|n_+ - n_-| > 2.6\sqrt{n_+ + n_-}$, and $|\sum R| > 2.6\sqrt{\sum R^2}$ over the agreeing rows), the law is refused: a small term is missing (`total = b + c` where the true sum has a third column of 0 and 1). A refused law with a constant other than 0 (not a pure product of powers) gets a second try under the readings with rounding, if at least 40 % of the rows agree: the constant becomes the shortest decimal within one standard error of the mean of the agreeing misses. In a sum of whole numbers the constant must be whole, and the misses must not be too rare: if their mean square is below 0.45 of what rounding makes (in small tables below $1 - 4/\sqrt n$, if that is less), the numbers were not rounded, and the law is judged without rounding (it then holds on fewer rows, and says so).
Numbers that were cut off instead of rounded (ages) err to one side too, so a sum of several of them may be refused.

## 4. Families of formulas

Sets of 2, 3 or 4 atoms are listed family by family, simple shapes first: sums, products, sums of squares, sums of reciprocals, angles, a product inside a sum, and so on. A family that would exceed `budget` sets keeps the columns that stand nearest to each other in the table,
so a wide table is **not** searched in full. Longer plain sums are found in another way: all columns are fitted to one, and those not needed are taken out one by one; sums of neighbouring columns are tried directly. Sets that contain an exact law already found on more than 90 % of the rows are skipped. Columns with fewer than three different values take no part.

## 5. The screen

For each set, on random rows:

1. **Fit and count.** Draw $m+3$ rows, fit the coefficients by least squares with weights $1/T$, and count the agreeing rows among 160 others. Repeated 5 to 16 times, less often in large families, so that a draw without spoiled rows is likely: with 3 atoms and 16 draws 87 % when the law holds on 70 % of the rows, 53 % at 60 %, 22 % at 50 %.
2. **Signs.** Coefficients $\pm1$ with a given constant. Nothing is fitted, so a few rows suffice.
3. **Plain numbers.** A robust fit; do the coefficients come out near simple numbers? This finds approximate laws (section 7).

The sets that pass are sorted, and the best go to the judge: at most 4,000 of a family, 12 for the same columns, 1,500 groups of columns; after 300 groups in a row without a law the family is left.

## 6. The judge

**Fit.** Weighted least squares, repeated with rows left out that miss by far; where that fails, the best of 80 fits through the smallest possible number of rows. Then the constants are replaced, one after the other, by the simplest numbers that lose hardly any rows and do not make the misses clearly larger (at most 0.5 % of the rows; the misses may grow by 3 % on average, by 12 % for a clearly shorter number, and by more in small tables, because a free fit to few rows comes too close): a fraction, a multiple of $\pi$, $\ln 10$ or $180/\pi$, or a short decimal.

**(a) The shape of the misses.** Let $z = |R|/T$. Under an exact law with some spoiled rows, $z \le 1$ on most rows and anything on the rest. Under an ordinary error, $z$ follows a smooth density of some width. Both are mixtures with the density $g$ of the misses after shuffling the largest term:

$$L_0 = \max_w \sum \log_2\big(w\,[z\le1] + (1-w)\,g(z)\big),\qquad L_1 = \max_{w,\,s} \sum \log_2\big(w\,f_s(z) + (1-w)\,g(z)\big)$$

(counts in ten bins; $f_s$ normal, Cauchy or two-sided exponential, never narrower than rounding itself). If $L_0 < L_1$ there is no exact law.

If more than 20 % of the rows miss but nearly all of them (over 80 %) by less than three allowances, where fewer than 40 % of the shuffled rows come that near, this is noise, not a law with exceptions, and the set is refused too.

**(b) Evidence.** A table needs 12 rows, and at least 10 must have all values; 8 different ones must agree, and 40 % of all (the screen in section 5 asks for a little more, so in practice about half, or 60 % when constants are fitted). Let $q$ be the share of agreeing rows. For each column $i$, its part of the law is replaced by a guess from the other terms but one (the worst choice counts) plus the error of that guess from another row. Let $p_i$ be the share that would still agree. The evidence is a relative entropy times the number $n_\text{eff}$ of *different* rows, and the weakest column decides:

$$E = \min_i\ n_\text{eff} \left( q \log_2 \frac{q}{p_i} + (1-q) \log_2 \frac{1-q}{1-p_i} \right).$$

This is the exponent in Chernoff's bound for $n_\text{eff}$ independent rows that agree by chance with the probability $p_i$. Since $p_i$ is estimated from shuffled rows, it is never taken below $0.25/n$, nor $q$ above $1-0.25/n$; when every row agrees and no shuffled one does, $E$ depends on $n$ alone.

When a column has few distinct values, each on many rows, the law fixes only one number per value; $E$ is then limited by the bits these numbers are worth.

**(c) Costs.** A constant $x$ costs the length of its shortest description,

$$C(x) = \min\big( 1 + 3.32\, d,\ \ 3 + 1.66 \log_2 a + 1.66 \log_2 b \big) + 2\max(0,\ \log_2(1+|\log_{10}|x||) - 2)$$

for $d$ significant digits or $x = a/b$ (10 bits more for a multiple of $\pi$, $\ln 10$ and the like; fractions are looked at only when the digits would cost more than 8 bits); 0 costs nothing, a power of ten costs 1 bit, a minus sign of a factor 1 bit. In a product of powers the constant is priced as printed, $e^{c_0}$. Every function other than $x$ costs $\log_2 13$, once a law; logarithms are free where the law is a pure product of powers. When only some terms are logarithms, their base is free: a factor $c$ may be priced as $c \ln 10$ or $c / \ln 10$ for 2 bits more. Below, $\sum_j C(c_j)$ contains the costs of signs and functions. With $N$ sets tried so far and $m$ atoms, a law is accepted when

$$E - \sum_j C(c_j) - \log_2(N+1) - \log_2(5m) > 10 .$$

**(d) An ordinary rival.** For each column, the program also fits a smooth relation to the others: straight or bent, in the numbers or in their logarithms, with errors of free size (normal or exponential) and a few spoiled rows. Each of its coefficients $x$ costs $\log_2(1 + |x|\sqrt n / s)$ bits, with $s$ the size of its errors. At most 1,500 rows are compared. Let $G$ be the gain of the rival over the law in bits, the law with its constants as fitted. The law stands only if ($n$ here is the number of different rows compared)

$$G + \sum_j C(c_j) \le 0.05\, n - 10 .$$

In small tables the law must be clearly better than the rival; a draw is no proof. Above 200 different rows a small lead of the rival, up to 0.05 bits a row, is tolerated. With too few rows for this comparison (fewer than twice the columns of the law) only laws whose factors are all $\pm1$ and whose constant is 0 are accepted (sums, differences, products, ratios).

*Example (`docs/images/judge-light.svg`):* 20 nuclei, `binding_per_A = 782.347 * N / A - mass_excess / A + 7288.97106`. $E = 122.9$, constants and the function $1/x$ $58.1$, $\log_2 2300 = 11.2$, $\log_2 15 = 3.9$; what is left is $49.8 > 10$ (rounded parts).

## 7. Approximate laws

Only laws of at most 4 terms, held by at least 60 % of the rows. When the misses are wider than the rounding, (a) says nothing for the law. The witness is then the coefficients. Let $\hat c_j$ be the free fit with standard error $e_j$, and $c_j$ a simple number close to it. The gain of coefficient $j$ is

$$\min\left(40,\ \log_2 \frac{|\hat c_j|}{\max(|\hat c_j - c_j|,\ e_j)}\right) - C(c_j) .$$

The sum over the coefficients, less the costs of the search, must exceed 10 bits, and the evidence $E$ of section 6 at the wider allowance must pay all costs as well. The constant $c_0$ counts too, measured against the spread of the target, and never less than 0. The standard errors are widened when the rows repeat few values,
and when neighbouring rows miss alike (factor $\sqrt{(1+\rho)/(1-\rho)}$, with $\rho = \sin(\pi s/2)$ from $s$, the mean product of the signs of neighbouring misses, between $-1$ and 1, when it is significant). A law is refused if it does as well without one of its terms, or if its error is as large as
half of its largest term on most of the rows where that term is largest (the top tenth). A form that is not itself an ordinary smooth relation may earn 25 bits if no such relation comes near it and nothing explainable is left in the misses.

## 8. The twin

Every number of the table is moved by 2 to 6 units of its last digit, in a random direction. Relations of columns with several digits stay close, exact laws are destroyed. The same search for exact laws runs on this twin, and the best exact "law" found there is the bar that exact laws of the real table must exceed. This is related to knockoffs and to decoy searches.
On our lists of tables the bar was always 0; on some spreadsheets it was not ([RESULTS.md](RESULTS.md#spreadsheets-the-real-ar-benchmark)).

## 9. Laws that follow from others

At a point of the table, each law $F_k = 0$ has a gradient in the space of the columns. A law whose gradient lies in the span of the gradients of simpler laws, by the median over 24 sampled rows on which it holds (what is left over is below 2 %), follows from them there and is not listed.
"Simpler" means exact before approximate, then the larger share of rows (rounded to 0.1), then the shorter formula. Before this, imitations are dropped: a law on fewer than 90 % of the rows that mostly fails where a shorter one, on the same columns or some of them, fails; a law that needs the rounding where a shorter one of the same columns holds without any; and, for up to 5 columns of whole numbers, a formula (not itself a plain sum or a pure product of powers) where the plain sum of the same columns, read as strictly, does about as well. A law that holds on clearly fewer rows than those around it is left out when they give a relation of the same columns.

## 10. What is proved and what is measured

If a description of the data that was fixed in advance is $B$ bits shorter than the true distribution's own code, this happens with probability at most $2^{-B}$ (Markov's inequality). This is why bits are the right currency, and why paying $\log_2 N$ for $N$ tries is fair. But the evidence $E$ is no code length: it is the exponent of a bound for independent rows and a known $p_i$. Several parts are
**not** covered by either argument: $p_i$, the densities and the coefficients are estimated from the same rows, the derivative is first order, rows of a time series are not independent, and the numbers 10, 0.05 and 25 were chosen by us. So 10 bits is not a promise of "1 in 1000". The rate of false laws was therefore
**measured** on tables where the truth is known; see [RESULTS.md](RESULTS.md#false-laws).

What is published by others and what we have not found elsewhere is listed in [NEW_OR_NOT.md](NEW_OR_NOT.md).
