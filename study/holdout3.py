"""Downloads the third list (PREREG3.md), cuts the preregistered piece, writes one .npy per array and manifest.jsonl.

    python holdout3.py OUT_DIR [group or source name ...]

Needs datasets.py and holdout.py beside it. Each source gets 3 tries, then goes to missing.jsonl; nothing replaces it.
Every loader reads all its fields before it writes the first, so a retry writes nothing twice. A field that is all nan is
left out and listed in missing.jsonl. Text is parsed with the reader's default settings.
Where a row leaves latitude, the first option in the order written is taken (noted at the loader).
"""
import io, json, os, re, shutil, sys, time, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

import datasets as D
import holdout as H
from datasets import emit, get, fetch, cut, middle1, run, ROWS
from holdout import listing, f64, ncopen, uci


def note(source, error):
    with open(os.path.join(D.OUT, "missing.jsonl"), "a") as g:
        g.write(json.dumps(dict(source=source, error=error)) + "\n")
    print("MISSING", source, error, flush=True)


def put(group, ds, name, a):
    if np.isnan(a).all():
        note("%s.%s" % (ds, name), "all nan in the preregistered piece")
    else:
        emit(group, ds, name, a)


def columns(group, ds, pairs):
    """pairs = [(name, whole column as float64)] of one table: the middle 2^18 rows, at most 16 columns"""
    for name, v in pairs[:16]:
        r = min(ROWS, len(v)); s = (len(v) - r) // 2
        put(group, ds, name, v[s:s + r])


def csv(url, name, **kw):
    import pandas as pd
    return pd.read_csv(fetch(url, name), **kw)


# ------------------------------------------------------------------ geo
def coops():
    f = csv("https://api.tidesandcurrents.noaa.gov/api/prod/datagetter?begin_date=20230101&end_date=20230131&station=8454000"
            "&product=water_level&datum=MSL&units=metric&time_zone=gmt&format=csv", "coops.csv")
    f.columns = [c.strip() for c in f.columns]
    columns("geo", "COOPS-tides", [("value", f64(f["Water Level"])), ("sigma", f64(f["Sigma"]))])


def nwis():
    # rdb format: comment lines, a header line, a line of column widths; text codes in a value column become nan
    import pandas as pd
    b = get("https://waterservices.usgs.gov/nwis/iv/?format=rdb&sites=01646500&parameterCd=00060,00065&startDT=2022-01-01&endDT=2022-12-31").decode()
    L = [l for l in b.splitlines() if not l.startswith("#")]
    f = pd.read_csv(io.StringIO("\n".join(L[:1] + L[2:])), sep="\t")
    col = lambda p: [c for c in f.columns if c.endswith("_" + p)][0]
    columns("geo", "NWIS-river", [("discharge", f64(f[col("00060")])), ("gage_height", f64(f[col("00065")]))])


def hadcrut():
    # ensemble-mean analysis; the newest release first, then the previous one
    err = None
    for v in ("5.1.0.0", "5.0.2.0"):
        try:
            p = fetch("https://www.metoffice.gov.uk/hadobs/hadcrut5/data/HadCRUT.%s/analysis/HadCRUT.%s.analysis.anomalies.ensemble_mean.nc" % (v, v), "hadcrut_%s.nc" % v)
            break
        except Exception as e:
            err = e
    else:
        raise err
    print("HADCRUT version", v, flush=True)
    with ncopen(p) as z: a = cut(z["tas_mean"].values)
    put("geo", "HadCRUT5", "tas_mean", a)


def worldclim():
    # months 01, 02, 03; values as rasterio returns them (the nodata number kept)
    import rasterio
    out = []
    with zipfile.ZipFile(fetch("https://geodata.ucdavis.edu/climate/worldclim/2_1/base/wc2.1_10m_tavg.zip", "worldclim.zip")) as z:
        for m in ("01", "02", "03"):
            with rasterio.io.MemoryFile(z.read("wc2.1_10m_tavg_%s.tif" % m)) as mf, mf.open() as r:
                out.append(("tavg_" + m, cut(r.read(1))))
    for k, a in out: put("geo", "WorldClim", k, a)


def asos():
    # 2022 (UTC), routine and special reports (report types 3 and 4, the download form's default)
    v = ["tmpf", "dwpf", "relh", "sknt", "alti", "mslp"]
    f = csv("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?station=JFK&" + "".join("data=%s&" % k for k in v) +
            "year1=2022&month1=1&day1=1&year2=2023&month2=1&day2=1&tz=Etc/UTC&format=onlycomma&latlon=no&elev=no&missing=M&trace=T&report_type=3&report_type=4",
            "asos.csv", na_values=["M"])
    columns("geo", "ASOS-metar", [(k, f64(f[k])) for k in v])


def cmip6():
    # daily ("daily or monthly"), first member by name, its first store in the catalogue; the middle time slices
    import pandas as pd, zarr, fsspec
    c = pd.read_csv(fetch("https://storage.googleapis.com/cmip6/cmip6-zarr-consolidated-stores.csv", "cmip6.csv"))
    c = c[(c.source_id == "GFDL-ESM4") & (c.experiment_id == "historical") & (c.variable_id == "tas")]
    for t in ("day", "Amon"):
        s = c[c.table_id == t]
        if len(s): break
    row = s.sort_values("member_id", kind="stable").iloc[0]
    print("CMIP6 store", row.zstore, flush=True)
    z = zarr.open(fsspec.get_mapper(row.zstore, token="anon"), mode="r")["tas"]
    k = max(1, D.CAP // (z.shape[1] * z.shape[2])); a = max(0, (z.shape[0] - k) // 2)
    put("geo", "CMIP6-tas", "tas", np.asarray(z[a:a + k]))


def openflights():
    import pandas as pd
    f = pd.read_csv(fetch("https://raw.githubusercontent.com/jpatokal/openflights/master/data/airports.dat", "airports.dat"), header=None, na_values=["\\N"])
    columns("geo", "OpenFlights", [("latitude", f64(f[6])), ("longitude", f64(f[7])), ("altitude", f64(f[8]))])


# ------------------------------------------------------------------ astro, physics, chemistry
def koi():
    v = ["koi_period", "koi_time0bk", "koi_impact", "koi_duration", "koi_depth", "koi_prad", "koi_teq", "koi_steff"]
    f = csv("https://exoplanetarchive.ipac.caltech.edu/TAP/sync?query=select+%s+from+cumulative&format=csv" % ",".join(v), "koi.csv")
    columns("astro", "KOI", [(k, f64(f[k])) for k in v])


def magic():
    import pandas as pd
    with uci("159/magic+gamma+telescope.zip", "magic.zip") as z:
        f = pd.read_csv(z.open("magic04.data"), header=None)
    n = ["fLength", "fWidth", "fSize", "fConc", "fConc1", "fAsym", "fM3Long", "fM3Trans", "fAlpha", "fDist"]
    columns("physics", "MAGIC", [(k, f64(f[i])) for i, k in enumerate(n)])


def qm9():
    f = csv("https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/qm9.csv", "qm9.csv")
    columns("chemistry", "QM9", [(k, f64(f[k])) for k in ["mu", "alpha", "homo", "lumo", "gap", "r2", "zpve", "u0", "cv"]])


# ------------------------------------------------------------------ sensors, energy, finance
def beijing():
    import pandas as pd
    with uci("501/beijing+multi+site+air+quality+data.zip", "beijing.zip") as z:
        inner = [x for x in z.namelist() if x.endswith(".zip")]
        if inner: z = zipfile.ZipFile(io.BytesIO(z.read(inner[0])))
        n = sorted((x for x in z.namelist() if x.endswith(".csv") and "PRSA_Data_" in os.path.basename(x)), key=os.path.basename)[0]
        print("BEIJING file", n, flush=True)
        f = pd.read_csv(z.open(n))
    columns("sensors", "Beijing-air", [(k, f64(f[k])) for k in ["PM2.5", "PM10", "SO2", "NO2", "CO", "O3", "TEMP", "PRES", "DEWP", "WSPM"]])


def ett():
    f = csv("https://raw.githubusercontent.com/zhouhaoyi/ETDataset/main/ETT-small/ETTm1.csv", "ettm1.csv")
    columns("sensors", "ETT", [(k, f64(f[k])) for k in f.columns if k != "date"])


def jena():
    import pandas as pd
    with zipfile.ZipFile(fetch("https://storage.googleapis.com/tensorflow/tf-keras-datasets/jena_climate_2009_2016.csv.zip", "jena.zip")) as z:
        f = pd.read_csv(z.open("jena_climate_2009_2016.csv"))
    columns("sensors", "Jena-climate", [(k, f64(f[k])) for k in f.columns if k != "Date Time"])


def opsd():
    f = csv("https://data.open-power-system-data.org/time_series/latest/time_series_60min_singleindex.csv", "opsd.csv")
    c = list(f.select_dtypes("number").columns[:12])
    columns("energy", "OPSD", [(k, f64(f[k])) for k in c])


def fred():
    # one request a series, so each array is that series' own dates; "." and empty are nan.
    # curl with its own User-Agent: the server resets the HTTP/2 stream for the "Mozilla/5.0" that fetch() sends
    import pandas as pd, subprocess
    out = []
    for k in ["DGS10", "DEXUSEU", "DEXJPUS", "VIXCLS", "DCOILWTICO", "SP500"]:
        b = subprocess.run(["curl", "-sSL", "--fail", "--retry", "3", "--max-time", "120", "https://fred.stlouisfed.org/graph/fredgraph.csv?id=" + k],
                           check=True, capture_output=True).stdout
        f = pd.read_csv(io.BytesIO(b), na_values=["."])
        out.append((k, f64(f[k])))
    columns("finance", "FRED", out)


# ------------------------------------------------------------------ medical, audio, ml, seismic, simulation
def bidmc():
    # the csv form ("csv or wfdb"), record 01
    f = csv("https://physionet.org/files/bidmc/1.0.0/bidmc_csv/bidmc_01_Signals.csv", "bidmc01.csv")
    out = [(k.strip().rstrip(",") or "c%d" % i, middle1(f64(f[k]))) for i, k in enumerate(f.columns) if not k.strip().startswith("Time")]
    for k, a in out: put("medical", "BIDMC", k, a)


def apnea():
    import wfdb
    r = wfdb.rdrecord("a01", pn_dir="apnea-ecg/1.0.0")
    put("medical", "apnea-ecg", "ECG", middle1(r.p_signal[:, r.sig_name.index("ECG")]))


def esc50():
    # the first 6 files of audio/ by name, joined into one stream
    import soundfile as sf
    x = json.loads(get("https://api.github.com/repos/karolpiczak/ESC-50/contents/audio"))
    names = sorted(e["name"] for e in x if e["name"].endswith(".wav"))[:6]
    parts = [sf.read(io.BytesIO(get("https://raw.githubusercontent.com/karolpiczak/ESC-50/master/audio/" + n)), dtype="float32")[0] for n in names]
    print("ESC50 files", names, flush=True)
    put("audio", "ESC-50", "6files", middle1(np.concatenate(parts)))


def vit():
    H.weights("google/vit-base-patch16-224", "ViT-weights")


def fasttext():
    # wiki-news ("wiki-news or crawl"), 300d-1M; first 20,000 words, then the middle whole rows (at most 2^20 values)
    p = fetch("https://dl.fbaipublicfiles.com/fasttext/vectors-english/wiki-news-300d-1M.vec.zip", "fasttext.zip")
    rows = []
    with zipfile.ZipFile(p) as z, z.open("wiki-news-300d-1M.vec") as f:
        next(f)                                                        # the "words dimensions" line
        for line in f:
            rows.append(np.array(line.rstrip().split(b" ")[1:], np.float32))
            if len(rows) == 20000: break
    put("ml", "fastText", "wiki-news_300d", cut(np.stack(rows)))


def geofon():
    # 2023-01-01 00:00-01:00; the first GE station by name (then location code) that returns BHZ data for that hour
    from obspy import read
    t = "start=2023-01-01T00:00:00&end=2023-01-01T01:00:00"
    B = "https://geofon.gfz.de/fdsnws/"
    L = get(B + "station/1/query?net=GE&cha=BHZ&level=channel&format=text&" + t).decode().splitlines()
    col = [c.strip() for c in L[0].lstrip("#").split("|")]
    rows = sorted((dict(zip(col, l.split("|"))) for l in L[1:] if l.strip()), key=lambda r: (r["Station"], r["Location"]))
    for r in rows[:30]:
        b = get(B + "dataselect/1/query?net=GE&sta=%s&loc=%s&cha=BHZ&%s" % (r["Station"], r["Location"] or "--", t))
        if b: break
    else:
        raise ValueError("no data from the first 30 GE stations")
    print("GEOFON station", r["Station"], "location", repr(r["Location"]), flush=True)
    st = read(io.BytesIO(b)); st.sort(["starttime"])
    x = np.concatenate([tr.data for tr in st]).astype(np.float64) / float(r["Scale"])
    put("seismic", "GEOFON", "samples", middle1(x.astype(np.float32)))


def pdebench():
    # DaRUS record of PDEBench; 1D Burgers first ("Burgers or Advection"), by file name, only files below 2 GB
    d = json.loads(get("https://darus.uni-stuttgart.de/api/datasets/:persistentId/?persistentId=doi:10.18419/darus-2986"))
    F = [x["dataFile"] for x in d["data"]["latestVersion"]["files"]]
    size = {}
    for kind in ("1D_Burgers", "1D_Advection"):
        c = sorted((x for x in F if x["filename"].startswith(kind) and x["filename"].endswith((".hdf5", ".h5"))), key=lambda x: x["filename"])
        size[kind] = (len(c), min((x["filesize"] for x in c), default=0))
        ok = [x for x in c if x["filesize"] < 2e9]
        if ok: break
    else:
        raise ValueError("no 1D Burgers or Advection hdf5 below 2 GB; (files, smallest bytes): %s" % size)
    import h5py
    p = fetch("https://darus.uni-stuttgart.de/api/access/datafile/%d" % ok[0]["id"], "pdebench.hdf5")
    print("PDEBENCH file", ok[0]["filename"], flush=True)
    with h5py.File(p, "r") as h:
        t = h["tensor"]
        if t.ndim > 2:                                                 # read only the middle slices that cut() would keep
            per = int(np.prod(t.shape[-2:])); n = int(np.prod(t.shape[:-2]))
            k = max(1, D.CAP // per); s = max(0, (n - k) // 2)
            a = t[s:s + k] if t.ndim == 3 else cut(t[()])
        else:
            a = cut(t[()])
    put("simulation", "PDEBench-1D", "tensor", a)


def many(*jobs):
    return lambda: list(jobs)


GROUPS = {"geo": many(("coops", coops), ("nwis", nwis), ("hadcrut", hadcrut), ("worldclim", worldclim), ("asos", asos), ("cmip6", cmip6), ("openflights", openflights)),
          "astro": many(("koi", koi)),
          "physics": many(("magic", magic)),
          "chemistry": many(("qm9", qm9)),
          "sensors": many(("beijing", beijing), ("ett", ett), ("jena", jena)),
          "energy": many(("opsd", opsd)),
          "finance": many(("fred", fred)),
          "medical": many(("bidmc", bidmc), ("apnea", apnea)),
          "audio": many(("esc50", esc50)),
          "ml": many(("vit", vit), ("fasttext", fasttext)),
          "seismic": many(("geofon", geofon)),
          "simulation": many(("pdebench", pdebench))}


def tries(job):
    name, f = job
    def g():
        for k in range(3):
            try:
                return f()
            except Exception as e:
                print("TRY %d failed: %s %s %s" % (k + 1, name, type(e).__name__, str(e)[:200]), flush=True)
                if k == 2: raise
                time.sleep(20)
    return run((name, g))


if __name__ == "__main__":
    os.makedirs(D.TMP, exist_ok=True)
    jobs = []
    for g in sys.argv[2:] or list(GROUPS):
        j = GROUPS[g]() if g in GROUPS else [x for k in GROUPS for x in GROUPS[k]() if x[0] == g]
        if not j: sys.exit("unknown group " + g)
        jobs += j
    with ThreadPoolExecutor(4) as ex:
        r = list(ex.map(tries, jobs))
    shutil.rmtree(D.TMP, ignore_errors=True)
    print("DATASETS DONE: %d sources, %d missing" % (len(r), sum(e is not None for _, e in r)))
