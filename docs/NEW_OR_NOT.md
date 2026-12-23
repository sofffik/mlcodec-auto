# What is new here and what is not (one page)

Basis: a search of 2026-12-22 (38 queries, papers, code and patents opened; `PRIOR_ART_SEARCH.md` lists what was read and what was
only seen as a snippet). "Not found" means not found in that search, not proof of novelty.

**Published by others.** Built here independently; the credit belongs to the work in the right column.

| Part of the package | Cite |
|---|---|
| Values are a common real multiplier times whole numbers, plus a small correction, found from the values alone and restored exactly | NTT patent US 7408481 (priority 2004, listed as expired) and MPEG-4 ALS; pcodec FloatMult |
| Removing an unknown offset by differences of sorted neighbours, refining the step outward | Casey and Sadler 1995-96; Puech and Gouldieff 2024 (period estimation) |
| Decimal grid with a common divisor and exceptions | ALP; VIREL (arXiv 2607.22433) |
| Bins fitted to the data in the integer coder | pcodec latent bins (arXiv 2502.06112) |
| Whole numbers in two scales `n = g q + r` | pcodec IntMult |
| Prediction over several axes in the float domain | fpzip (Lindstrom and Isenburg 2006), Lorenzo predictor |
| Distance to the last equal value, also over whole numbers | the LZ family |
| Values printed with a fixed number of decimal digits, kept as a decimal whole number and an exponent | Elf (PVLDB 2023, significant digits), Camel, DeXOR (arXiv 2601.00695) |
| A number of decimals of its own for every value | Elf, Camel, VIREL (arXiv 2607.22433: the least decimal scale per value) |
| Keeping float64 as float32 when that is exact | common practice (for example the compact-float option of the msgp library) |
| Dictionary of distinct values, list of exceptions, asymmetric numeral systems, context modelling | standard |
| All pairs (step, offset) that satisfy every rounding interval form a polygon | digital straight lines (Dorst and Smeulders), set-membership estimation, RLIBM |

**Not found elsewhere in this search.** This is no claim to be the first.

1. The two halves together: a lossless float coder that finds an arbitrary real step AND an arbitrary real offset from the values, and
   stores whole numbers plus corrections in float steps. pcodec's source says its float mode would miss the base once 1 is added to all
   numbers; VIREL has no offset and no free real step in its exact mode.
2. Recovering the GRIB / netCDF packing of weather fields (ERA5, GFS) from unpacked float32 values. The problem is named in xbitinfo
   issue 209; no general recovery was seen.
3. The rounding-interval polygon used for this purpose: a certificate that a pair rebuilds every value with no correction, the range of
   steps the data allow, or a proof that no single-rounding grid with these whole numbers exists. The geometry is old, the use is not found.
   A proof holds only for the given whole numbers and the stated rounding.
4. A search for a real (not decimal) step on a GPU. Two queries only: a thin basis.
   Coding whole numbers behind floats on a GPU is published (Falcon, G-ALP); only the search for a real step and offset was not seen.

**Added with format 6, on two queries only (too thin for any claim).** Not seen there: a fixed number of significant digits times an unknown
unit factor (6 digits x 23.06035) recovered from the values; float64 that is float32 except for the last bit, kept as float32 plus the miss.

The byte-order test, the search for a hidden record length and the sample-based choice of a form were NOT searched for; no claim is made.

## The search for laws (`laws`), on nine queries in all

**Published by others.** Built here independently; the credit belongs to the work in the right column.

| Part | Cite |
|---|---|
| Finding arithmetic relations between columns of a table | TaCLe (2017), Virtual (2024), Auto-Relate (arXiv 2606.07060), numeric-rule-finder |
| Building formulas from a vocabulary in order of complexity | symbolic regression in general; AI Feynman (2020); BACON (1980s), which found Kepler's third law from a handful of planets |
| Shortest description as the judge of a formula | Rissanen's MDL; MDL as the search goal of symbolic regression (ICLR 2025, seen as a snippet) |
| A twin of the data in which nothing can be found, to set the bar | knockoffs (Barber and Candes 2015, arXiv 1404.5609; for equations arXiv 2605.26631, 2026), target-decoy search in proteomics |
| Dropping laws that follow from others | implied constraints; Auto-Relate names the redundancy problem |

**Not seen in these queries (thin; no claim).** The rounding of the printed numbers as the yardstick of an exact law, read from the numbers themselves, together with freely fitted
constants coming out simple as the witness of an approximate one. One of the nine queries was aimed at exactly this.
