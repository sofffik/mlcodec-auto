# Results of the lossless coding, 2026-12-22

The coding is a check of the grids that the package finds in arrays. The laws between columns, the main purpose of the package, are in [RESULTS.md](RESULTS.md).

A ratio is our bits a value divided by the bits of the best single baseline for that dataset, so lower is better. One dataset = one vote,
however many arrays it has. The numbers come from the raw files in `results/`: the tables by dataset through `study/analyse.py`, the counts by array and the sign tests through `study/summary.py`; `results/TABLES.md` lists every
dataset and every codec.

Baselines: pcodec (level 8 and 12), OpenZL (its numeric profile, and a compressor trained on the first half of the very array it then
codes; its profile takes the values as 32- or 64-bit integers), ALP, fpzip, ndzip, Blosc2 shuffle + zstd, zstd-19, xz -9e. ALP's size is the estimate of its own benchmark program (it writes no
file), and the trained OpenZL compressor is not counted in its size: both favour the baseline. "Best baseline" is chosen after the fact for
every dataset, so a ratio of 1.00 already means as good as an oracle choosing among ten codecs.

## The three lists

| list | datasets | what the package knew | median | geometric mean | better / worse by > 0.5 % | worst |
|---|---|---|---|---|---|---|
| 1, `PREREG.md` | 50 | improved while looking at it | 0.956 | 0.939 | 44 / 3 | 1.104 |
| 2, `PREREG2.md`, first freeze `de78f2e` | 23 | **nothing** | 0.991 | 1.030 | 13 / 7 | 2.041 |
| 2, after the fixes it led to | 23 | everything | 0.956 | 0.936 | 18 / 3 | 1.147 |
| 3, `PREREG3.md`, second freeze `0e384aa` | 21 | **nothing** | **0.954** | 0.953 | 17 / 2 | 1.282 |
| 3, after the one fix it led to | 21 | everything | 0.938 | 0.935 | 18 / 1 | 1.046 |

On lists 1 and 2 the trained OpenZL baseline was run a second time on an idle machine and the better of its two results counts; that moved the unseen median of list 2 from 0.983 to
0.991. Only the two rows with "nothing" say how the package does on data it has not met. All coded arrays came back bit for bit.

### Against the rule coder that is already public (mlcodec 0.2.12)

| list | public rule coder against the best baseline: median, better / worse, worst | this package against the public rule coder: median, geometric mean |
|---|---|---|
| 1 | 1.004, 20 / 23, 2.816 | 0.955, 0.894 (knew the list) |
| 2, first freeze | 1.025, 9 / 14, 3.471 | 0.920, 0.868 (unseen) |
| 3, second freeze | 0.974, 12 / 7, 1.296 | 0.982, 0.968 (unseen) |

List 3 is a kind list for this approach: tables printed with few decimals, on which the public rule coder already does well. List 2 was a hard
one. The gain of the new package lies mostly in the bad cases. Its largest loss to the public rule coder on a dataset is 0.34 % (sao); on a single
array 2.8 % (sao.ra).

**The first unseen test failed, and it is reported as such.** Predicted: median 0.97, at least 16 better, at most 4 worse, worst 1.10. Found:
0.991, 13, 7 and 2.041 (0.983, 14, 7 and 2.015 before the second OpenZL run). The causes: float32 numbers widened to float64 with an error in the last bit (HEP-SUSY, 2.041); numbers printed with 5
to 7 significant digits (HAR 1.620, GloVe 1.170), also times a unit factor (MD17 forces, 1.267); overlapping windows (HAR); a repeat length
above 4096 (TESS). Format 6 has a form for each. What is still lost there: Appliances 1.148 (averages printed to 15 digits), HEP-SUSY 1.073.

## The third list: the number to quote

Commit `0e384aa`, 107 arrays, all exact, coded once. PDEBench could not be loaded.

| | predicted before loading | found |
|---|---|---|
| median ratio | 0.97 | 0.954: held |
| better by > 0.5 % | at least 60 % of the datasets | 17 of 21 (81 %): held |
| worse by > 0.5 % | at most 20 % | 2 of 21 (10 %): held |
| worst dataset | at most 1.20 | 1.282 (OpenFlights): **missed** |
| structure reported on ViT weights | none | none: held |

| dataset | arrays | frozen, bits | best baseline | bits | ratio | ratio after form 14 |
|---|---|---|---|---|---|---|
| KOI | 8 | 17.18 | pcodec12 | 20.97 | 0.820 | 0.820 |
| FRED | 6 | 9.13 | pcodec12 | 11.01 | 0.830 | 0.830 |
| apnea-ecg | 1 | 5.07 | openzl-trained | 5.70 | 0.889 | 0.889 |
| OPSD | 12 | 9.23 | openzl-trained | 10.33 | 0.893 | 0.893 |
| COOPS-tides | 2 | 4.29 | openzl-trained | 4.72 | 0.908 | 0.908 |
| BIDMC | 5 | 3.35 | openzl-trained | 3.66 | 0.914 | 0.914 |
| Beijing-air | 10 | 5.24 | openzl-trained | 5.71 | 0.918 | 0.910 |
| MAGIC | 10 | 17.81 | pcodec12 | 19.09 | 0.933 | 0.933 |
| ETT | 7 | 5.30 | openzl-trained | 5.65 | 0.937 | 0.937 |
| QM9 | 9 | 13.87 | pcodec12 | 14.78 | 0.938 | 0.938 |
| ESC-50 | 1 | 10.06 | pcodec12 | 10.54 | 0.954 | 0.954 |
| WorldClim | 3 | 4.28 | openzl-trained | 4.48 | 0.957 | 0.957 |
| CMIP6-tas | 1 | 14.78 | fpzip | 15.43 | 0.958 | 0.958 |
| Jena-climate | 14 | 6.48 | openzl-trained | 6.76 | 0.959 | 0.959 |
| ASOS-metar | 6 | 4.71 | openzl-trained | 4.86 | 0.968 | 0.968 |
| GEOFON | 1 | 7.95 | openzl-trained | 8.02 | 0.992 | 0.992 |
| HadCRUT5 | 1 | 43.41 | openzl-trained | 43.78 | 0.992 | 0.992 |
| fastText | 1 | 12.39 | openzl-trained | 12.43 | 0.997 | 0.997 |
| ViT-weights | 4 | 26.60 | pcodec12 | 26.59 | 1.000 | 1.000 |
| NWIS-river | 2 | 1.93 | openzl-trained | 1.84 | 1.046 | 1.046 |
| OpenFlights | 3 | 39.54 | pcodec12 | 30.85 | 1.282 | 0.874 |

OpenFlights joins several sources in one column: every coordinate has its own number of decimals, and a third of them are float32 numbers. No
common grid exists. A form in which every value has its own precision (body 14) was written after this run. It takes this dataset to 26.95 bits
against 30.85 and made no array of the three lists larger. That is knowledge of the list, so it does not count as an unseen result.

## By single array

The tables above give one vote to a dataset. Array by array, against the best of the ten baselines chosen for each array, the picture is rougher:

| run | arrays | median | better / worse by > 0.5 % | worst |
|---|---|---|---|---|
| list 2, first freeze (unseen) | 138 | 1.000 | 66 / 59 | 6.11 (TESS.TIME) |
| list 2, now | 138 | 0.977 | 82 / 45 | 5.49 (two entirely empty MIMIC channels), else 3.39 (TESS.TIME) |
| list 3, second freeze (unseen) | 107 | 0.956 | 85 / 15 | 1.36 (OpenFlights longitude) |
| list 3, now | 107 | 0.955 | 87 / 13 | 1.14 (NWIS discharge) |

Two MIMIC channels that are entirely nan take 5.5 times more than the best baseline, but that is 258 bytes against 47 for 8 MB. TESS.TIME is a real loss.

### How much of this is only the shape of the array

pcodec, OpenZL and the general compressors get an array as one flat row of numbers; this package sees its shape. On the 131 different arrays of the three lists with two or more
dimensions the package was therefore run once more on the flat row (`results/after_fix/flat.jsonl`):

| against the best baseline, 131 arrays | median ratio | better / worse by > 0.5 % |
|---|---|---|
| the package with the shape | 0.944 | 114 / 5 |
| the package on the flat row | 0.969 | 89 / 26 |

So on arrays with more than one dimension nearly half of the median gain comes from the neighbours in the other dimension, which the other coders are not told about. Flat, the package is 2 % larger
in the median, up to 39 % on climate fields.

## How unseen is list 3

No array occurs in two lists. But 9 of its 21 datasets have a close relative in lists 1 or 2 (GloVe and fastText, IRIS and GEOFON, MIMIC and
BIDMC, and so on; judged by the reviewer, listed in `study/summary.py`). The 9: median 0.954, none worse. The other 12: median 0.947, 10
better, 2 worse. The result does not rest on the relatives. Sign test over the 21 datasets: p = 0.0007; for the first freeze on list 2: p = 0.26,
that is, no evidence of a gain there.

## False finds

A false find is a structure reported on data made without one.

- On the 61 control arrays of list 1 (normal, uniform, lognormal, random walk, sine with noise, network weights): 0. On ViT and MiniLM: 0.
- **These controls were too kind.** The independent review showed that random float32 values in a narrow range (1000 to 1001, or 288 + 5 N) were
  reported as a grid in every case tried: what was found was the spacing of float32 itself. Both frozen versions do this. Now a step no wider
  than that spacing is not reported; 21 such cases are in the tests. The sizes were not affected.
- whisper-tiny (list 2) is reported to have a step of 2^-24 on all 4 tensors, against the prediction of none. It is real: the weights were
  float16 before they were stored as float32, and 2^-24 is the spacing of the smallest float16 numbers.
- Near misses made on purpose: logarithms of integers 1.018 and two mixed grids 1.029 against trained OpenZL, square roots 1.018: nothing gained on any of them.

Looking and finding nothing costs at most 0.05 % of the size on the average of a control dataset (0.08 % on a single array), and the time of the search.

On 36 arrays whose true step is known from the file header (weather, lidar, medical) `find` returns the true step on all 36, to one part in a
million. The coder may still store some of them in another form when that is smaller.

A grid is only useful for new recordings if it holds outside the values it was learned from. On the 61 float32 arrays of the three lists where `find` gives an
exact grid, it was learned again from the lower half of the distinct values: on 58 it then gave all other values bit for bit, on 3 it missed some.

## Predictions of `PREREG.md`

| | prediction | outcome |
|---|---|---|
| P1 | median of the rule coder 0.99-1.00 | 1.004: missed |
| P2 | at least 80 % of its gain from weather, lidar, medical, sao | 64 %: missed |
| P3 | simulations within 1 % of the best baseline | rule coder median 1.071: missed; this package 0.963 |
| P4 | no false finds | held |
| P5 | step found on at least 90 % of the known ones | 36 of 36: held |
| P6 | misses come from few distinct values or float32 rounding | no misses to explain |
| P7 | encode 5-20 times, decode 2-5 times slower than pcodec | rule coder: encode 9.3 times, decode 2.8 times slower than pcodec 8 on the median array: held. This package: 56 and 3.4 times |

## Speed

One core of a Xeon at 2.2 GHz, every 7th array of the three lists by name (76 arrays, 173 MB), best of 3 runs, nothing else on the core:

| codec | encode, MB/s | decode, MB/s | decode, median array | bits a value, all data |
|---|---|---|---|---|
| this package | 1.7 | 215 | 268 | 15.67 |
| rules (mlcodec 0.2.12) | 7.3 | 326 | 334 | 19.10 |
| pcodec 8 | 81.3 | 779 | 859 | 18.23 |
| pcodec 12 | 6.9 | 755 | 786 | 17.91 |
| Blosc2 shuffle + zstd | 2.8 | 830 | 931 | 23.80 |
| fpzip | 51.1 | 59 | 63 | 28.45 |

Moving two decoders from numpy to C after the first measurement raised our decode from 176 to 215 MB/s. Decoding is still 3.4 times slower than
pcodec 8 on the median array and 14.0 times at worst; encoding is 56 times slower than pcodec 8 and 9.9 times slower than pcodec 12. `effort=0` encodes about
twice as fast and is 9 % larger on average (nothing on the median array, up to 2.1 times on one). About half of the encoding time goes into pricing
the forms on samples: that is the first place to look for speed. A first attempt (rank the
prediction forms roughly, price only the best three) changed no byte on 76 arrays but saved only 7 % of the time on 26 of them, and was dropped.

## On a GPU

Prototype of the step search and of the rebuild (`study/gpu_proto.py`), RTX 4050 laptop, synthetic float32 grid data, every bit equal, copies to
and from the card included:

| | 1 M values | 16 M values |
|---|---|---|
| step search, against one CPU thread | 21.4 ms against 497 ms | 259 ms against 3188 ms |
| rebuild, against one CPU thread | 1.88 ms against 3.93 ms | 21.0 ms against 59.6 ms |

The CPU side is one thread and not tuned, so these factors (23 and 12; 2.1 and 2.8) are upper bounds.

On a data-centre card (Tesla T4, same script): search with copies 15.2 ms against 167 ms (1 M) and 231 against 2668 (16 M); rebuild with
copies 0.97 against 3.35 and 14.5 against 93.3.

### Against nvCOMP and ndzip on a T4

115 arrays of list 1 (weather, sensors, finance, lidar, controls, near misses). Data start and end in GPU memory, the median of 7 runs. nvCOMP 6.1.0
is given the raw floats; "grid + X" is the prototype: the step is searched on the card, nvCOMP codes the whole numbers, and decoding includes the
rebuild. On 21 of the 22 weather arrays an exact grid was found; the means and medians over these 21 arrays of 1 M values:

| codec | bits a value (mean) | decode, GB/s | encode, GB/s |
|---|---|---|---|
| grid+delta+zstd | 4.58 | 0.66 | 0.15 |
| grid+delta+bitcomp | 4.94 | 5.53 | 0.41 |
| grid+bitcomp | 7.04 | 7.48 | 0.42 |
| zstd+shuffle | 8.82 | 0.66 | 0.22 |
| bitcomp | 14.98 | 12.04 | 17.06 |
| cascaded | 17.12 | 8.40 | 3.31 |
| ans+shuffle | 12.92 | 12.27 | 8.73 |
| ndzip-cuda | 20.58 | 50.65 | 31.95 |

So on such data the grid makes Bitcomp's output three times smaller and still decodes at 5.5 GB/s; against the smallest nvCOMP result (zstd after
a byte shuffle) it is 1.8 times smaller and 8 times faster to decode. The CPU package itself needs 3.74 bits. The limits are plain:

- the prototype handles float32 with one exact grid only. On the other 94 arrays it gives nothing: 58 are float64 or hold nan, 35 have no such grid,
  1 needs corrections. Those need the forms that exist only in the CPU package;
- encoding is slow (0.4 GB/s) because of the search; nvCOMP Bitcomp encodes at 17 GB/s and decodes twice as fast.

G-ALP, a published GPU format for decimal floats, was run on 115 arrays: it refused 64, did not return the exact values on 40, and was exact on 11 (`results/gpu/cards.jsonl`). So it is not in the table.

## Versions

pcodec 1.1.0, fpzip 1.2.5, blosc2 4.17.0, zstandard 0.26.0, mlcodec 0.2.12, xz 5.4.5, OpenZL 32246b4 (2026-09-28), ALP 31ca0ed (2025-10-16),
ndzip ff4e670 (2022-06-15), numpy 2.4.6. pcodec, OpenZL and the general compressors get the array flattened, as their interfaces take it; fpzip, ndzip and this
package see its shape. Hash of the package in the unseen run: `results/list3/FREEZE.txt`.

## Independent review

A separate reviewer recomputed the numbers and attacked the package (336 arrays of its own, 2,500 damaged blobs). It found no wrong output, but:
`compress` refused some arrays that hold a number next to 1e-308 (fixed); the false finds above (fixed); five wrong numbers in this document
(corrected). A blob with a damaged header could take 2 GB before being refused: `max_bytes` was added.

## Limits

- The third list is one list of 21 datasets. Its median is a measurement on public scientific, sensor and financial data, not a promise.
- Arrays were cut to at most about a million values. Whole files may behave differently.
- Encoding is slow: it prices many forms and verifies the result by a full rebuild.
- Trained OpenZL gets 60 s of training per array. On lists 1 and 2 the machine was busy at first (8 jobs), which made its result up to twice as large on one
  array and 43 to 44 % larger on two more. It was run again on an idle machine: median change none, 49 of 281 and 38 of 138 arrays more than 0.5 % smaller, 27 and 19 larger (its
  training is not repeatable to the byte). The smaller size of the two counts. List 3 was run once.
- ndzip did not return the exact values on some arrays and fpzip crashed on one; those runs are left out of that baseline.
- Sources that could not be loaded, never replaced: FCBench tpcH-order, tpcxBB-store, tpcxBB-web, tpcH-lineitem, tpcDS-catalog, tpcDS-store,
  tpcDS-web; SDRBench EXAFEL and XGC; CHIRPS; PDEBench-1D.
