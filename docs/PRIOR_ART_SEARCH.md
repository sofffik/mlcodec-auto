# Prior-art map: recovering a hidden numeric grid for lossless compression

Date: 2026-12-22. 38 web searches completed (4 more failed when the network dropped), plus papers, code and patents opened directly.

**Evidence marks**
- **READ** = I opened the primary text or code and checked the relevant passage. It does not mean every page was read.
- **READ-S** = the page was read through a summarising fetch tool, not word by word.
- **SNIPPET** = search result only.
- **MEMORY** = background knowledge, not checked today.

"Not found" means not found in this search. It is not proof of novelty.

## Short answer

- The core idea (floats = common real multiplier x integer + correction, found from the values alone, restored exactly) is **published**: NTT patent and MPEG-4 ALS (2004-2005), and pcodec FloatMult.
- The grid with an **offset**, `ref + n*step`, and the trick of using sorted neighbour differences to remove the offset, is **published in another field**: period estimation from sparse event times (Casey and Sadler, 1990s).
- What I did not find anywhere: these two joined, meaning a lossless float compressor that finds an arbitrary real step AND an arbitrary real offset from the values and stores integers + ULP corrections. I also found no tool that recovers GRIB / netCDF packing this way.
- The planned interval method is a known technique in three fields (digital geometry, set-membership estimation, RLIBM). Only its use for this purpose was not found.

## (a) Table

| Part | Closest published work | Same | Different | Verdict |
|---|---|---|---|---|
| 1. Hidden `T(ref + n*step)`, real step and offset, integers + ULP corrections | Compression: [pcodec FloatMult](https://github.com/pcodec/pcodec/blob/main/pco/src/mode/float_mult.rs); [US 7408481](https://patents.google.com/patent/US7408481B2/en) (NTT, priority 2004). Estimation: [Casey and Sadler modified Euclidean algorithm](https://math.nist.gov/mcsd/Seminars/2014/2014-06-03-Casey-presentation.pdf) (1995-96) | pcodec: real step from values, refit, integers + ULP adjustments, exact. Casey-Sadler: same model with a phase, sorted neighbour differences | pcodec and NTT have no offset. Casey-Sadler does not compress or restore bits | Each half published; **the combination not found** (medium depth) |
| 1a. Smallest gaps -> least squares -> outward refinement -> refit | Casey-Sadler; [Sidiropoulos et al. 2005, SLS2](https://www.mdpi.com/2227-7390/14/10/1660/htm); [Puech and Gouldieff 2024](https://arxiv.org/abs/2409.00526) | Gaps, least squares with unknown integers, outliers | I did not find the reach-doubling schedule from the median | Ingredients published in another field; this exact schedule not found (thin) |
| 2. No offset, `T(n*step)`, step polished by ULPs | pcodec FloatMult; US 7408481; [MPEG-4 ALS ACF, Harada et al. 2005](https://www.aes.org/e-lib/browse.cfm?elib=13068) | Same model and purpose | pcodec refits by weighted mean, not by a +-16 ULP search. NTT adjusts quotients by +-1 last place | **Published.** Only the polish step differs |
| 3. Decimal grid `(base + m*g)/M`, g = gcd | [VIREL, July 2026](https://arxiv.org/abs/2607.22433); [ALP](https://ir.cwi.nl/pub/33334/33334.pdf); pcodec | VIREL: decimal integers, anchor plus steps divided by their exact gcd | VIREL: M = 10^s, binary64 | **Published** |
| 4. Rounding order / rounding mode as part of the model | US 7408481 (estimates the rounding scheme used to make the input); [RLIBM-ALL](https://arxiv.org/abs/2108.06756) (double rounding) | NTT tries several rounding schemes and digit counts and keeps the best | I found no choice between "float64 then float32" and "all in float32" | Rounding-scheme estimation **published**; the float64/float32 order test not found (thin) |
| 5. Ranks: sorted dictionary | [pcodec Dict mode](https://github.com/pcodec/pcodec/blob/main/pco/src/mode/dict.rs); order-preserving dictionaries, e.g. [ICDE 2019](https://15721.courses.cs.cmu.edu/spring2020/papers/09-compression/liu-icde2019.pdf) | Distinct values + indices | pcodec orders by frequency, not by value | **Published**, standard database technique |
| 6. Exceptions list | ALP; VIREL; [BUFF](https://www.vldb.org/pvldb/vol14/p2586-liu.pdf) | Off-grid values stored apart | Details only | **Published**, standard |
| 7a. ERA5 GRIB / netCDF packing from unpacked floats | [xbitinfo issue 209](https://github.com/observingClouds/xbitinfo/issues/209) and [JOSS paper](https://www.theoj.org/joss-papers/joss.09178/10.21105.joss.09178.pdf); a [2022 tutorial](https://cloud.tencent.com/developer/article/1936068) | xbitinfo names the same problem. The tutorial derives scale/offset from min and max | xbitinfo filters bit statistics, no recovery. Tutorial assumes 16 bits and full range | Problem known; **general recovery not found** (medium: 5 queries, 1 extended) |
| 7b. LAS lidar | [LAStools lasprecision](https://downloads.rapidlasso.de/html/_sources/lasprecision_README.md.txt) | Sort, histogram of neighbour gaps, find true step, better compression | Starts from integers; the user picks the step | **Close practice published** |
| 7c. SDSS / FITS | [SDSS flux calibration](https://www.sdss4.org/dr14/algorithms/fluxcal); [FITS tiled compression](https://arxiv.org/abs/1201.1336) | Counts-to-flux factor is documented | Uses stored calibration, not values alone | Blind recovery not found (thin: 2 queries) |
| 7d. EDF / ECG gain | none close | - | - | Not found (thin: 1 query) |
| 7e. Star catalogue angles | author's own [pcodec issue 435](https://github.com/pcodec/pcodec/issues/435), 2026-12-03 | - | - | Own public disclosure; no earlier one found (thin) |
| 7f. Same task, other field | [scDenorm](https://doi.org/10.1093/gigascience/giag032) (2025-26), [stancounts](https://pypi.org/project/stancounts/) | Finished float32 values -> hidden per-cell scale -> integer counts | Goal is analysis, not bit-exact storage; no additive offset search | **Published in another field** |
| 8. Intervals, feasible (step, offset) set | Digital line pre-image ([Dorst and Smeulders](https://ir.cwi.nl/pub/20247); [survey in arXiv 0906.2351](https://arxiv.org/abs/0906.2351)); [RLIBM](https://arxiv.org/abs/2007.05344); [set-membership example](https://www.ladispe.polito.it/corsi/Mic/material/Lab2/Lab2.pdf) | All: rounding or error intervals become linear constraints; the answer is a region | None uses it to find a hidden grid in float data | **Published in other fields**; this use not found (medium-thin) |
| 9. GPU step search and rebuild | [Falcon](https://arxiv.org/abs/2511.04140) (GPU, decimal); [G-ALP](https://ir.cwi.nl/pub/35205/35205.pdf) (GPU, ALP); Puech and Gouldieff (parallelizable period search) | GPU float <-> integer with exceptions | Decimal scales only; no real-step search | GPU rebuild published for decimal; **real-step search on GPU not found** (thin: 2 queries) |
| 10. Umbrella: recover the generating process | [Brevis, Aug 2026](https://arxiv.org/abs/2608.02162); pcodec modes; NTT patent | Brevis: a program that regenerates the tensor bit-exactly | Brevis operators: repeats, IEEE fields, XOR/modular add, scans. I saw no float grid operator | **The idea is published**; only the specific model family can be claimed |

## (b) Evidence

**Part 1-2: pcodec (READ, code on main).** `float_mult.rs` proposes a step three ways: powers of ten, trailing zeros, and an approximate Euclidean algorithm on pairs with error tracking. It then holds the multiples fixed and refits the step by a weighted mean, snaps to 1/integer or a power of ten, and stores the multiple + ULP adjustment. An offset is explicitly outside the model: a source comment notes that after adding 1 to all numbers it would not find the base, "even though `base=e` would be just as useful". IntMult is different: the [paper](https://arxiv.org/abs/2502.06112) (READ, relevant parts) takes the gcd of differences inside triples, so on *integers* it already tolerates an offset. FloatQuant covers only zeroed low bits.

**Part 1-2, 4: NTT patent US 7408481 B2 (claim 1 READ; description READ-S for about 200k of 247k characters).** Priority 2004-10-15, listed as expired. Claim 1: split a segment into common multiplier, quotient sequence and error sequence. The multiplier comes from rational approximation with per-sample rounding bounds, continued fractions and a majority vote. The decoder repeats the same multiplication and rounding, and the error signal restores the exact input. The text also describes estimating which rounding scheme produced the input (READ). No additive offset was found in the parts covered. This is the technique behind the ALS "approximate common factor" (SNIPPET for the AES paper; the standard itself was not opened). The older US 7126501 B2 (NTT, 2003; claim 1 READ) is float -> integer + difference signal, without a multiplier search.

**Part 1: Casey and Sadler (slides READ).** Model: s_j = k_j*tau + phase + noise, unknown integers k_j. The algorithm sorts, replaces values by neighbour differences (which removes the phase), and iterates to tau. This is the same model and the same first move as part 1. Puech and Gouldieff 2024 (introduction READ) pose it as linear regression on an unknown integer variable with outliers and call their algorithm parallelizable. SLS2 and the Clarkson/McKilliam lattice work: SNIPPET.

**Part 1: other fields.** Kendall's cosine quantogram (1974) tests for an unknown quantum: SNIPPET. Howgrave-Graham (2001) and later work on approximate common divisors: SNIPPET; [Cohn and Heninger](https://arxiv.org/abs/1108.2714) downloaded, abstract only. JPEG step estimation (Fan and de Queiroz, [US 7187805](https://patents.google.com/patent/US7187805)) and audio quantization-level forensics ([Grigoras and Smith 2014](https://www.aes.org/e-lib/browse.cfm?elib=17320)): SNIPPET. They estimate a step for forensics and do not restore the file exactly.

**Part 3 (and 1-3, 6): VIREL, arXiv 2607.22433 v3 (READ).** First posted 24 July 2026; v3 26 October 2026.
- *Grids searched:* decimal 10^s with s from 0 to 18, up to four scales per page. Also rational steps k*10^c, where k is one of 13 listed integers (3, 6, 7, 9, 11, 12, 13, 14, 15, 18, 21, 24, 36) and c <= 4.
- *Offset:* none in the exact mode. An origin exists only in the error-bounded (lossy) mode, where the step comes from the user's error bound.
- *Arbitrary real step:* no.
- *float32:* evaluated on binary64. Float32-origin values fall into a "binary lane" that uses only a power-of-two gcd.
- *Small rounding corrections:* no ULP corrections. The rational mode stores integer residues in decimal units. Values that fail the replay are kept as raw 64-bit words.
- *Compared with this method:* part 3 is covered (anchor + steps / exact gcd, decimal M). Part 6 is covered. Parts 1 and 2 are not. Its admission test, replaying the decoder's own arithmetic, is the same safety principle as checking T(...) bit for bit.

**Part 3, 6: ALP (READ, parts).** One decimal exponent/factor pair per vector, verified by decoding, exceptions stored apart, frame of reference on the integers. An offset that is a whole multiple of the step is therefore already handled; only an offset that is *not* a multiple is new. Elf (READ, definitions) and DeXOR (abstract READ) are decimal too. BUFF: opened, bounded decimal precision with outliers. Elf patent US 12289120 B2 (Chongqing University, active; claim 1 opening READ) covers erasing mantissa bits by decimal place count. Camel, Elf+: not opened. Chimp and Gorilla are XOR coders and find no grid.

**Audio, 2026: arXiv 2611.00732 (READ, relevant parts).** Float FLAC by exponent alignment. It does not search for a gain. It describes the ALS common-factor method and argues that it fails on real masters, because EQ, compression or mixing destroys the single gain. WavPack (`pack_floats.c`, header and first part READ) aligns exponents to 24-bit integers. OptimFROG is closed source: not examined.

**Part 5: pcodec Dict (READ).** Builds the distinct-value dictionary sorted by frequency. Order-preserving dictionaries: SNIPPET.

**Part 7a.** xbitinfo issue 209 (READ) says ERA5 is quantised and that unpacking creates artificial information. It suggests analysing the packed integers. The merged filter (April 2024) adjusts bit statistics; I saw no recovery of scale and offset. The tutorial claim is SNIPPET: I opened the page but did not find the passage. ncpdq and CDO: no evidence found that they infer an earlier packing; their documentation was not opened. [OpenZL](https://arxiv.org/abs/2510.03203) benchmarks ERA5 fields and lists a Divide By codec (READ), but I found no automatic real scale for floats; its source was not opened.

**User-supplied scale (not detection).** Zarr/numcodecs FixedScaleOffset (READ): the user gives offset and scale. HDF5 scale-offset (code opened, not studied): decimal scale given by the user. NBit: MEMORY only.

**Part 7f.** scDenorm (package code READ): takes the smallest values in a cell, or a regression, as the scale, then checks closeness to integers. stancounts (README READ): the smallest non-zero value is one count.

**Part 8.**
- *Digital geometry:* arXiv 0906.2351 (introduction READ) describes the pre-image approach: find in a dual space all real lines whose digitisation gives the pixels. The [CWI record](https://ir.cwi.nl/pub/20247) (abstract READ) states an analytical expression for that set. With integers n known, "all (step, offset) whose rounding gives these values" is this problem with unequal interval widths.
- *RLIBM (READ, method section):* builds a rounding interval for each float result and solves a linear program for coefficients that satisfy all of them. This is the closest match in floating-point terms. RLIBM-ALL adds round-to-odd to avoid double-rounding errors.
- *Set membership (READ):* a teaching handout solves unknown gain + offset with bounded errors as a polytope by linear programming.
- *Limits of a "proof":* linear programming needs the integers n fixed; with n unknown the problem is mixed-integer. A small enough step fits any data, so a refutation holds only above a stated minimum step and for a stated rounding model. (My reasoning, not from a source.)

**Part 9.** Falcon (abstract and method READ): GPU decimal conversion with proofs, mainly for doubles. G-ALP (READ, parts): parallel decoding and exception patching on the GPU, 1024 values per unit.

**Part 10.** Brevis (abstract and operator list READ): lossless tensor compression as program synthesis. Popescu and Farid (linear pattern): searched, paper not returned, not verified. [arXiv 2308.03623](https://arxiv.org/abs/2308.03623) (READ, parts) transforms floats so they share mantissa bits; it does not look for a grid. [arXiv 2510.07015](https://arxiv.org/abs/2510.07015) (passage READ) remarks that sensor series can often be turned into integers, but gives no float recovery method that I saw.

## (c) Queries, all on 2026-12-22 (paraphrased)

"Standard" mode unless marked.

1. Recover scale and offset from float values, lossless
2. ERA5 float32, recover GRIB packing
3. 2026 affine / scale-offset / hidden integer grid
4. G-ALP
5. OpenZL divide-by and scale detection
6. MPEG-4 ALS approximate common factor
7. Set membership, quantizer step and offset, digital line
8. Integer PCM scaled by gain in float audio
9. Audio quantization step / gain forensics
10. Digital straight segment pre-image
11. Sparse noisy period estimation
12. Bitinformation and artificial information
13. LAStools precision and fluff
14. Single-cell raw count recovery
15. Cosine quantogram
16. netCDF repacking, infer scale and offset
17. ECG/EEG gain recovery
18. scDenorm
19. JPEG quantization step estimation
20. Quantized weights stored as floats
21. Approximate GCD of real numbers
22. SDSS calibrated frames to counts
23. Patents on scale factor detection
24. Howgrave-Graham approximate common divisors
25. Scale / zero point by interval intersection
26. Linear model + ULP residual
27. Infer rounding order / double rounding
28. ERA5 netCDF to GRIB, bit-identical
29. RLIBM intervals and linear programming
30. GPU step / period search
31. SDSS frame data model
32. Raw sensor counts from calibrated floats
33. Unknown affine map + ULP corrections (**extended**)
34. GRIB integers from decoded float32 (**extended**)
35. Order-preserving float dictionary
36. Digital line / rounding intervals in compression
37. Popescu-Farid, contrast stretch
38. McKilliam-Clarkson period estimation

39. Decimal significant digits, Elf / Camel / DeXOR (standard; format 6)
40. float32 inside float64, unit factor recovery (standard; format 6; search answers only, no paper opened)

Also: GitHub issue searches in the pcodec repository (offset, affine, scale). They found only the author's own issue 435.

**Not covered:** Chinese, Japanese and Russian literature; a patent-office classification search; the forward citations of US 7408481; the ALS standard text; closed-source products; the SDSS data model page (blocked).

## (d) Claims that must NOT be made

1. "First to recover a hidden multiplier from float values for lossless compression." NTT 2004, ALS 2005 and pcodec did it.
2. "First to store integers + ULP corrections." pcodec does exactly this.
3. "New: using neighbour gaps to remove the offset." Casey and Sadler; LAStools uses gap histograms.
4. "New: decimal grid with gcd" or "new: exceptions list" or "new: dictionary of values."
5. "First to model the rounding used by the source." The NTT patent estimates the rounding scheme.
6. "New: intervals and linear programming for rounded floats." RLIBM; digital geometry.
7. "First to recover integers from normalised scientific floats." scDenorm and stancounts do it for cell counts.
8. "First compression by recovering a generating program." Brevis.
9. "Nobody noticed that ERA5 is quantised." xbitinfo says so openly.
10. "Proves that no grid exists" without stating the minimum step and the rounding model.
11. "First on GPU" for float -> integer coding in general. Falcon and G-ALP.
12. Any "novel" or "first" without "to our knowledge, in a search of limited depth".

**Wording that the evidence supports**

> Developed independently. Closest works: pcodec FloatMult and the NTT / MPEG-4 ALS common-multiplier method (scale without offset), and Casey-Sadler period estimation (scale with offset, not compression). To our knowledge no published lossless compressor recovers both an arbitrary real step and an arbitrary real offset from the float values alone and restores every bit; we applied this to unpacked ERA5 fields.

## Finding laws between columns (searched 2026-12-22, seven queries and two later ones; pages read unless marked)

| work | does the same | does not |
|---|---|---|
| TaCLe (Kolb et al. 2017; PyPI 1.2.2, code read) | equal columns, row sums / averages / max, differences, products, running totals; compares after rounding to the printed digits of the result | unknown constants, powers, logs; spoiled rows; it asks for every row; the paper itself was not read |
| Auto-Relate (arXiv 2606.07060, June 2026, code partly read) | formulas from + - * / between columns, up to 20 % bad rows, three tests against accidental relations; 2,539 spreadsheets as a benchmark | real constants, powers, logs, series: not stated; compares with a fixed 1e-9 |
| Virtual (arXiv 2410.14066; PyPI 0.2.2) | sparse linear functions with fitted coefficients, several per column, used to compress | nonlinear laws (named as future work); exactness is not tested |
| Conformance constraints (arXiv 2003.01289) | linear combinations that stay within bounds | exact equality, simple constants |
| numeric-rule-finder (PyPI, 2026) | exact linear conservation laws, part of the rows, a guard against chance | rounded amounts: "not handled" |
| Park, Song, Lee (IEEE Access 2021; abstract only) | whole numbers times an unknown factor, then rounded: the factor is an interval, not a number | decimals, references, columns |
| AI Feynman 1 / 2 (arXiv 1905.11481, 2006.10782) and later symbolic regression | far wider formulas, description length against complexity | not made for many-column tables or for proof to the last printed digit (from abstracts) |

So: finding formulas between columns, allowing bad rows, guarding against chance, rounding before comparing, and an interval for a hidden factor are all published.
Not met as one method in these seven queries: the tolerance carried from the rounding of EVERY number through the formula, for linear, power, root, log and
angle laws and for laws inside one series, together with constants reduced to the simplest that fit. That is a statement about these queries, not a claim of novelty.

Two later queries of the same day, about the way false laws are kept out (only abstracts and search results were read):

| work | what it shares with this package | difference |
|---|---|---|
| description length for symbolic regression (ICLR 2025; seen in search results only) and AI Feynman 2 | a formula is accepted when it shortens the description of the data, its own constants paid | not checked in detail |
| knockoffs (Barber and Candes, arXiv 1404.5609; arXiv 2605.26631), target-decoy counting in proteomics | made-up data without the relation shows how many finds are false; the twin table here is the same idea | they control a rate over many finds; here the best find on the twin is the bar for a table |

So neither the description length nor the twin table is new. They were put together here independently; cite the works above.
