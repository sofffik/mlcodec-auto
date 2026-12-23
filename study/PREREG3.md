# The third list (written 2026-12-22, before any of these sets was loaded or coded)

The list of `PREREG2.md` was coded once by the package frozen at `de78f2e`, and three of its predictions failed (14 datasets better instead of
16, 7 worse instead of at most 4, worst ratio 2.02 instead of 1.10). The causes were then looked up and format 6 was written with that
knowledge, so both earlier lists are development sets now. A claim about unseen data after format 6 can rest on this list only.

Rules: those of `PREREG2.md`, unchanged (list and sampling fixed here; missing sources reported, never replaced after a result; package
frozen at a commit, run ONCE; same baselines and harness; one dataset = one vote). Text columns are parsed to float64 with the reader's
default settings. Where a field is named, that field; where "first" is said, first by name or by file order.

| # | group | dataset | source | fields |
|---|---|---|---|---|
| 1 | geo | COOPS-tides | NOAA CO-OPS API, station 8454000, water_level, metric, MSL, 6-minute, January 2023 | value, sigma |
| 2 | geo | NWIS-river | USGS NWIS instantaneous values, site 01646500, 2022, parameters 00060 and 00065 | discharge, gage height |
| 3 | geo | HadCRUT5 | Met Office HadCRUT5 analysis ensemble-mean gridded netCDF | tas_mean |
| 4 | geo | WorldClim | WorldClim 2.1, 10 minutes, tavg, GeoTIFF | first 3 months |
| 5 | geo | ASOS-metar | Iowa Environmental Mesonet ASOS archive, station JFK, 2022, csv | tmpf, dwpf, relh, sknt, alti, mslp |
| 6 | geo | CMIP6-tas | CMIP6 on Google Cloud (zarr), GFDL-ESM4 historical, daily or monthly tas, first member | tas |
| 7 | geo | OpenFlights | airports.dat | latitude, longitude, altitude |
| 8 | astro | KOI | NASA Exoplanet Archive, cumulative KOI table, csv | koi_period, koi_time0bk, koi_impact, koi_duration, koi_depth, koi_prad, koi_teq, koi_steff |
| 9 | physics | MAGIC | UCI MAGIC gamma telescope | the 10 numeric columns |
| 10 | chemistry | QM9 | qm9.csv of DeepChem | mu, alpha, homo, lumo, gap, r2, zpve, u0, cv |
| 11 | sensors | Beijing-air | UCI Beijing multi-site air quality, first station file | PM2.5, PM10, SO2, NO2, CO, O3, TEMP, PRES, DEWP, WSPM |
| 12 | sensors | ETT | ETTm1.csv | its 7 columns |
| 13 | sensors | Jena-climate | jena_climate_2009_2016.csv | its 14 columns |
| 14 | energy | OPSD | Open Power System Data time series, 60 minutes, singleindex, latest | the first 12 numeric columns |
| 15 | finance | FRED | fredgraph.csv, daily series | DGS10, DEXUSEU, DEXJPUS, VIXCLS, DCOILWTICO, SP500 |
| 16 | medical | BIDMC | PhysioNet bidmc, first record, csv or wfdb physical units | all signals |
| 17 | medical | apnea-ecg | PhysioNet apnea-ecg record a01, physical units | ECG |
| 18 | audio | ESC-50 | first 6 wav files of the repository | samples as float32 |
| 19 | ml | ViT-weights | Hugging Face google/vit-base-patch16-224 | the 4 largest float tensors |
| 20 | ml | fastText | wiki-news or crawl vectors, text, first 20,000 words | the matrix as float32 |
| 21 | seismic | GEOFON | GEOFON FDSN, one GE station, BHZ, one hour, divided by sensitivity | samples as float32 |
| 22 | simulation | PDEBench-1D | PDEBench 1D Burgers or Advection hdf5, first file by name that is below 2 GB, else reported missing | tensor |

Predictions, written now: exact on all; no structure reported on ViT-weights; median ratio to the best single baseline 0.97; better by more
than 0.5 % on at least 60 % of the datasets, worse by more than 0.5 % on at most 20 %; worst dataset at most 1.20.
