# The held-out list (written 2026-12-22, before any of these sets was loaded or coded)

The 50 real datasets of `PREREG.md` were fixed before any result, but the package was then improved while looking at the results on
them: from version 5a on they are a development set. The claim "robust on unseen data" is therefore judged on the list below only.

Rules
1. The list, the fields and the sampling are fixed here. A source that cannot be loaded is reported as missing by name; a replacement
   is not chosen after a result has been seen.
2. Sampling as in `PREREG.md`: the contiguous middle, at most 2^20 values an array; tables column by column, at most 2^18 rows and 16
   columns; images and fields keep their last two or three dimensions. Values are kept in the type that the usual reader of the format
   returns (packed variables decoded by the reader's own rule), text columns as float64.
3. The package is frozen (a commit hash is written into RESULTS before the run) and run ONCE. If a bug makes an array inexact or
   crashes it, that is reported as a failure of the frozen version, then fixed, and both numbers are given.
4. Same baselines, same harness, one dataset = one vote.

| # | group | dataset | source | fields |
|---|---|---|---|---|
| 1 | geo | USGS-quakes | earthquake.usgs.gov FDSN event service, csv, one month, M >= 1 | latitude, longitude, depth, mag, gap, dmin, rms |
| 2 | geo | GSOD | NOAA Global Summary of the Day 2023, 40 stations by name order, csv | TEMP, DEWP, SLP, STP, VISIB, WDSP, MAX, MIN, PRCP |
| 3 | geo | OISST | NOAA OISST v2.1 daily netCDF, one day | sst, anom, err, ice |
| 4 | geo | CHIRPS | CHIRPS v2.0 global monthly GeoTIFF 0.25 degree, one month | rainfall |
| 5 | geo | Argo | Argo GDAC, profile files of 30 floats of one centre by name order | PRES, TEMP, PSAL (raw and adjusted) |
| 6 | geo | 3DEP-elevation | USGS 3DEP 1/3 arc-second GeoTIFF (AWS), one tile, a window read | elevation |
| 7 | geo | GOES16-ABI | NOAA GOES-16 on AWS, one L1b radiance file and one L2 cloud-top temperature file | Rad, TEMP |
| 8 | astro | TESS | MAST, one sector, 10 light curves by name order (else Kepler) | TIME, SAP_FLUX, PDCSAP_FLUX, SAP_BKG |
| 9 | physics | LIGO-strain | GWOSC, GW150914 32 s at 4096 Hz, H1 and L1 | strain |
| 10 | physics | CERN-dimuon | CERN open data, dimuon csv | E1, px1, py1, pz1, pt1, eta1, phi1, M |
| 11 | physics | HEP-SUSY | UCI SUSY csv, first 2^18 rows | first 16 columns |
| 12 | chemistry | MD17-ethanol | quantum-machine.org npz | R, E, F |
| 13 | chemistry | Superconductivity | UCI | first 16 columns |
| 14 | sensors | Appliances | UCI appliances energy | first 16 numeric columns |
| 15 | sensors | HAR-inertial | UCI HAR smartphones, raw inertial signals | body_acc x y z, body_gyro x y z |
| 16 | sensors | NAB | Numenta anomaly benchmark, all realKnownCause series | value |
| 17 | finance | ECB-FX | ECB euro reference rates, full history | USD, JPY, GBP, CHF, SEK, NOK, CAD, AUD |
| 18 | medical | gait | PhysioNet gaitndb / gaitndd force signals | all channels of 4 records, physical units |
| 19 | medical | MIMIC-wave | PhysioNet mimic4wdb or mimicdb open subset, one record | up to 4 channels, physical units |
| 20 | audio | LibriSpeech | openslr 12 dev-clean, 8 utterances by name order | samples as float32 (soundfile) |
| 21 | ml | GloVe | Stanford GloVe 6B 50d text, first 20,000 words | the matrix as float32 |
| 22 | ml | whisper-tiny | Hugging Face openai/whisper-tiny | 4 weight tensors as stored |
| 23 | ml | MiniLM-embeddings | sentence-transformers/all-MiniLM-L6-v2 | 4 weight tensors as stored |
| 24 | seismic | IRIS-velocity | IRIS timeseries service, ANMO BHZ one hour, scaled to velocity | samples |

Predictions, written now: exact on all; false finds 0 on 22 and 23; median ratio to the best single baseline 0.97; better by more
than 0.5 % on at least 16, worse by more than 0.5 % on at most 4; worst dataset at most 1.10.

## Addendum, 2026-12-22, written after loading and before any codec saw these arrays

- Frozen package: commit `de78f2e`. `holdout.py` is the executable form of the list: 23 datasets, 138 arrays.
- Missing: CHIRPS (the server has no 0.25 degree monthly GeoTIFF; the 0.05 degree one was not taken instead).
- IRIS: the timeseries service is retired; the same channel and hour come from the same archive's dataselect service, divided by the
  channel's sensitivity. GloVe: the same zip from Stanford's second host.
- MIMIC-wave: channels I and III are entirely nan in the window. They stay: the rule was "the first 4 channels".
- With 23 datasets the counts predicted above are read as they stand (at least 16 better, at most 4 worse).
