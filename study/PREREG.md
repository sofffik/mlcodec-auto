# Robustness test: datasets, rules and predictions fixed before any result

Written 2026-12-22, before MLCodec Auto 0.4 was opened and before any codec was run on this list.
The list may lose entries that cannot be downloaded (reported by name); nothing is added or replaced after results.
`datasets.py` is the executable form of this list.

## Datasets (one line = one dataset = one vote in every average)

| group | datasets | expected hidden grid |
|---|---|---|
| FCBench (VLDB 2024) | all 33 files, types and shapes from the authors' own scripts | unknown per file |
| SDRBench | CESM-ATM 1800x3600 (every 8th field), Hurricane ISABEL (13 fields), NYX, EXAALT 2869440, EXAALT copper, EXAFEL 10x32x185x388, QMCPACK, Miranda 256x384x384, XGC, Brown | mostly none (simulations) |
| Weather with truth | ERA5 (ARCO, float32, 10 variables, 2 dates); ECMWF open-data GRIB2 (10 fields); NOAA GFS GRIB2 (12 fields) | yes: reference, binary and decimal scale are in the GRIB header |
| Astronomy | Silesia sao columns; SDSS frame; Gaia DR3 source file (8 columns) | sao yes; SDSS per column; Gaia unknown |
| Sensors | UCI household power (7 columns); UCI air quality | decimal |
| Finance | Binance BTCUSDT and ETHUSDT 1-minute bars (open, close, volume) | decimal |
| Lidar | Autzen COPC tile, x y z as float64 | yes: LAS scale and offset in the header |
| Medical | MIT-BIH record 100, PTB-XL record 1, Sleep-EDF SC4001 (3 channels), CHB-MIT chb01_01 (3 channels), OpenNeuro ds000001 BOLD | yes: gain and offset in the header |
| Controls, no grid | normal, uniform on [1, 1000), lognormal, random walk, sine + noise (float32 and float64, 5 seeds each); GPT-2 weights; ResNet-50 weights; speech resampled in float32 | none |
| Near misses | logarithm of integers; square root of integers; two grids with unrelated steps mixed half and half; grid + 0.3-step uniform noise (float64) | no single grid that helps |

SDRBench sets left out for size: S3D (47 GB), NWChem (18 GB), HACC (5.5 GB), SCALE-LETKF (5.2 GB), Basilisk.

## Sampling

At most 2^20 values an array, taken as one contiguous piece from the middle of the file, whole rows for a field, the
middle slices for a volume. A table is coded column by column by every codec (at most 2^18 rows, first 16 columns).

## Codecs

Ours: MLCodec Auto (the version from the archive), and `mlcodec.rules` 0.2.12.
Baselines: pcodec (auto, level 8 and 12), OpenZL (generic numeric profile; and trained on the FIRST half, scored on the
second half as well as on the whole), ALP, fpzip, ndzip, Blosc2 shuffle + zstd-9, zstd-19, xz -9e.
Every codec gets the same bytes and every output is decoded and compared bit for bit.

## What is reported

1. Per dataset: bits a value for every codec; ratio Auto / best baseline. All of them, losses included.
2. Summary: median and geometric mean of that ratio over datasets, a sign test, with and without the weather group.
3. False detection: share of control arrays where a grid or rule form is chosen; and harmful detection: share where the
   output is larger than the best baseline by more than 0.5 %.
4. Truth: relative error of the step, and whether step and reference reproduce all values, on the arrays with a header.
5. Encode and decode time, one thread, same machine, and the time spent in the search.

## Predictions (written before the run)

- P1. Median ratio Auto / best baseline over all non-control datasets: 0.99-1.00 (no gain on the typical dataset).
- P2. The gain is concentrated: at least 80 % of the summed log-gain comes from weather, lidar, medical and sao, that is
  from fields with a reference or a non-decimal step. Decimal data is a tie with pcodec / ALP within 3 %.
- P3. On simulations (SDRBench, FCBench HPC) Auto is within 1 % of the best baseline, and loses to fpzip on smooth 3-D
  float32 fields by 2-10 %.
- P4. False detections on the no-grid controls: 0 of all arrays for `rules`; harmful: below 2 %.
- P5. Step recovery on weather, lidar and medical truth: at least 90 % of arrays, relative error below 1e-6.
- P6. Failure cause where the step is missed: too few distinct values, or float32 rounding comparable to the step.
- P7. Encode 5-20 times slower than pcodec; decode 2-5 times slower.

What would change the plan: P1 above 1.00 means Auto's selection itself costs bytes: fix selection first. P5 below 90 %
means the step search is the biggest loss: go to the interval method. P5 met but P2 false: improve the integer coder.
