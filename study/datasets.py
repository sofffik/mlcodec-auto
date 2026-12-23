"""Downloads every dataset of PREREG.md, cuts the preregistered piece, writes one .npy per array and manifest.jsonl.

    python datasets.py OUT_DIR [group ...]      groups: fcb sdr era5 ecmwf gfs astro sensors finance lidar medical control near

One manifest line per array: id, dataset, group, dtype, shape, sha256, truth ({"step","ref"} or null), grid ("none", "yes", "?").
A source that fails is written to missing.jsonl with its error; nothing replaces it.
"""
import bz2, gzip, hashlib, io, json, os, re, struct, subprocess, sys, tarfile, traceback, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
import numpy as np

CAP = 1 << 20
ROWS = 1 << 18
UA = {"User-Agent": "Mozilla/5.0"}
OUT = sys.argv[1] if len(sys.argv) > 1 else "arrays"
TMP = os.path.join(OUT, "_dl")


def get(url, rng=None, timeout=300):
    h = dict(UA)
    if rng:
        h["Range"] = "bytes=%d-%d" % rng
    return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout).read()


def fetch(url, name):
    p = os.path.join(TMP, name)
    if not os.path.exists(p):
        subprocess.run(["curl", "-sSL", "--fail", "--retry", "3", "-A", UA["User-Agent"], "-o", p + ".part", url], check=True)
        os.replace(p + ".part", p)
    return p


def middle1(a, cap=CAP):
    s = max(0, (a.shape[0] - cap) // 2)
    return a[s:s + cap]


def cut(a):
    """the preregistered piece: middle values, middle whole rows, or middle slices of a volume (kept 3-D)"""
    if a.ndim == 1:
        return middle1(a)
    if a.ndim == 2:
        r = max(1, CAP // a.shape[1]); s = max(0, (a.shape[0] - r) // 2)
        return a[s:s + r]
    a = a.reshape((-1,) + a.shape[-2:])
    per = a.shape[1] * a.shape[2]
    if per >= CAP:
        return cut(a[a.shape[0] // 2])
    k = max(1, CAP // per); s = max(0, (a.shape[0] - k) // 2)
    return a[s:s + k]


def emit(group, dataset, name, a, truth=None, grid="?"):
    a = np.ascontiguousarray(a)
    a = a.astype(a.dtype.newbyteorder("="))
    if a.dtype not in (np.float32, np.float64):
        raise TypeError("%s: %s" % (name, a.dtype))
    i = re.sub(r"[^A-Za-z0-9_.-]", "_", "%s.%s.%s" % (group, dataset, name))
    np.save(os.path.join(OUT, i + ".npy"), a)
    rec = dict(id=i, dataset=dataset, group=group, dtype=str(a.dtype), shape=list(a.shape), sha256=hashlib.sha256(a.tobytes()).hexdigest(), truth=truth, grid=grid)
    with open(os.path.join(OUT, "manifest.jsonl"), "a") as f:
        f.write(json.dumps(rec) + "\n")
    print("ARRAY", i, a.dtype, a.shape, flush=True)


def table(group, dataset, a, names=None, grid="?"):
    r = min(ROWS, a.shape[0]); s = (a.shape[0] - r) // 2
    for c in range(min(16, a.shape[1])):
        emit(group, dataset, names[c] if names else "c%02d" % c, np.ascontiguousarray(a[s:s + r, c]), grid=grid)


# ------------------------------------------------------------------ FCBench: types and shapes from the authors' test_fpzip.sh
FCB = """msg-bt 15S7iTr_Yoo6oVv5TOemah0wP1K7VX5R1 f8 33298679
num-brain 1D2WEJonO3GWQwAQxSokO6Pn4kffalhCy f8 17730000
num-control 13Lpx_S0W4K5hBMOvyW61PFUOv9BXGOMN f8 19938093
rsim 1C6opL2ZyJyU4074uc9T9eJBnyTvhW16- f4 2048 11509
astro-mhd 1gp2pUEtr8FP3g7hbu4EhDYtTyg2eVoBr f8 130 514 1026
astro-pt 1ZI6h-8OOW2h7DG9L4P9tIGrUo_KBMH2R f8 512 256 640
miranda3d 1jTCH1i_1w_zGvfBydT1Ac-kJK-H4DZHS f4 1024 1024 1024
turbulence 11MNFi9pGpU9IDw1QSZrA-y2oY5xPNyzs f4 256 256 256
wave 1jokNzOoEHOrXpCw8glhGzA_1lJxedKx2 f4 512 512 512
hurricane 1h48gO2JNCNWMVaEPsIHPBkNllgtHDzcf f4 100 500 500
citytemp 1S6MN7A0BxbQJ0MWZWF7HPdFn2-O6fLlb f4 2906326
ts-gas 1P2rLx16bVLJZEdnwGYipXk0aHlkOJtQl f4 76863200
phone-gyro 18WPrgYKUKg1vOuKatDgAQu7_2iDQ6EnK f8 13932632 3
wesad-chest 1v1Mz4ka_kmwFF5Bcb7QXg8pAYZ43_Ptv f8 4255300 8
jane-street 19JQgBJaLeHBaCV6G-Tcpqye8BQVWlqFt f8 1664520 136
nyc-taxi 1ODXvl_gsohxv4z29aNfL0gk458fiZYYO f8 12748986 7
gas-price 1n4ihLBaIbQji2iMjlAzTDL1_ryhG6E5z f8 36942486 3
solar-wind 1sVAEV0wLdfrrXFm6uQKvYU0412vKlaQa f4 7571081 14
acs-wht 1i0AK1sLjYBnISDU9e8_FbV0OsowExHV3 f4 7500 7500
hdr-night 1zgHWgF3xYTeQXHY04P6vewcgzMgsQQrZ f4 8192 16384
hdr-palermo 1d624EAKKy9KoZ1g2exRy9v6BaHM18GKH f4 10268 20536
hst-wfc3-uvis 11CSs6GMg6H_IIXGd_Rzrg6AjbC4fNLrB f4 5329 5110
hst-wfc3-ir 1IqngOcGb-Kd8_3qevjwIp3oR88xHTJLM f4 2484 2417
spitzer-irac 167QBkioAKm0lDUn9PaVsCG-5mPxpawSI f4 6456 6389
g24-78-usb 12zF9g7oWo9kkIB0Y0QtOWBW0dZt2J_2Q f4 2426 371 371
jws-mirimage 1SIB0wg5SmH0L3i8neoIwLHazuykwcNYK f4 40 1024 1032
tpcH-order 1BFbsUJjt9nS1n9wIFAEng07Mpgyozjgz f8 15000000
tpcxBB-store 1QIAtpHc-WLVHa5KFj2UgzcGS9tHIv6L1 f8 8228343 12
tpcxBB-web 1TVdj2kirdpIShuFMnfKUWBowMyeiC3_w f8 8223189 15
tpcH-lineitem 1RNU6Xg7tSei34bS8fAVRTRU_jpVYcmGK f4 59986051 4
tpcDS-catalog 1W_wDxENpUOZ-uIyAmZfhu-2Pr4Z1VP_s f4 2880058 15
tpcDS-store 1L-ED3uP1oXFzoVLYJ17EvEq7ObqYhT7k f4 5760749 12
tpcDS-web 1_4RgPBsOr57wkiM9wkVXBptVTRd4CYl7 f4 1439247 15"""


def fcb_one(line):
    name, fid, dt = line.split()[:3]; dims = [int(x) for x in line.split()[3:]]
    p = os.path.join(TMP, "fcb_" + name)
    if not os.path.exists(p):
        import gdown
        gdown.download(id=fid, output=p, quiet=True)
    n = os.path.getsize(p); want = int(np.prod(dims)) * int(dt[1])
    if n != want:
        with open(p, "rb") as f: head = f.read(16)
        raise ValueError("size %d, expected %d, head %r" % (n, want, head))
    a = np.memmap(p, "<" + dt, "r", shape=tuple(dims))
    if len(dims) == 2 and dims[1] <= 136:
        table("fcb", name, a)
    else:
        emit("fcb", name, "a", cut(a))
    del a; os.remove(p)


def fcb():
    return [("fcb:" + l.split()[0], (lambda l=l: fcb_one(l))) for l in FCB.splitlines()]


# ------------------------------------------------------------------ SDRBench
SDR = [("CESM-ATM", "CESM-ATM/SDRBENCH-CESM-ATM-1800x3600.tar.gz", (1800, 3600), 8), ("Hurricane", "Hurricane-ISABEL/SDRBENCH-Hurricane-ISABEL-100x500x500.tar.gz", (100, 500, 500), 1),
       ("NYX", "EXASKY/NYX/SDRBENCH-EXASKY-NYX-512x512x512.tar.gz", (512, 512, 512), 1), ("EXAALT-2869440", "EXAALT/SDRBENCH-EXAALT-2869440.tar.gz", (2869440,), 1),
       ("EXAALT-copper", "EXAALT/SDRBENCH-EXAALT-copper.tar.gz", None, 1), ("EXAFEL", "EXAFEL/SDRBENCH-EXAFEL-10x32x185x388.tar.gz", (320, 185, 388), 1),
       ("QMCPACK", "QMCPACK/SDRBENCH-QMCPack.tar.gz", None, 1), ("Miranda", "Miranda/SDRBENCH-Miranda-256x384x384.tar.gz", (256, 384, 384), 1),
       ("XGC", "XGC/xgc.3d.tar.gz", None, 1), ("Brown", "brown_synth/SDRBENCH-BROWN-33554433.tar.gz", (33554433,), 1)]
SDR_URL = "https://g-d0cd3f.fd635.8443.data.globus.org/raw-data/"


def sdr_one(ds, path, dims, every):
    p = fetch(SDR_URL + path, "sdr_" + ds + ".tgz")
    k = 0; seen = 0
    with tarfile.open(p, "r|gz") as tf:
        for m in tf:
            b = os.path.basename(m.name)
            e = b.rsplit(".", 1)[-1].lower()
            if not m.isfile() or b.startswith(".") or e not in ("f32", "d64", "f64", "dat", "dat2", "bin"):
                continue
            dt = "<f8" if e in ("d64", "f64") else "<f4"
            seen += 1
            if (seen - 1) % every or k >= 13:
                continue
            raw = tf.extractfile(m).read(); a = None
            if dims:
                for t in (dt, "<f8"):
                    if len(raw) == int(np.prod(dims)) * int(t[2]): a = np.frombuffer(raw, t).reshape(dims); break
            if a is None:
                a = np.frombuffer(raw[:len(raw) // int(dt[2]) * int(dt[2])], dt)
            print("SDR", ds, m.name, len(raw), a.dtype, a.shape, flush=True)
            emit("sdr", ds, b, cut(a)); k += 1
    os.remove(p)
    if not k: raise ValueError("no arrays in archive")


def sdr():
    return [("sdr:" + s[0], (lambda s=s: sdr_one(*s))) for s in SDR]


# ------------------------------------------------------------------ weather
ERA_V = ["2m_temperature", "mean_sea_level_pressure", "10m_u_component_of_wind", "total_precipitation", "total_cloud_cover", "surface_solar_radiation_downwards",
         "skin_temperature", "boundary_layer_height", "volumetric_soil_water_layer_1", "2m_dewpoint_temperature"]


def era_one(v):
    import zarr, fsspec, datetime
    z = zarr.open(fsspec.get_mapper("gs://gcp-public-data-arco-era5/ar/full_37-1h-0p25deg-chunk-1.zarr-v3", token="anon"), mode="r")
    for d in ("1987-03-11 06", "2019-10-23 18"):
        h = int((datetime.datetime.strptime(d, "%Y-%m-%d %H") - datetime.datetime(1900, 1, 1)).total_seconds() // 3600)
        t0 = int(z["time"][0]); a = np.asarray(z[v][h - t0])
        emit("weather", "ERA5", v + "_" + d[:4], cut(a.astype(np.float32)), grid="yes")


def grib_emit(ds, name, msg):
    import eccodes as ec
    h = ec.codes_new_from_message(msg)
    v = ec.codes_get_values(h)
    R, E, D, bits = (ec.codes_get(h, k) for k in ("referenceValue", "binaryScaleFactor", "decimalScaleFactor", "bitsPerValue"))
    pk = ec.codes_get(h, "packingType"); ni = ec.codes_get(h, "Ni")
    truth = None if bits == 0 else dict(step=2.0 ** E / 10.0 ** D, ref=R / 10.0 ** D, bits=bits, packing=pk)
    v = v.astype(np.float32).reshape(-1, ni)
    emit("weather", ds, name, cut(v), truth, "yes" if truth else "?")


def ecmwf():
    B = "https://storage.googleapis.com/ecmwf-open-data/20261220/00z/ifs/0p25/oper/20261220000000-24h-oper-fc"
    want = [("2t", None), ("msl", None), ("10u", None), ("tp", None), ("skt", None), ("z", "500"), ("t", "850"), ("q", "700"), ("u", "250"), ("r", "850")]
    idx = [json.loads(l) for l in get(B + ".index").splitlines() if l.strip()]
    for p, lev in want:
        e = [x for x in idx if x["param"] == p and x.get("levelist") == lev]
        if not e: print("ECMWF absent", p, lev); continue
        grib_emit("ECMWF-open", "%s_%s" % (p, lev or "sfc"), get(B + ".grib2", (e[0]["_offset"], e[0]["_offset"] + e[0]["_length"] - 1)))


def gfs():
    B = "https://noaa-gfs-bdp-pds.s3.amazonaws.com/gfs.20261220/00/atmos/gfs.t00z.pgrb2.0p25.f006"
    L = [l.split(":") for l in get(B + ".idx").decode().splitlines()]
    want = [("PRMSL", "mean sea level"), ("VIS", "surface"), ("GUST", "surface"), ("HGT", "500 mb"), ("TMP", "500 mb"), ("RH", "500 mb"), ("UGRD", "850 mb"), ("TMP", "surface"),
            ("SOILW", "0-0.1 m below ground"), ("TMP", "2 m above ground"), ("RH", "2 m above ground"), ("PRATE", "surface")]
    for v, lev in want:
        i = [k for k, l in enumerate(L) if l[3] == v and l[4] == lev][0]
        grib_emit("GFS", "%s_%s" % (v, lev), get(B, (int(L[i][1]), int(L[i + 1][1]) - 1)))


# ------------------------------------------------------------------ astronomy
def sao():
    d = bz2.decompress(get("http://sun.aei.polsl.pl/~sdeor/corpus/sao.bz2"))
    dt = np.dtype([("ra", "<f8"), ("dec", "<f8"), ("sp", "S2"), ("mag", "<i2"), ("pra", "<f4"), ("pdec", "<f4")])
    r = np.frombuffer(d[28:], dt)
    for c in ("ra", "dec", "pra", "pdec"): emit("astro", "sao", c, r[c].copy(), grid="yes")


def sdss():
    from astropy.io import fits
    b = bz2.decompress(get("https://dr17.sdss.org/sas/dr17/eboss/photoObj/frames/301/3918/3/frame-r-003918-3-0213.fits.bz2"))
    emit("astro", "SDSS-frame", "r", cut(fits.open(io.BytesIO(b))[0].data))


def gaia():
    import pandas as pd
    p = fetch("https://cdn.gea.esac.esa.int/Gaia/gdr3/gaia_source/GaiaSource_000000-003111.csv.gz", "gaia.csv.gz")
    c = ["ra", "dec", "parallax", "pmra", "pmdec", "phot_g_mean_mag", "bp_rp", "ra_error"]
    f = pd.read_csv(p, comment="#", usecols=c, na_values=["null"])
    for k in c: emit("astro", "Gaia-DR3", k, middle1(f[k].to_numpy(np.float64), ROWS))


# ------------------------------------------------------------------ sensors, finance, lidar, medical
def uci_power():
    import pandas as pd
    z = zipfile.ZipFile(io.BytesIO(get("https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip")))
    f = pd.read_csv(z.open(z.namelist()[0]), sep=";", na_values=["?"], low_memory=False)
    for k in f.columns[2:]: emit("sensors", "UCI-power", k, middle1(f[k].to_numpy(np.float64), ROWS), grid="yes")


def uci_air():
    import pandas as pd
    z = zipfile.ZipFile(io.BytesIO(get("https://archive.ics.uci.edu/static/public/360/air+quality.zip")))
    n = [x for x in z.namelist() if x.endswith(".csv")][0]
    f = pd.read_csv(z.open(n), sep=";", decimal=",").dropna(how="all").dropna(axis=1, how="all")
    for k in f.columns[2:]: emit("sensors", "UCI-air", k, f[k].to_numpy(np.float64), grid="yes")


def binance():
    for s in ("BTCUSDT", "ETHUSDT"):
        rows = []
        for m in ("2025-08", "2025-09", "2025-10", "2025-11"):
            z = zipfile.ZipFile(io.BytesIO(get("https://data.binance.vision/data/spot/monthly/klines/%s/1m/%s-1m-%s.zip" % (s, s, m))))
            rows += [l.split(",") for l in z.read(z.namelist()[0]).decode().splitlines() if l[:1].isdigit()]
        for c, k in ((1, "open"), (4, "close"), (5, "volume")):
            emit("finance", "Binance-" + s, k, np.array([float(r[c]) for r in rows]), grid="yes")


def lidar():
    import laspy
    p = fetch("https://s3.amazonaws.com/hobu-lidar/autzen-classified.copc.laz", "autzen.laz")
    l = laspy.read(p); h = l.header
    for i, k in enumerate("xyz"):
        a = np.asarray(getattr(l, k), np.float64)
        emit("lidar", "Autzen", k, middle1(a), dict(step=float(h.scales[i]), ref=float(h.offsets[i])), "yes")


def edf(url, ds, name, chans):
    b = open(fetch(url, name + ".edf"), "rb").read()
    ns = int(b[252:256]); nr = int(b[236:244]); H = 256
    def fld(off, w): return [b[H + off * ns + i * w:H + off * ns + (i + 1) * w].decode().strip() for i in range(ns)]
    lab = fld(0, 16); pmin = [float(x) for x in fld(104, 8)]; pmax = [float(x) for x in fld(112, 8)]; dmin = [int(x) for x in fld(120, 8)]; dmax = [int(x) for x in fld(128, 8)]
    spr = [int(x) for x in fld(216, 8)]; raw = np.frombuffer(b, "<i2", offset=256 * (ns + 1)); raw = raw[:nr * sum(spr)].reshape(-1, sum(spr)); o = np.cumsum([0] + spr)
    for c in chans:
        d = raw[:, o[c]:o[c + 1]].ravel().astype(np.float64); g = (pmax[c] - pmin[c]) / (dmax[c] - dmin[c])
        emit("medical", ds, lab[c] or "ch%d" % c, middle1((d - dmin[c]) * g + pmin[c]), dict(step=g, ref=pmin[c] - dmin[c] * g), "yes")


def medical_ecg():
    b = np.frombuffer(get("https://physionet.org/files/mitdb/1.0.0/100.dat"), np.uint8).reshape(-1, 3).astype(np.int32)
    s = b[:, 0] | ((b[:, 1] & 15) << 8); s = np.where(s > 2047, s - 4096, s)
    emit("medical", "MIT-BIH", "MLII", (s - 1024) / 200.0, dict(step=1 / 200.0, ref=-1024 / 200.0), "yes")
    d = np.frombuffer(get("https://physionet.org/files/ptb-xl/1.0.3/records500/00000/00001_hr.dat"), "<i2").reshape(-1, 12)
    emit("medical", "PTB-XL", "12lead", d / 1000.0, dict(step=1 / 1000.0, ref=0.0), "yes")


def bold():
    import nibabel as nib
    p = fetch("https://s3.amazonaws.com/openneuro.org/ds000001/sub-01/func/sub-01_task-balloonanalogrisktask_run-01_bold.nii.gz", "bold.nii.gz")
    a = nib.load(p).get_fdata(dtype=np.float32); emit("medical", "OpenNeuro-BOLD", "vol", cut(np.ascontiguousarray(np.moveaxis(a, -1, 0)[a.shape[-1] // 2].T)))


# ------------------------------------------------------------------ controls and near misses
def control():
    n = 1 << 18
    for seed in range(5):
        for dt in (np.float32, np.float64):
            r = np.random.default_rng(1000 + seed); t = np.dtype(dt).name
            emit("control", "normal", "%s_%d" % (t, seed), r.standard_normal(n).astype(dt), grid="none")
            emit("control", "uniform", "%s_%d" % (t, seed), (1 + 999 * r.random(n)).astype(dt), grid="none")
            emit("control", "lognormal", "%s_%d" % (t, seed), r.lognormal(0, 2, n).astype(dt), grid="none")
            emit("control", "random-walk", "%s_%d" % (t, seed), np.cumsum(r.standard_normal(n)).astype(dt), grid="none")
            emit("control", "sine-noise", "%s_%d" % (t, seed), (np.sin(np.arange(n) * 0.0137) * 100 + r.standard_normal(n)).astype(dt), grid="none")


def weights(repo, ds, k):
    p = fetch("https://huggingface.co/%s/resolve/main/model.safetensors" % repo, ds + ".st")
    with open(p, "rb") as f:
        n, = struct.unpack("<Q", f.read(8)); H = json.loads(f.read(n))
        t = sorted((x for x in H if x != "__metadata__" and H[x]["dtype"] == "F32"), key=lambda x: -np.prod(H[x]["shape"]))[:k]
        for x in t:
            a, b = H[x]["data_offsets"]; f.seek(8 + n + a); v = np.frombuffer(f.read(b - a), "<f4")
            emit("control", ds, x, middle1(v), grid="none")


def speech():
    import soundfile as sf, scipy.signal as ss
    p = fetch("https://www.openslr.org/resources/12/dev-clean.tar.gz", "dev.tgz"); k = 0; parts = []
    with tarfile.open(p, "r|gz") as tf:
        for m in tf:
            if m.name.endswith(".flac"):
                x, sr = sf.read(io.BytesIO(tf.extractfile(m).read()), dtype="float32"); parts.append(ss.resample_poly(x, 441, 320).astype(np.float32)); k += 1
                if k == 6: break
    emit("control", "speech-resampled", "6utt", middle1(np.concatenate(parts)), grid="none")


def near():
    n = 1 << 18; r = np.random.default_rng(77)
    emit("near", "log-of-integers", "f64", np.log(r.integers(1, 5000, n).astype(np.float64)), grid="none")
    emit("near", "sqrt-of-integers", "f64", np.sqrt(r.integers(1, 5000, n).astype(np.float64)), grid="none")
    k = r.integers(0, 4000, n)
    emit("near", "two-grids", "f64", np.where(np.arange(n) % 2, k * 0.0123456789, k * 0.0271828183), grid="none")
    emit("near", "grid-plus-noise", "f64", (k + r.uniform(-0.3, 0.3, n)) * 0.01734, grid="none")


GROUPS = {"fcb": fcb, "sdr": sdr, "era5": lambda: [("era5:" + v, (lambda v=v: era_one(v))) for v in ERA_V], "ecmwf": lambda: [("ecmwf", ecmwf)], "gfs": lambda: [("gfs", gfs)],
          "astro": lambda: [("sao", sao), ("sdss", sdss), ("gaia", gaia)], "sensors": lambda: [("uci-power", uci_power), ("uci-air", uci_air)], "finance": lambda: [("binance", binance)],
          "lidar": lambda: [("lidar", lidar)], "medical": lambda: [("ecg", medical_ecg), ("bold", bold),
              ("sleep", lambda: edf("https://physionet.org/files/sleep-edfx/1.0.0/sleep-cassette/SC4001E0-PSG.edf", "Sleep-EDF", "sleep", (0, 1, 2))),
              ("chb", lambda: edf("https://physionet.org/files/chbmit/1.0.0/chb01/chb01_01.edf", "CHB-MIT", "chb", (0, 1, 2)))],
          "control": lambda: [("synthetic", control), ("gpt2", lambda: weights("openai-community/gpt2", "GPT2-weights", 5)), ("resnet", lambda: weights("timm/resnet50.a1_in1k", "ResNet50-weights", 5)), ("speech", speech)],
          "near": lambda: [("near", near)]}


def run(job):
    name, f = job
    try:
        f(); return name, None
    except Exception as e:
        with open(os.path.join(OUT, "missing.jsonl"), "a") as g:
            g.write(json.dumps(dict(source=name, error="%s: %s" % (type(e).__name__, str(e)[:300]))) + "\n")
        print("MISSING", name, type(e).__name__, str(e)[:200], flush=True)
        if os.environ.get("TRACE"): traceback.print_exc()
        return name, e


if __name__ == "__main__":
    os.makedirs(TMP, exist_ok=True)
    jobs = []
    for g in sys.argv[2:] or list(GROUPS):         # "fcb:1:4" = every 4th source of the group, from number 1
        g, i, k = (g.split(":") + ["0", "1"])[:3] if ":" in g else (g, "0", "1")
        jobs += GROUPS[g]()[int(i)::int(k)]
    with ThreadPoolExecutor(4) as ex:
        r = list(ex.map(run, jobs))
    print("DATASETS DONE: %d sources, %d missing" % (len(r), sum(e is not None for _, e in r)))
