"""science tables -> /content/sci/NAME.csv (numbers only, at most 60000 rows)"""
import urllib.request, os, io, gzip, sys, json, traceback, zipfile
import numpy as np, pandas as pd
os.makedirs("/content/sci", exist_ok=True)
def get(u, n=None):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=60); return r.read(n) if n else r.read()
def save(name, d):
    d = d.copy(); d.columns = [str(c) for c in d.columns]; keep = [c for c in d.columns if pd.api.types.is_numeric_dtype(d[c]) and d[c].dtype != bool and d[c].notna().mean() > .2 and d[c].nunique() > 2]
    d = d[keep]; d = d.sample(60000, random_state=1).sort_index() if len(d) > 60000 else d; d.to_csv("/content/sci/%s.csv" % name, index=False); print("OK", name, d.shape, list(d.columns)[:40], flush=True)
def xpt(name): 
    for y in ("2017/DataFiles",):
        return pd.read_sas(io.BytesIO(get("https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/%s/%s.xpt" % (y, name))), format="xport").drop(columns=["SEQN"])
def nhanes(name, f): save(name, xpt(f).round(6))
def gnomad():
    b = gzip.decompress(get("https://storage.googleapis.com/gcp-public-data--gnomad/release/2.1.1/constraint/gnomad.v2.1.1.lof_metrics.by_gene.txt.bgz")); d = pd.read_csv(io.BytesIO(b), sep="\t")
    save("gnomad-genes", d[["obs_mis", "exp_mis", "oe_mis", "mu_mis", "possible_mis", "obs_syn", "exp_syn", "oe_syn", "obs_lof", "exp_lof", "oe_lof", "mis_z", "syn_z", "lof_z", "cds_length", "gene_length", "start_position", "end_position"]])
def hyg():
    for u in ("https://raw.githubusercontent.com/astronexus/HYG-Database/main/hyg/CURRENT/hygdata_v41.csv", "https://raw.githubusercontent.com/astronexus/HYG-Database/main/hyg/v3/hyg_v37.csv", "https://raw.githubusercontent.com/astronexus/HYG-Database/master/hygdata_v3.csv"):
        try: d = pd.read_csv(io.BytesIO(get(u)), low_memory=False); break
        except Exception as e: print("  hyg", e)
    d = d[d.dist < 99999]; save("hyg-stars", d[["ra", "dec", "dist", "pmra", "pmdec", "mag", "absmag", "ci", "x", "y", "z", "vx", "vy", "vz", "rarad", "decrad", "lum"]])
def exo():
    q = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync?format=csv&query=select+pl_orbper,pl_orbsmax,pl_rade,pl_radj,pl_bmasse,pl_bmassj,pl_dens,pl_insol,pl_eqt,st_teff,st_rad,st_mass,st_logg,st_lum,st_dens,sy_dist,sy_plx+from+pscomppars"
    save("exoplanets", pd.read_csv(io.BytesIO(get(q))))
def ame():
    t = get("https://www-nds.iaea.org/amdc/ame2020/mass_1.mas20.txt").decode("latin1").splitlines(); R = []
    for l in t[36:]:
        def f(a, b):
            try: return float(l[a:b].replace("#", "").replace(" ", ""))
            except ValueError: return np.nan
        if "#" in l[28:56]: continue
        R.append(dict(NZ=f(1, 4), N=f(4, 9), Z=f(9, 14), A=f(14, 19), mass_excess=f(28, 42), binding_per_A=f(54, 67), beta_energy=f(81, 94), mass_u=f(106, 109) + 1e-6 * f(110, 123)))
    save("ame2020-nuclei", pd.DataFrame(R))
def delaney(): save("esol-molecules", pd.read_csv(io.BytesIO(get("https://deepchemdata.s3-us-west-1.amazonaws.com/datasets/delaney-processed.csv"))))
def rcsb():
    ids = json.loads(get("https://data.rcsb.org/rest/v1/holdings/current/entry_ids"))[::60][:3600]; R = []
    for i in range(0, len(ids), 300):
        q = "{entries(entry_ids:%s){exptl_crystal{density_Matthews density_percent_sol} cell{length_a length_b length_c angle_beta volume} rcsb_entry_info{molecular_weight deposited_atom_count resolution_combined} refine{ls_R_factor_R_free ls_R_factor_R_work}}}" % json.dumps(ids[i:i + 300])
        r = json.loads(urllib.request.urlopen(urllib.request.Request("https://data.rcsb.org/graphql", data=json.dumps(dict(query=q)).encode(), headers={"Content-Type": "application/json"}), timeout=60).read())
        for e in r["data"]["entries"]:
            c = (e["exptl_crystal"] or [{}])[0] or {}; l = e["cell"] or {}; f = (e["refine"] or [{}])[0] or {}; m = e["rcsb_entry_info"]
            if c.get("density_Matthews"): R.append(dict(matthews=c["density_Matthews"], solvent_percent=c["density_percent_sol"], a=l.get("length_a"), b=l.get("length_b"), c=l.get("length_c"), weight=m["molecular_weight"], atoms=m["deposited_atom_count"], r_free=f.get("ls_R_factor_R_free"), r_work=f.get("ls_R_factor_R_work")))
    save("pdb-crystals", pd.DataFrame(R))
def gwas():
    r = gzip.GzipFile(fileobj=urllib.request.urlopen(urllib.request.Request("https://portals.broadinstitute.org/collaboration/giant/images/0/01/GIANT_HEIGHT_Wood_et_al_2014_publicrelease_HapMapCeuFreq.txt.gz", headers={"User-Agent": "Mozilla/5.0"}), timeout=60)); d = pd.read_csv(io.BytesIO(r.read(12_000_000)), sep="\t", on_bad_lines="skip"); save("giant-height", d.iloc[:-1])
def iris(): save("iris", pd.read_csv(io.BytesIO(get("https://raw.githubusercontent.com/mwaskom/seaborn-data/master/iris.csv"))))
def penguins(): save("penguins", pd.read_csv(io.BytesIO(get("https://raw.githubusercontent.com/mwaskom/seaborn-data/master/penguins.csv"))))
def refgene():
    d = pd.read_csv(io.BytesIO(gzip.decompress(get("https://hgdownload.soe.ucsc.edu/goldenPath/hg38/database/refGene.txt.gz"))), sep="\t", header=None); d = d[[4, 5, 6, 7, 8, 0]]; d.columns = ["txStart", "txEnd", "cdsStart", "cdsEnd", "exonCount", "bin"]; save("ucsc-refgene", d)
def cern():
    save("cern-dielectron", pd.read_csv(io.BytesIO(get("https://opendata.cern.ch/record/304/files/dielectron.csv"))).rename(columns=lambda c: c.strip()))
J = dict(blood=lambda: nhanes("nhanes-blood", "CBC_J"), body=lambda: nhanes("nhanes-body", "BMX_J"), lipid=lambda: nhanes("nhanes-lipids", "TRIGLY_J"), bio=lambda: nhanes("nhanes-biochem", "BIOPRO_J"), iron=lambda: nhanes("nhanes-iron", "FETIB_J"), gnomad=gnomad, hyg=hyg, exo=exo, ame=ame, delaney=delaney, rcsb=rcsb, gwas=gwas, iris=iris, penguins=penguins, refgene=refgene, cern=cern)
from concurrent.futures import ThreadPoolExecutor
def run(k):
    try: J[k]()
    except Exception as e: print("FAIL", k, type(e).__name__, str(e)[:200], flush=True)
list(ThreadPoolExecutor(5).map(run, sys.argv[1:] or J)); print("SCI DONE")
