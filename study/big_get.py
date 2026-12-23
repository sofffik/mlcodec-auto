"""large public tables from many domains -> /content/big/NAME.parquet: every numeric column, all rows up to 2 million"""
import urllib.request, urllib.parse, os, io, gzip, sys, json, zipfile, time
import numpy as np, pandas as pd
os.makedirs("/content/big", exist_ok=True)
def op(u, t=120): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=t)
def get(u, n=None):
    r = op(u); return r.read(n) if n else r.read()
def save(name, d):
    d.columns = [str(c).strip() for c in d.columns]; k = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c]) and d[c].dtype != bool and d[c].notna().mean() > .05 and d[c].nunique() > 2]
    d = d[k].iloc[:2_000_000].reset_index(drop=True); d.to_parquet("/content/big/%s.parquet" % name); print("OK", name, d.shape, k, flush=True)
def gz(u, rows, **k): return pd.read_csv(gzip.GzipFile(fileobj=op(u)), nrows=rows, **k)
def zipcsv(u, pick, **k):
    z = zipfile.ZipFile(io.BytesIO(get(u))); n = [x for x in z.namelist() if pick in x and "__MACOSX" not in x]; return pd.concat([pd.read_csv(z.open(x), **k) for x in n], ignore_index=True)
def omni():
    c = "year doy hour bartels imf_id sw_id n_imf n_sw B_mag B_vec B_lat B_lon Bx By_gse Bz_gse By_gsm Bz_gsm s_B s_Bv s_Bx s_By s_Bz Tp Np V V_lon V_lat alpha_ratio pressure s_T s_N s_V s_phi s_theta s_ratio E_field beta mach_A Kp R Dst AE pf1 pf2 pf4 pf10 pf30 pf60 flag ap f107 PC AL AU mach_ms lyman QI".split()
    d = pd.read_csv(io.BytesIO(get("https://spdf.gsfc.nasa.gov/pub/data/omni/low_res_omni/omni2_all_years.dat")), sep=r"\s+", header=None); d.columns = c[:d.shape[1]] + ["x%d" % i for i in range(d.shape[1] - len(c))]
    for q in d.columns[4:]:                              # the file marks a hole by a number made of nines only, larger than any other
        m = d[q].max(); s = ("%g" % m).replace(".", "")
        if set(s) <= {"9", "0"} and "9" in s: d.loc[d[q] == m, q] = np.nan
    save("omni-solar-wind", d)
def gaia(): save("gaia-dr3-stars", gz("http://cdn.gea.esac.esa.int/Gaia/gdr3/gaia_source/GaiaSource_000000-003111.csv.gz", 400000, comment="#", na_values=["null"], low_memory=False))
def asteroids():
    f = "a,e,q,ad,per,per_y,n,i,om,w,ma,tp,moid,moid_ld,H,data_arc,n_obs_used,t_jup"; r = json.loads(get("https://ssd-api.jpl.nasa.gov/sbdb_query.api?fields=%s&sb-kind=a&limit=400000" % f)); save("jpl-asteroids", pd.DataFrame(r["data"], columns=r["fields"]).apply(pd.to_numeric, errors="coerce"))
def satcat(): save("satellites", pd.read_csv(io.BytesIO(get("https://celestrak.org/pub/satcat.csv"))))
def gwas(): save("ukb-height-gwas", gz("https://broad-ukb-sumstats-us-east-1.s3.amazonaws.com/round2/additive-tsvs/50_irnt.gwas.imputed_v3.both_sexes.tsv.bgz", 2_000_000, sep="\t"))
def chembl():
    R = []
    for i in range(0, 30000, 1000):
        try: r = json.loads(get("https://www.ebi.ac.uk/chembl/api/data/activity.json?limit=1000&offset=%d&pchembl_value__isnull=false&standard_type=IC50&standard_relation==" % (i * 7)))
        except Exception as e: print("  chembl", i, e); continue
        for a in r["activities"]:
            l = a.get("ligand_efficiency") or {}; R.append(dict(value_nM=a["standard_value"], pchembl=a["pchembl_value"], bei=l.get("bei"), le=l.get("le"), lle=l.get("lle"), sei=l.get("sei"), year=a["document_year"], doc=a["activity_id"]))
    save("chembl-ic50", pd.DataFrame(R).apply(pd.to_numeric, errors="coerce"))
def covid(): save("owid-covid", pd.read_csv(io.BytesIO(get("https://catalog.ourworldindata.org/garden/covid/latest/compact/compact.csv")), low_memory=False))
def co2(): save("owid-co2", pd.read_csv(io.BytesIO(get("https://raw.githubusercontent.com/owid/co2-data/master/owid-co2-data.csv"))))
def steel(): save("steel-plant-power", zipcsv("https://archive.ics.uci.edu/static/public/851/steel+industry+energy+consumption.zip", ".csv"))
def motion(): save("phone-motion", zipcsv("https://raw.githubusercontent.com/mmalekzadeh/motion-sense/master/data/A_DeviceMotion_data.zip", ".csv").drop(columns=["Unnamed: 0"], errors="ignore"))
def sdss():
    q = "SELECT TOP 100000 ra,dec,u,g,r,i,z,err_u,err_g,err_r,modelFlux_r,modelFluxIvar_r,psfMag_r,psfMagErr_r,extinction_r,dered_r,cx,cy,cz,b,l,petroR50_r,petroR90_r FROM PhotoObj WHERE clean=1"
    save("sdss-galaxies", pd.read_csv(io.BytesIO(get("https://skyserver.sdss.org/dr16/SkyServerWS/SearchTools/SqlSearch?format=csv&cmd=" + urllib.parse.quote(q))), comment="#"))
def calcofi(): 
    z = zipfile.ZipFile(io.BytesIO(get("https://calcofi.org/downloads/database/CalCOFI_Database_194903-202001_csv_22September2021.zip"))); n = [x for x in z.namelist() if "Bottle" in x][0]; save("calcofi-ocean", pd.read_csv(z.open(n), encoding="latin1", low_memory=False))
def quakes():
    D = [pd.read_csv(io.BytesIO(get("https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime=%d-01-01&endtime=%d-01-01&minmagnitude=4.5" % (y, y + 1)))) for y in range(2014, 2022)]; save("usgs-quakes-big", pd.concat(D, ignore_index=True))
def turbine(): save("wind-turbine", zipcsv("https://archive.ics.uci.edu/static/public/551/gas+turbine+co+and+nox+emission+data+set.zip", ".csv"))
def pulsar(): save("htru2-pulsars", zipcsv("https://archive.ics.uci.edu/static/public/372/htru2.zip", ".csv", header=None))
def tcga(): save("breast-cells", pd.read_csv(io.BytesIO(get("https://archive.ics.uci.edu/ml/machine-learning-databases/breast-cancer-wisconsin/wdbc.data")), header=None))
def beans(): 
    z = zipfile.ZipFile(io.BytesIO(get("https://archive.ics.uci.edu/static/public/602/dry+bean+dataset.zip"))); n = [x for x in z.namelist() if x.endswith(".xlsx")][0]; save("dry-beans", pd.read_excel(z.open(n)))
def qm9(): save("qm9-full", pd.read_csv(io.BytesIO(get("https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/qm9.csv"))))
def assembly():
    d = pd.read_csv(io.BytesIO(get("https://ftp.ncbi.nlm.nih.gov/genomes/GENOME_REPORTS/eukaryotes.txt")), sep="\t", low_memory=False, na_values=["-"]); save("ncbi-genomes", d)
def psr(): 
    t = get("https://www.atnf.csiro.au/research/pulsar/psrcat/proc_form.php?version=2.1.1&P0=P0&P1=P1&F0=F0&F1=F1&DM=DM&Dist=Dist&Age=Age&BSurf=BSurf&Edot=Edot&startUserDefined=true&sort_attr=jname&sort_order=asc&condition=&ephemeris=short&submit_ephemeris=&coords_unit=raj%2Fdecj&radius=&coords_1=&coords_2=&style=Short+csv+without+errors&no_value=*&table_bottom.x=1").decode("latin1"); t = t[t.index("<pre>") + 5: t.index("</pre>")]; save("atnf-pulsars", pd.read_csv(io.StringIO(t.strip()), sep=";", na_values=["*"], skiprows=[1]).apply(pd.to_numeric, errors="coerce"))
J = {k: v for k, v in globals().items() if callable(v) and k in "omni gaia asteroids satcat gwas chembl covid co2 steel motion sdss calcofi quakes turbine pulsar tcga beans qm9 assembly psr".split()}
from concurrent.futures import ThreadPoolExecutor
def run(k):
    t = time.time()
    try: J[k](); print("  ", k, "%.0f s" % (time.time() - t), flush=True)
    except Exception as e: print("FAIL", k, type(e).__name__, str(e)[:200], flush=True)
list(ThreadPoolExecutor(5).map(run, sys.argv[1:] or J)); print("BIG DONE")
