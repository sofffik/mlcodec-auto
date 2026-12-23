"""Downloads the held-out list of PREREG2.md, cuts the preregistered piece, writes one .npy per array and manifest.jsonl.

    python holdout.py OUT_DIR [group ...]      groups: geo astro physics chemistry sensors finance medical audio ml seismic

Needs datasets.py beside it (helpers, sampling). A source that fails is written to missing.jsonl; nothing replaces it.
Choices left open by a row of the table were fixed before any data was looked at and are noted at each loader.
"""
import gzip, io, json, os, re, struct, sys, tarfile, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

import datasets as D
from datasets import emit, table, get, fetch, cut, middle1, run, ROWS, CAP


def listing(url):
    """file and folder names of a plain web directory index, in name order"""
    h = get(url).decode("utf-8", "replace")
    return sorted(set(x for x in re.findall(r'href="([^"?]+)"', h) if not x.startswith(("/", "..", "http"))))


def f64(x):
    import pandas as pd
    return pd.to_numeric(x, errors="coerce").to_numpy(np.float64)


def frame(f, cols):
    return np.stack([f64(f[c]) for c in cols], 1)


def ncopen(path):
    """xarray with its default decoding (scale, offset, fill to nan); HDF5 files by h5netcdf, classic netCDF by scipy"""
    import xarray as xr
    with open(path, "rb") as f: magic = f.read(3)
    return xr.open_dataset(path, engine="scipy" if magic == b"CDF" else "h5netcdf", decode_times=False)


def uci(url, name):
    return zipfile.ZipFile(fetch("https://archive.ics.uci.edu/static/public/" + url, name))


# ------------------------------------------------------------------ geo
def usgs():
    # month: January 2023 (the year of row 2), time ascending
    import pandas as pd
    p = fetch("https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime=2023-01-01&endtime=2023-02-01&minmagnitude=1&orderby=time-asc", "usgs.csv")
    c = ["latitude", "longitude", "depth", "mag", "gap", "dmin", "rms"]
    table("geo", "USGS-quakes", frame(pd.read_csv(p), c), c)


def gsod():
    # the first 40 station files of 2023 by file name, one after another; missing-value codes kept
    import pandas as pd
    B = "https://www.ncei.noaa.gov/data/global-summary-of-the-day/access/2023/"
    c = ["TEMP", "DEWP", "SLP", "STP", "VISIB", "WDSP", "MAX", "MIN", "PRCP"]
    names = [n for n in listing(B) if n.endswith(".csv")][:40]
    a = np.concatenate([frame(pd.read_csv(io.BytesIO(get(B + n))), c) for n in names])
    table("geo", "GSOD", a, c)


def oisst():
    # day: 2023-01-01; the two length-1 axes (time, zlev) dropped
    p = fetch("https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/v2.1/access/avhrr/202301/oisst-avhrr-v02r01.20230101.nc", "oisst.nc")
    with ncopen(p) as z:
        a = {k: cut(np.squeeze(z[k].values)) for k in ("sst", "anom", "err", "ice")}
    for k, v in a.items(): emit("geo", "OISST", k, v)


def chirps():
    # month: January 2023. The row asks for the 0.25 degree global monthly GeoTIFF. The official server has global monthly
    # GeoTIFFs at 0.05 degree only (p25 exists for daily alone), so only a p25 monthly file would be accepted.
    import rasterio
    B = "https://data.chc.ucsb.edu/products/CHIRPS/v2.0/global_monthly/tifs/"
    if "p25/" not in listing(B):
        raise ValueError("no 0.25 degree global monthly GeoTIFF at the official server (%s holds 0.05 degree files only)" % B)
    b = gzip.decompress(get(B + "p25/chirps-v2.0.2023.01.tif.gz"))
    with rasterio.io.MemoryFile(b) as m, m.open() as r:
        emit("geo", "CHIRPS", "rainfall", cut(r.read(1)))


def argo():
    # centre: aoml (first by name); the first 30 float folders by name; each variable flattened profile by profile, floats one after another, fill = nan
    B = "https://data-argo.ifremer.fr/dac/aoml/"
    ids = [n.rstrip("/") for n in listing(B) if re.fullmatch(r"\d+/", n)][:30]
    V = ["PRES", "TEMP", "PSAL", "PRES_ADJUSTED", "TEMP_ADJUSTED", "PSAL_ADJUSTED"]
    parts = {v: [] for v in V}
    for i in ids:
        p = fetch("%s%s/%s_prof.nc" % (B, i, i), "argo_%s.nc" % i)
        with ncopen(p) as z:
            shape = z["PRES"].shape
            for v in V:
                parts[v].append(z[v].values.ravel() if v in z else np.full(int(np.prod(shape)), np.nan, np.float32))
    for v in V: emit("geo", "Argo", v, middle1(np.concatenate(parts[v])))


def dem():
    # tile: n40w106; window: the middle whole rows of the tile, at most 2^20 values
    import rasterio
    from rasterio.windows import Window
    with rasterio.open("/vsicurl/https://prd-tnm.s3.amazonaws.com/StagedProducts/Elevation/13/TIFF/current/n40w106/USGS_13_n40w106.tif") as r:
        k = max(1, CAP // r.width); s = max(0, (r.height - k) // 2)
        a = r.read(1, window=Window(0, s, r.width, k))
    emit("geo", "3DEP-elevation", "elevation", a)


def goes():
    # 2023 day 001, hour 18 UTC; first file by name of the CONUS L1b radiances (that is channel 1) and of the full-disk
    # L2 cloud-top temperature (ACHT has no CONUS product)
    B = "https://noaa-goes16.s3.amazonaws.com/"
    out = []
    for prod, var in (("ABI-L1b-RadC", "Rad"), ("ABI-L2-ACHTF", "TEMP")):
        x = get(B + "?list-type=2&prefix=%s/2023/001/18/" % prod).decode()
        key = sorted(re.findall(r"<Key>([^<]+)</Key>", x))[0]
        print("GOES file", key, flush=True)
        p = fetch(B + key, "goes_%s.nc" % var)
        with ncopen(p) as z: out.append((var, cut(z[var].values)))
    for var, a in out: emit("geo", "GOES16-ABI", var, a)


# ------------------------------------------------------------------ astro, physics
def tess():
    # sector 1; the first 10 light curve files by name, columns joined file after file
    from astropy.io import fits
    s = get("https://archive.stsci.edu/missions/tess/download_scripts/sector/tesscurl_sector_1_lc.sh").decode()
    f = sorted((m.group(1), m.group(2)) for m in re.finditer(r"-o (\S+_lc\.fits) (https\S+)", s))[:10]
    c = ["TIME", "SAP_FLUX", "PDCSAP_FLUX", "SAP_BKG"]
    parts = {k: [] for k in c}
    for name, url in f:
        with fits.open(fetch(url, name)) as h:
            for k in c:
                v = np.asarray(h[1].data[k]); parts[k].append(v.astype(v.dtype.newbyteorder("=")))
    for k in c: emit("astro", "TESS", k, middle1(np.concatenate(parts[k]), ROWS))


def ligo():
    # GWTC-1 release v3, the 32 s 4 kHz HDF5 files
    import h5py
    B = "https://gwosc.org/eventapi/json/GWTC-1-confident/GW150914/v3/"
    out = []
    for d in ("H1", "L1"):
        p = fetch(B + "%s-%s_GWOSC_4KHZ_R1-1126259447-32.hdf5" % (d[0], d), "ligo_%s.hdf5" % d)
        with h5py.File(p, "r") as h: out.append((d, h["strain/Strain"][()]))
    for d, a in out: emit("physics", "LIGO-strain", d, cut(a))


def dimuon():
    # CERN open data record 545, Dimuon_DoubleMu.csv
    import pandas as pd
    f = pd.read_csv(fetch("https://opendata.cern.ch/record/545/files/Dimuon_DoubleMu.csv", "dimuon.csv"))
    f.columns = [c.strip() for c in f.columns]
    c = ["E1", "px1", "py1", "pz1", "pt1", "eta1", "phi1", "M"]
    table("physics", "CERN-dimuon", frame(f, c), c)


def susy():
    import pandas as pd
    with uci("279/susy.zip", "susy.zip") as z:
        n = [x for x in z.namelist() if x.endswith(".csv.gz")][0]
        with z.open(n) as raw, gzip.GzipFile(fileobj=raw) as g:
            f = pd.read_csv(g, header=None, nrows=ROWS)
    table("physics", "HEP-SUSY", f.iloc[:, :16].to_numpy(np.float64))


# ------------------------------------------------------------------ chemistry
def md17():
    z = np.load(fetch("http://www.quantum-machine.org/gdml/data/npz/md17_ethanol.npz", "md17.npz"))
    out = [(k, cut(z[k])) for k in ("R", "E", "F")]
    for k, a in out: emit("chemistry", "MD17-ethanol", k, a)


def supercon():
    # train.csv
    import pandas as pd
    with uci("464/superconductivty+data.zip", "supercon.zip") as z:
        f = pd.read_csv(z.open("train.csv"))
    table("chemistry", "Superconductivity", frame(f, f.columns[:16]), list(f.columns[:16]))


# ------------------------------------------------------------------ sensors, finance
def appliances():
    import pandas as pd
    with uci("374/appliances+energy+prediction.zip", "appliances.zip") as z:
        f = pd.read_csv(z.open("energydata_complete.csv"))
    c = list(f.select_dtypes("number").columns[:16])
    table("sensors", "Appliances", frame(f, c), c)


def har():
    # the train part; each signal stays windows x 128
    with uci("240/human+activity+recognition+using+smartphones.zip", "har.zip") as z:
        inner = [x for x in z.namelist() if x.endswith("Dataset.zip")]
        if inner: z = zipfile.ZipFile(io.BytesIO(z.read(inner[0])))
        out = []
        for s in ("body_acc", "body_gyro"):
            for ax in "xyz":
                n = "UCI HAR Dataset/train/Inertial Signals/%s_%s_train.txt" % (s, ax)
                out.append(("%s_%s" % (s, ax), cut(np.loadtxt(z.open(n), dtype=np.float64))))
    for k, a in out: emit("sensors", "HAR-inertial", k, a)


def nab():
    # every file of data/realKnownCause in the repository, one array a series
    import pandas as pd
    B = "https://raw.githubusercontent.com/numenta/NAB/master/data/realKnownCause/"
    names = ["ambient_temperature_system_failure", "cpu_utilization_asg_misconfiguration", "ec2_request_latency_system_failure",
             "machine_temperature_system_failure", "nyc_taxi", "rogue_agent_key_hold", "rogue_agent_key_updown"]
    out = [(n, f64(pd.read_csv(io.BytesIO(get(B + n + ".csv")))["value"])) for n in names]
    for n, a in out: emit("sensors", "NAB", n, middle1(a))


def ecb():
    # file order (newest first), N/A = nan
    import pandas as pd
    with zipfile.ZipFile(io.BytesIO(get("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-hist.zip"))) as z:
        f = pd.read_csv(z.open("eurofxref-hist.csv"), na_values=["N/A"])
    c = ["USD", "JPY", "GBP", "CHF", "SEK", "NOK", "CAD", "AUD"]
    table("finance", "ECB-FX", frame(f, c), c)


# ------------------------------------------------------------------ medical
def gait():
    # gaitndd (Neuro-Degenerative Disease), the first 4 records by name, every channel, wfdb physical units
    import wfdb
    names = sorted(get("https://physionet.org/files/gaitndd/1.0.0/RECORDS").decode().split())[:4] if _has("https://physionet.org/files/gaitndd/1.0.0/RECORDS") else None
    if names is None:
        names = sorted({n[:-4] for n in listing("https://physionet.org/files/gaitndd/1.0.0/") if n.endswith(".hea")})[:4]
    out = []
    for n in names:
        r = wfdb.rdrecord(n, pn_dir="gaitndd/1.0.0")
        out += [("%s_%s" % (n, r.sig_name[c]), middle1(r.p_signal[:, c])) for c in range(r.n_sig)]
    for k, a in out: emit("medical", "gait", k, a)


def _has(url):
    try:
        get(url); return True
    except Exception:
        return False


def mimic():
    # mimic4wdb 0.1.0, the first record of its RECORDS lists; its first 4 channels; samples at their stored rate
    # (no frame averaging), the middle 2^20 frames of the record, then the middle 2^20 samples of each channel
    import wfdb
    B = "mimic4wdb/0.1.0"
    U = "https://physionet.org/files/%s/" % B
    d = get(U + "RECORDS").decode().split()[0].strip("/")
    n = get(U + d + "/RECORDS").decode().split()[0] if _has(U + d + "/RECORDS") else d.split("/")[-1]
    pn, n = ("%s/%s/%s" % (B, d, n)).rsplit("/", 1)      # the inner list gives folder/record
    h = wfdb.rdheader(n, pn_dir=pn, rd_segments=True)
    s = max(0, (h.sig_len - CAP) // 2); e = min(h.sig_len, s + CAP)
    names = h.sig_name if h.sig_name else h.get_sig_name()
    want = list(names[:4])
    print("MIMIC record", pn, n, "channels", want, flush=True)
    r = wfdb.rdrecord(n, pn_dir=pn, sampfrom=s, sampto=e, channel_names=want, smooth_frames=False)
    out = [(k, middle1(np.asarray(x, np.float64))) for k, x in zip(r.sig_name, r.e_p_signal)]
    for k, a in out: emit("medical", "MIMIC-wave", k, a)


# ------------------------------------------------------------------ audio, ml, seismic
def librispeech():
    # the first 8 .flac paths of dev-clean by name, joined into one stream
    import soundfile as sf
    p = fetch("https://www.openslr.org/resources/12/dev-clean.tar.gz", "libri.tgz")
    with tarfile.open(p, "r:gz") as tf:
        names = sorted(m for m in tf.getnames() if m.endswith(".flac"))[:8]
        parts = [sf.read(io.BytesIO(tf.extractfile(m).read()), dtype="float32")[0] for m in names]
    emit("audio", "LibriSpeech", "8utt", middle1(np.concatenate(parts)))


def glove():
    # nlp.stanford.edu redirects here (Stanford's own download host); the old name does not answer from the machine
    p = fetch("https://downloads.cs.stanford.edu/nlp/data/glove.6B.zip", "glove.zip")
    rows = []
    with zipfile.ZipFile(p) as z, z.open("glove.6B.50d.txt") as f:
        for line in f:
            rows.append(np.array(line.rstrip().split(b" ")[1:], np.float32))
            if len(rows) == 20000: break
    emit("ml", "GloVe", "50d_20000", cut(np.stack(rows)))


def weights(repo, ds):
    """the 4 largest float tensors of model.safetensors (the rule of datasets.py), as stored"""
    p = fetch("https://huggingface.co/%s/resolve/main/model.safetensors" % repo, "holdout_%s.st" % ds)
    T = {"F32": "<f4", "F64": "<f8"}
    with open(p, "rb") as f:
        n, = struct.unpack("<Q", f.read(8)); H = json.loads(f.read(n))
        t = sorted((x for x in H if x != "__metadata__" and H[x]["dtype"] in T), key=lambda x: -np.prod(H[x]["shape"]))[:4]
        out = []
        for x in t:
            a, b = H[x]["data_offsets"]; f.seek(8 + n + a)
            out.append((x, cut(np.frombuffer(f.read(b - a), T[H[x]["dtype"]]).reshape(H[x]["shape"]))))
    if not out: raise ValueError("no float32/float64 tensors")
    for x, v in out: emit("ml", ds, x, v)


def iris():
    # IU.ANMO.00.BHZ, 2023-01-01 00:00-01:00. The irisws timeseries service answers "This service has been retired", so the
    # same record comes from the same archive's FDSN services: miniSEED (obspy) divided by the channel's sensitivity (what
    # the old service's scale=AUTO did), float64, velocity in m/s
    from obspy import read
    q = "net=IU&sta=ANMO&loc=00&cha=BHZ&start=2023-01-01T00:00:00&end=2023-01-01T01:00:00"
    st = read(io.BytesIO(get("https://service.iris.edu/fdsnws/dataselect/1/query?" + q))); st.sort(["starttime"])
    t = get("https://service.iris.edu/fdsnws/station/1/query?level=channel&format=text&" + q).decode().splitlines()
    col = [c.strip() for c in t[0].lstrip("#").split("|")]
    row = dict(zip(col, t[1].split("|")))
    x = np.concatenate([tr.data for tr in st]).astype(np.float64) / float(row["Scale"])
    emit("seismic", "IRIS-velocity", "samples", middle1(x))


def one(name, f):
    return lambda: [(name, f)]


def many(*jobs):
    return lambda: list(jobs)


GROUPS = {"geo": many(("usgs", usgs), ("gsod", gsod), ("oisst", oisst), ("chirps", chirps), ("argo", argo), ("3dep", dem), ("goes", goes)),
          "astro": one("tess", tess),
          "physics": many(("ligo", ligo), ("dimuon", dimuon), ("susy", susy)),
          "chemistry": many(("md17", md17), ("superconductivity", supercon)),
          "sensors": many(("appliances", appliances), ("har", har), ("nab", nab)),
          "finance": one("ecb", ecb),
          "medical": many(("gait", gait), ("mimic", mimic)),
          "audio": one("librispeech", librispeech),
          "ml": many(("glove", glove), ("whisper-tiny", lambda: weights("openai/whisper-tiny", "whisper-tiny")),
                     ("minilm", lambda: weights("sentence-transformers/all-MiniLM-L6-v2", "MiniLM-embeddings"))),
          "seismic": one("iris", iris)}


if __name__ == "__main__":
    os.makedirs(D.TMP, exist_ok=True)
    jobs = []
    for g in sys.argv[2:] or list(GROUPS):
        # a group name, or one source name inside a group
        if g in GROUPS:
            jobs += GROUPS[g]()
        else:
            j = [x for k in GROUPS for x in GROUPS[k]() if x[0] == g]
            if not j: sys.exit("unknown group " + g)
            jobs += j
    with ThreadPoolExecutor(4) as ex:
        r = list(ex.map(run, jobs))
    print("DATASETS DONE: %d sources, %d missing" % (len(r), sum(e is not None for _, e in r)))
