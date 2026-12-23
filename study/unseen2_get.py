"""public tables from many domains -> /content/unseen/NAME.parquet: every numeric column, all rows up to 2 million"""
import urllib.request, urllib.parse, os, io, gzip, sys, json, time
import numpy as np, pandas as pd
os.makedirs("/content/unseen", exist_ok=True)
def op(u, t=300): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=t)
def get(u, n=None):
    r = op(u); return r.read(n) if n else r.read()
def save(name, d):
    d.columns = [str(c).strip() for c in d.columns]; k = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c]) and d[c].dtype != bool and d[c].notna().mean() > .05 and d[c].nunique() > 2]
    d = d[k].iloc[:2_000_000].reset_index(drop=True); d.to_parquet("/content/unseen/%s.parquet" % name); print("OK", name, d.shape, k, flush=True)
def gz(u, rows, **k): return pd.read_csv(gzip.GzipFile(fileobj=op(u)), nrows=rows, **k)
def first(urls, ok, tries=4):
    """first answer that passes ok(), going through the mirrors a few times"""
    for i in range(tries):
        for u in urls:
            try:
                b = get(u)
                if ok(b): return b
            except Exception as e: print("retry", u, type(e).__name__, flush=True)
        time.sleep(15 * (i + 1))
    raise RuntimeError("no usable answer from " + urls[0])

# docs: http://opendata.cern.ch/record/328
def atlas_higgs():
    save("atlas-higgs", gz("http://opendata.cern.ch/record/328/files/atlas-higgs-challenge-2014-v2.csv.gz", 800_000).replace(-999.0, np.nan))

# docs: https://physics.nist.gov/PhysRefData/ASD/Html/lineshelp.html
def nist_lines():
    q = {"spectra": "Fe I", "output_type": 0, "low_w": "", "upp_w": "", "unit": 1, "submit": "Retrieve Data", "de": 0, "format": 3, "line_out": 0, "en_unit": 0, "output": 0,
         "bibrefs": 1, "page_size": 15, "show_obs_wl": 1, "show_calc_wl": 1, "unc_out": 1, "order_out": 0, "show_av": 3, "tsb_value": 0, "A_out": 0, "f_out": "on", "S_out": "on",
         "loggf_out": "on", "intens_out": "on", "allowed_out": 1, "forbid_out": 1, "conf_out": "on", "term_out": "on", "enrg_out": "on", "J_out": "on", "g_out": "on",
         "remove_js": "on", "I_scale_type": 1}
    b = get("https://physics.nist.gov/cgi-bin/ASD/lines1.pl?" + urllib.parse.urlencode(q))
    if not b.startswith(b"obs_wl"): raise RuntimeError("NIST ASD did not return a table")
    d = pd.read_csv(io.BytesIO(b), sep="\t", dtype=str, quoting=3, index_col=False)
    d = d.apply(lambda s: s.str.strip().str.strip('="'))
    for c in d.columns:
        if c not in ("Acc", "conf_i", "term_i", "J_i", "conf_k", "term_k", "J_k", "Type", "tp_ref", "line_ref"):
            d[c] = pd.to_numeric(d[c].str.extract(r"(-?\d+(?:\.\d*)?(?:[eE][+-]?\d+)?)", expand=False), errors="coerce")
    save("nist-lines", d.dropna(subset=["obs_wl_vac(nm)", "ritz_wl_vac(nm)"], how="all"))

# docs: https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DXX_J.htm
def nhanes_dxa():
    save("nhanes-dxa", pd.read_sas(io.BytesIO(get("https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DXX_J.xpt")), format="xport"))

# docs: https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DR1TOT_J.htm
def nhanes_diet():
    save("nhanes-diet", pd.read_sas(io.BytesIO(get("https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/DR1TOT_J.xpt")), format="xport"))

# docs: https://github.com/deweylab/RSEM (files from https://github.com/mikelove/tximportData)
def rnaseq_quant():
    u = "https://raw.githubusercontent.com/mikelove/tximportData/HEAD/inst/extdata/rsem/%s/%s.genes.results.gz"
    save("rnaseq-quant", pd.concat([gz(u % (s, s), None, sep="\t") for s in ("ERR188021", "ERR188088")], ignore_index=True))

# docs: https://github.com/PantheonPlusSH0ES/DataRelease
def pantheon_sn():
    u = "https://raw.githubusercontent.com/PantheonPlusSH0ES/DataRelease/main/Pantheon%2B_Data/4_DISTANCES_AND_COVAR/Pantheon%2BSH0ES.dat"
    save("pantheon-sn", pd.read_csv(io.BytesIO(get(u)), sep=r"\s+"))

# docs: https://cvg.cit.tum.de/data/datasets/rgbd-dataset/file_formats
def tum_robot_pose():
    c = ["timestamp", "tx", "ty", "tz", "qx", "qy", "qz", "qw"]
    u = "https://cvg.cit.tum.de/rgbd/dataset/%s-groundtruth.txt"
    s = ["freiburg1/rgbd_dataset_freiburg1_xyz", "freiburg2/rgbd_dataset_freiburg2_desk", "freiburg3/rgbd_dataset_freiburg3_long_office_household"]
    save("tum-robot-pose", pd.concat([pd.read_csv(io.BytesIO(get(u % x)), sep=r"\s+", comment="#", header=None, names=c) for x in s], ignore_index=True))

# docs: https://geomag.usgs.gov/ws/docs/
def geomagnetic_field():
    out = []
    for station in ("TUC", "FRD", "CMO"):
        cols = {}
        for elements in ("X,Y,Z,F", "H,D"):
            u = "https://geomag.usgs.gov/ws/data/?" + urllib.parse.urlencode({"id": station, "starttime": "2023-03-01T00:00:00Z", "endtime": "2023-03-15T00:00:00Z",
                "elements": elements, "format": "json", "sampling_period": 60, "type": "variation"})
            r = json.loads(get(u))
            for v in r["values"]: cols[v["id"]] = pd.Series(v["values"], index=r["times"], dtype=float)
        out.append(pd.DataFrame(cols))
    save("geomagnetic-field", pd.concat(out, ignore_index=True))

# docs: https://exoplanetarchive.ipac.caltech.edu/docs/API_TOI_columns.html
def tess_toi():
    u = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?" + urllib.parse.urlencode({"query": "select * from toi", "format": "csv"})
    save("tess-toi", pd.read_csv(io.BytesIO(get(u)), low_memory=False))

# docs: http://astroweb.cwru.edu/SPARC/
def sparc_galaxies():
    b = first(["https://astroweb.case.edu/SPARC/MassModels_Lelli2016c.mrt", "http://astroweb.cwru.edu/SPARC/MassModels_Lelli2016c.mrt"], lambda b: b.startswith(b"Title"))
    lines = b.decode("utf-8", "replace").splitlines()
    start = max(i for i, x in enumerate(lines) if x.startswith("-----")) + 1
    c = ["ID", "D", "R", "Vobs", "e_Vobs", "Vgas", "Vdisk", "Vbul", "SBdisk", "SBbul"]
    save("sparc-galaxies", pd.read_csv(io.StringIO("\n".join(lines[start:])), sep=r"\s+", header=None, names=c))

# docs: https://cdsarc.cds.unistra.fr/viz-bin/cat/VII/202
def globular_clusters():
    q = "/viz-bin/asu-tsv?-source=VII/202/catalog&-out.all&-out.add=_RAJ2000,_DEJ2000&-out.max=unlimited"
    b = first(["https://vizier.cds.unistra.fr" + q, "https://vizier.cfa.harvard.edu" + q], lambda b: b"\n_RAJ2000\t" in b)
    x = [l for l in b.decode("utf-8", "replace").splitlines() if l.strip() and not l.startswith("#")]
    d = pd.DataFrame([l.split("\t") for l in x[3:]], columns=x[0].split("\t"))  # x[1] units, x[2] dashes
    for c in d.columns:
        n = pd.to_numeric(d[c].str.strip().replace("", np.nan), errors="coerce")
        if n.notna().sum() >= .5 * d[c].str.strip().ne("").sum(): d[c] = n
    save("globular-clusters", d)

# docs: https://www.swpc.noaa.gov/products/real-time-solar-wind
def satellite_magnetometer():
    d = pd.DataFrame(json.loads(get("https://services.swpc.noaa.gov/json/rtsw/rtsw_mag_1m.json")))
    for c in d.columns:
        if c not in ("time_tag", "active", "source"): d[c] = pd.to_numeric(d[c], errors="coerce")
    save("satellite-magnetometer", d)

J = {f.__name__: f for f in (atlas_higgs, nist_lines, nhanes_dxa, nhanes_diet, rnaseq_quant, pantheon_sn, tum_robot_pose, geomagnetic_field, tess_toi, sparc_galaxies, globular_clusters, satellite_magnetometer)}
from concurrent.futures import ThreadPoolExecutor
def run(k):
    t = time.time()
    try: J[k](); print("  ", k, "%.0f s" % (time.time() - t), flush=True)
    except Exception as e: print("FAIL", k, type(e).__name__, str(e)[:200], flush=True)
list(ThreadPoolExecutor(5).map(run, sys.argv[1:] or J)); print("UNSEEN DONE")
