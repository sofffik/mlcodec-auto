"""public tables from many domains -> /content/unseen/NAME.parquet: every numeric column, all rows up to 2 million"""
import urllib.request, urllib.parse, os, io, gzip, sys, json, zipfile, time
import numpy as np, pandas as pd
os.makedirs("/content/unseen", exist_ok=True)
def op(u, t=120): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=t)
def get(u, n=None):
    r = op(u); return r.read(n) if n else r.read()
def save(name, d):
    d.columns = [str(c).strip() for c in d.columns]; k = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c]) and d[c].dtype != bool and d[c].notna().mean() > .05 and d[c].nunique() > 2]
    d = d[k].iloc[:2_000_000].reset_index(drop=True); d.to_parquet("/content/unseen/%s.parquet" % name); print("OK", name, d.shape, k, flush=True)
def gz(u, rows, **k): return pd.read_csv(gzip.GzipFile(fileobj=op(u)), nrows=rows, **k)
def zipcsv(u, pick, **k):
    z = zipfile.ZipFile(io.BytesIO(get(u))); n = [x for x in z.namelist() if pick in x and "__MACOSX" not in x]; return pd.concat([pd.read_csv(z.open(x), **k) for x in n], ignore_index=True)

# docs: https://exoplanetarchive.ipac.caltech.edu/docs/TAP/usingTAP.html
def exoplanet_koi():
    u = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?" + urllib.parse.urlencode({"query": "select * from cumulative", "format": "csv"})
    save("exoplanet-koi", pd.read_csv(io.BytesIO(get(u)), low_memory=False))

# docs: https://gwosc.org/eventapi/html/
def gwosc_events():
    save("gwosc-events", pd.read_csv(io.BytesIO(get("https://gwosc.org/eventapi/csv/allevents/"))))

# docs: https://github.com/mattiaverga/OpenNGC
def openngc():
    save("openngc-ngc", pd.read_csv(io.BytesIO(get("https://raw.githubusercontent.com/mattiaverga/OpenNGC/master/database_files/NGC.csv")), sep=";"))

# docs: https://ssd-api.jpl.nasa.gov/doc/cad.html
def jpl_close_approaches():
    r = json.loads(get("https://ssd-api.jpl.nasa.gov/cad.api?date-min=1990-01-01&date-max=2020-12-31&dist-max=0.05"))
    save("jpl-close-approaches", pd.DataFrame(r["data"], columns=r["fields"]).apply(pd.to_numeric, errors="coerce"))

# docs: https://github.com/rfordatascience/tidytuesday/tree/master/data/2019/2019-06-11
def meteorite_landings():
    save("meteorite-landings", pd.read_csv(io.BytesIO(get("https://raw.githubusercontent.com/rfordatascience/tidytuesday/master/data/2019/2019-06-11/meteorites.csv"))))

# docs: https://www.sidc.be/SILSO/datafiles
def silso_sunspots():
    c = ["year", "month", "day", "date", "sunspot_number", "std_dev", "num_obs", "indicator"]
    save("silso-sunspots", pd.read_csv(io.BytesIO(get("https://www.sidc.be/silso/DATA/SN_d_tot_V2.0.csv")), sep=";", header=None, names=c, skipinitialspace=True))

# docs: https://wandrilled.github.io/RNAseq-introduction-training/
def deseq2_results():
    save("deseq2-results", pd.read_csv(io.BytesIO(get("https://wandrilled.github.io/RNAseq-introduction-training/assets/txt/Ruhland2016.DESeq2.results.csv"))))

# docs: https://www.nealelab.is/uk-biobank
def gwas_sumstats():
    save("gwas-sumstats", gz("https://broad-ukb-sumstats-us-east-1.s3.amazonaws.com/round2/additive-tsvs/50_irnt.gwas.imputed_v3.both_sexes.tsv.bgz", 2_000_000, sep="\t"))

# docs: https://archive.ics.uci.edu/dataset/265/physicochemical+properties+of+protein+tertiary+structure
def protein_properties():
    save("protein-tertiary-structure", zipcsv("https://archive.ics.uci.edu/static/public/265/physicochemical+properties+of+protein+tertiary+structure.zip", ".csv"))

# docs: https://archive.ics.uci.edu/dataset/1/abalone
def abalone():
    c = ["sex", "length", "diameter", "height", "whole_weight", "shucked_weight", "viscera_weight", "shell_weight", "rings"]
    save("abalone", zipcsv("https://archive.ics.uci.edu/static/public/1/abalone.zip", ".data", header=None, names=c))

# docs: https://archive.ics.uci.edu/dataset/504/qsar+fish+toxicity
def qsar_fish_toxicity():
    c = ["CIC0", "SM1_Dz", "GATS1i", "NdsCH", "NdssC", "MlogP", "LC50"]
    save("qsar-fish-toxicity", zipcsv("https://archive.ics.uci.edu/static/public/504/qsar+fish+toxicity.zip", ".csv", sep=";", header=None, names=c))

# docs: https://archive.ics.uci.edu/dataset/186/wine+quality
def wine_quality():
    save("wine-quality", zipcsv("https://archive.ics.uci.edu/static/public/186/wine+quality.zip", ".csv", sep=";"))

# docs: https://archive.ics.uci.edu/dataset/165/concrete+compressive+strength
def concrete_strength():
    c = ["cement", "slag", "fly_ash", "water", "superplasticizer", "coarse_aggregate", "fine_aggregate", "age", "compressive_strength"]
    u = "https://raw.githubusercontent.com/konschat/Concrete-Compressive-Strength/main/Concrete_Data.csv"
    save("concrete-compressive-strength", pd.read_csv(io.BytesIO(get(u)), header=None, names=c, skipinitialspace=True))

# docs: https://jarvis.nist.gov/jarvisdft/
def materials_properties():
    u = "https://raw.githubusercontent.com/Jignesh160/semiconductor-bandgap-ml-moga/main/data/reference_semiconductors.csv"
    save("materials-properties", pd.read_csv(io.BytesIO(get(u))))

# docs: https://pubchem.ncbi.nlm.nih.gov/periodic-table/
def periodic_table():
    save("periodic-table", pd.read_csv(io.BytesIO(get("https://pubchem.ncbi.nlm.nih.gov/rest/pug/periodictable/CSV"))))

# docs: https://www.amdlab.nl/database/AqSolDB/
def aqsoldb_solubility():
    u = "https://raw.githubusercontent.com/Afra-S/Aqueous_solubility/main/curated-solubility-dataset.csv"
    save("aqsoldb-solubility", pd.read_csv(io.BytesIO(get(u))))

# docs: https://archive.ics.uci.edu/dataset/360/air+quality
def air_quality():
    save("air-quality", zipcsv("https://archive.ics.uci.edu/static/public/360/air+quality.zip", ".csv", sep=";", decimal=","))

# docs: https://archive.ics.uci.edu/dataset/374/appliances+energy+prediction
def appliances_energy():
    save("appliances-energy", zipcsv("https://archive.ics.uci.edu/static/public/374/appliances+energy+prediction.zip", ".csv"))

# docs: https://archive.ics.uci.edu/dataset/601/ai4i+2020+predictive+maintenance+dataset
def predictive_maintenance():
    save("predictive-maintenance", zipcsv("https://archive.ics.uci.edu/static/public/601/ai4i+2020+predictive+maintenance+dataset.zip", ".csv", encoding="utf-8-sig"))

# docs: https://dev.meteostat.net/bulk/hourly.html
def meteostat_weather():
    c = ["date", "hour", "temp", "dwpt", "rhum", "prcp", "snow", "wdir", "wspd", "wpgt", "pres", "tsun", "coco"]
    save("meteostat-weather", gz("https://bulk.meteostat.net/v2/hourly/10637.csv.gz", None, header=None, names=c))

# docs: https://www.ndbc.noaa.gov/historical_data.shtml
def ndbc_buoy():
    c = ["year", "month", "day", "hour", "minute", "wdir", "wspd", "gst", "wvht", "dpd", "apd", "mwd", "pres", "atmp", "wtmp", "dewp", "vis", "tide"]
    save("ndbc-buoy-46042-2019", gz("https://www.ndbc.noaa.gov/data/historical/stdmet/46042h2019.txt.gz", None, sep=r"\s+", comment="#", header=None, names=c, na_values=["MM"]))

# docs: https://archive.ics.uci.edu/dataset/519/heart+failure+clinical+records
def heart_failure():
    save("heart-failure", zipcsv("https://archive.ics.uci.edu/static/public/519/heart+failure+clinical+records.zip", ".csv"))

# docs: https://archive.ics.uci.edu/dataset/225/ilpd+indian+liver+patient+dataset
def liver_patients():
    c = ["Age", "Gender", "Total_Bilirubin", "Direct_Bilirubin", "Alkaline_Phosphotase", "Alamine_Aminotransferase", "Aspartate_Aminotransferase", "Total_Protiens", "Albumin", "Albumin_and_Globulin_Ratio", "Dataset"]
    save("indian-liver-patients", zipcsv("https://archive.ics.uci.edu/static/public/225/ilpd+indian+liver+patient+dataset.zip", ".csv", header=None, names=c))

# docs: https://www.globalcmt.org/CMTfiles.html
def gcmt_catalog():
    u = "https://raw.githubusercontent.com/yvonnefroehlich/gmt-pygmt-plotting/main/005_global_seismicity/01_in_data/catalog_harvardcmt_1976to2025_mw4to10.csv"
    save("global-cmt", pd.read_csv(io.BytesIO(get(u))))

# docs: https://ourworldindata.org/grapher/crop-yields
def crop_yields():
    save("owid-crop-yields", pd.read_csv(io.BytesIO(get("https://ourworldindata.org/grapher/crop-yields.csv"))))

J = {k: v for k, v in globals().items() if callable(v) and k in "exoplanet_koi gwosc_events openngc jpl_close_approaches meteorite_landings silso_sunspots deseq2_results gwas_sumstats protein_properties abalone qsar_fish_toxicity wine_quality concrete_strength materials_properties periodic_table aqsoldb_solubility air_quality appliances_energy predictive_maintenance meteostat_weather ndbc_buoy heart_failure liver_patients gcmt_catalog crop_yields".split()}
from concurrent.futures import ThreadPoolExecutor
def run(k):
    t = time.time()
    try: J[k](); print("  ", k, "%.0f s" % (time.time() - t), flush=True)
    except Exception as e: print("FAIL", k, type(e).__name__, str(e)[:200], flush=True)
list(ThreadPoolExecutor(5).map(run, sys.argv[1:] or J)); print("UNSEEN DONE")
