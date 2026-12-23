"""14 public tables no program of ours has seen -> /content/unseen3/NAME.parquet. Prints names, row counts and column names only (the test stays blind)."""
import urllib.request, urllib.parse, os, io, gzip, sys, json, time, zipfile
import numpy as np, pandas as pd
os.makedirs("/content/unseen3", exist_ok=True)
def op(u, t=60): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=t)
def get(u): return op(u).read()
def num(s): return pd.to_numeric(s, errors="coerce").astype(float)
def save(name, d):
    d.columns = [str(c).strip() for c in d.columns]
    d = d.apply(num).replace([np.inf, -np.inf], np.nan)
    d = d[[c for c in d.columns if d[c].notna().any() and d[c].nunique() > 1]].iloc[:300_000, :60].reset_index(drop=True)
    d.to_parquet("/content/unseen3/%s.parquet" % name); print("OK", name, len(d), "x", d.shape[1], list(d.columns), flush=True)
def zipped(u, pick):
    z = zipfile.ZipFile(io.BytesIO(get(u))); return io.BytesIO(z.read([n for n in z.namelist() if pick in n][0]))

# docs: https://cdsarc.cds.unistra.fr/viz-bin/cat/J/other/A+ARv/18.67  (Torres, Andersen & Gimenez 2010, table1: eclipsing binaries)
def torres_binaries():
    q = "/viz-bin/asu-tsv?-source=J/other/A%2BARv/18.67/table1&-out.all&-out.max=unlimited"
    t = get("https://vizier.cfa.harvard.edu" + q).decode("utf-8", "replace")
    x = [l for l in t.splitlines() if l.strip() and not l.startswith("#")]
    d = pd.DataFrame([l.split("\t") for l in x[3:]], columns=x[0].split("\t"))  # x[1] units, x[2] dashes
    save("torres-binaries", d.apply(lambda s: s.str.strip())[["Per", "Mass", "e_Mass", "Rad", "e_Rad", "Teff", "e_Teff", "logg", "e_logg", "logL", "e_logL", "VMAG", "e_VMAG"]])

# docs: https://ssd-api.jpl.nasa.gov/doc/fireball.html
def fireballs():
    r = json.loads(get("https://ssd-api.jpl.nasa.gov/fireball.api?vel-comp=true"))
    save("jpl-fireballs", pd.DataFrame(r["data"], columns=r["fields"]).drop(columns=["date", "lat-dir", "lon-dir"]))

# docs: https://gml.noaa.gov/aftp/data/radiation/surfrad/Bondville_IL/README
def surfrad():
    v = "dw_solar uw_solar direct_n diffuse dw_ir dw_casetemp dw_dometemp uw_ir uw_casetemp uw_dometemp uvb par netsolar netir totalnet temp rh windspd winddir pressure".split()
    c = "year jday month day hour min dt zen".split() + [x for k in v for x in (k, "qc_" + k)]
    def one(day):
        b = get("https://gml.noaa.gov/aftp/data/radiation/surfrad/Bondville_IL/2023/bon23%03d.dat" % day)
        return pd.read_csv(io.BytesIO(b), sep=r"\s+", skiprows=2, header=None, names=c)
    d = pd.concat([one(x) for x in range(5, 365, 12)], ignore_index=True)
    save("surfrad-radiation", d[[x for x in c if not x.startswith("qc_")]].replace(-9999.9, np.nan))

# docs: https://archive.ics.uci.edu/dataset/235
def household_power():
    f = zipped("https://archive.ics.uci.edu/static/public/235/individual+household+electric+power+consumption.zip", ".txt")
    save("household-power", pd.read_csv(f, sep=";", na_values=["?"], nrows=300_000, low_memory=False).drop(columns=["Date", "Time"]))

# docs: https://archive.ics.uci.edu/dataset/242/energy+efficiency
def energy_efficiency():
    save("building-energy", pd.read_excel(zipped("https://archive.ics.uci.edu/static/public/242/energy+efficiency.zip", ".xlsx")))

# docs: https://archive.ics.uci.edu/dataset/471
def grid_stability():
    f = zipped("https://archive.ics.uci.edu/static/public/471/electrical+grid+stability+simulated+data.zip", ".csv")
    save("grid-stability", pd.read_csv(f).drop(columns=["stabf"]))

# docs: https://life.bsc.es/pid/skempi2/info/faq_and_help
def skempi():
    d = pd.read_csv(io.BytesIO(get("https://life.bsc.es/pid/skempi2/database/download/skempi_v2.csv")), sep=";", low_memory=False)
    d["Temperature"] = d["Temperature"].astype(str).str.extract(r"(\d+(?:\.\d+)?)", expand=False)
    k = [c for c in d.columns if c.startswith(("Affinity_", "kon_", "koff_", "dH_", "dS_")) and (c.startswith(("dH_", "dS_")) or c.endswith("_parsed"))]
    save("skempi-binding", d[k + ["Temperature"]])

# docs: https://finngen.gitbook.io/documentation/data-description
def finngen():
    with op("https://storage.googleapis.com/finngen-public-data-r10/summary_stats/finngen_R10_T2D.gz") as r:
        d = pd.read_csv(gzip.GzipFile(fileobj=r), sep="\t", nrows=300_000)
    save("finngen-t2d-gwas", d.drop(columns=["ref", "alt", "rsids", "nearest_genes"]))

def xpt(n): return pd.read_sas(io.BytesIO(get("https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/%s.xpt" % n)), format="xport")
# docs: https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/ALB_CR_J.htm
def nhanes_urine(): save("nhanes-albumin-creatinine", xpt("ALB_CR_J").drop(columns=["SEQN"]).round(6))
# docs: https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/TCHOL_J.htm (and HDL_J, GLU_J, INS_J, VID_J)
def nhanes_si():
    d = None
    for n in ("TCHOL_J", "HDL_J", "GLU_J", "INS_J", "VID_J"):
        x = xpt(n); d = x if d is None else d.merge(x, on="SEQN", how="outer", suffixes=("", "_" + n))
    save("nhanes-si-units", d.drop(columns=["SEQN"]).round(6))

# docs: https://webbook.nist.gov/chemistry/fluid/
def nist_fluids():
    out = []
    for cas, lo, hi in (("C7732185", 280, 900), ("C7727379", 80, 600), ("C124389", 220, 700), ("C74828", 100, 600)):
        for p in (0.1, 1, 5, 20):
            q = dict(Action="Data", Wide="on", ID=cas, Type="IsoBar", Digits=12, P=p, THigh=hi, TLow=lo, TInc=2, RefState="DEF", TUnit="K", PUnit="MPa", DUnit="mol/l", HUnit="kJ/mol", WUnit="m/s", VisUnit="uPa*s", STUnit="N/m")
            out.append(pd.read_csv(io.BytesIO(get("https://webbook.nist.gov/cgi/fluid.cgi?" + urllib.parse.urlencode(q))), sep="\t"))
    save("nist-fluids", pd.concat(out, ignore_index=True).drop(columns=["Phase"]))

# docs: https://github.com/owid/energy-data/blob/master/owid-energy-codebook.csv
def owid_energy():
    d = pd.read_csv(io.BytesIO(get("https://raw.githubusercontent.com/owid/energy-data/master/owid-energy-data.csv")), low_memory=False)
    k = ("population gdp primary_energy_consumption energy_per_capita energy_per_gdp fossil_fuel_consumption coal_consumption oil_consumption gas_consumption "
         "low_carbon_consumption nuclear_consumption renewables_consumption hydro_consumption solar_consumption wind_consumption biofuel_consumption other_renewable_consumption "
         "fossil_share_energy coal_share_energy renewables_share_energy low_carbon_share_energy fossil_energy_per_capita coal_cons_per_capita "
         "electricity_generation electricity_demand net_elec_imports net_elec_imports_share_demand fossil_electricity coal_electricity gas_electricity oil_electricity "
         "low_carbon_electricity nuclear_electricity renewables_electricity hydro_electricity solar_electricity wind_electricity other_renewable_electricity "
         "fossil_share_elec coal_share_elec gas_share_elec renewables_share_elec low_carbon_share_elec nuclear_share_elec hydro_share_elec "
         "per_capita_electricity fossil_elec_per_capita renewables_elec_per_capita greenhouse_gas_emissions carbon_intensity_elec electricity_demand_per_capita").split()
    save("owid-energy", d[[c for c in k if c in d.columns]])

# docs: https://statsapi.mlb.com (season statistics; glossary at mlb.com/glossary)
def mlb(group):
    R = []
    for y in range(2015, 2025):
        r = json.loads(get("https://statsapi.mlb.com/api/v1/stats?stats=season&group=%s&season=%d&playerPool=all&limit=3000&sportIds=1" % (group, y)))
        R += [s["stat"] for s in r["stats"][0]["splits"]]
    d = pd.DataFrame(R)
    if group == "pitching":   # 60 columns at most: the ones with a definition first
        first = "era inningsPitched outs earnedRuns whip hits baseOnBalls strikeOuts homeRuns runs wins losses winPercentage strikes numberOfPitches strikePercentage pitchesPerInning strikeoutWalkRatio strikeoutsPer9Inn walksPer9Inn hitsPer9Inn runsScoredPer9 homeRunsPer9".split()
        d = d[[c for c in first if c in d] + [c for c in d if c not in first]]
    save("mlb-" + group, d)

J = dict(torres=torres_binaries, fireballs=fireballs, surfrad=surfrad, power=household_power, building=energy_efficiency, grid=grid_stability, skempi=skempi, finngen=finngen,
         urine=nhanes_urine, si=nhanes_si, fluids=nist_fluids, energy=owid_energy, hitting=lambda: mlb("hitting"), pitching=lambda: mlb("pitching"))
from concurrent.futures import ThreadPoolExecutor
def run(k):
    t = time.time()
    try: J[k](); print("  ", k, "%.0f s" % (time.time() - t), flush=True)
    except Exception as e: print("FAIL", k, type(e).__name__, str(e)[:200], flush=True)
list(ThreadPoolExecutor(6).map(run, sys.argv[1:] or J)); print("UNSEEN3 DONE")
