"""The table of tested data for README.md, made from the result files.   python readme_table.py RESULT.jsonl...   (of engine_run.py)"""
import os, re, subprocess, sys
AREAS = [
    ("Stars, planets, galaxies", "hyg-stars gaia-dr3-stars jpl-asteroids exoplanets exoplanet-koi tess-toi torres-binaries globular-clusters openngc-ngc sdss-galaxies sparc-galaxies pantheon-sn htru2-pulsars gwosc-events jpl-close-approaches jpl-fireballs meteorite-landings satellites", "Kepler's third law `a = per_y^(2/3)` on 400,000 asteroids; magnitude and brightness `mag = -2.5 log10(flux) + 25.687`; radius, temperature and power of a star (Stefan-Boltzmann); distance, x, y, z"),
    ("Space weather, sun, earth", "omni-solar-wind satellite-magnetometer silso-sunspots surfrad-radiation meteostat-weather air-quality ndbc-buoy-46042-2019 usgs-quakes-big global-cmt", "electric field = speed x magnetic field; Alfven Mach number; radiation balance; earthquake magnitude from the moment"),
    ("Particles, nuclei, atoms", "cern-dielectron atlas-higgs ame2020-nuclei nist-lines nist-fluids periodic-table", "momenta from angles; binding energy of nuclei with the constant 782.347 keV; enthalpy `H = U + p V`; energy of a spectral line from its wavelength"),
    ("Chemistry, materials", "qm9-full chembl-ic50 esol-molecules aqsoldb-solubility materials-properties qsar-fish-toxicity concrete-compressive-strength skempi-binding", "`lumo = homo + gap`; `pchembl = 9 - log10(value)`; mass of an atom from density and volume (approximate)"),
    ("Genes, proteins", "gnomad-genes ucsc-refgene ncbi-genomes ukb-height-gwas giant-height finngen-t2d-gwas deseq2-results rnaseq-quant pdb-crystals protein-tertiary-structure", "`abs(beta) = se * abs(t)` on 2,000,000 variants; observed = expected x ratio; gene length from its ends; the share of patients in a study (16.3 %)"),
    ("Medicine, body", "nhanes-biochem nhanes-blood nhanes-body nhanes-iron nhanes-lipids nhanes-diet nhanes-dxa nhanes-si-units nhanes-albumin-creatinine heart-failure indian-liver-patients breast-cells owid-covid", "body mass index; blood osmolality; unit conversions (88.4 for creatinine, 38.67 for cholesterol); total = fat + lean mass"),
    ("Sensors, machines, energy", "phone-motion tum-robot-pose steel-plant-power wind-turbine household-power appliances-energy building-energy grid-stability predictive-maintenance owid-energy owid-co2", "gravity of a phone has length 1; a rotation (quaternion) has length 1; power factor from active and reactive power; producers + consumers = 0"),
    ("Sport, plants, food, animals", "mlb-hitting mlb-pitching dry-beans iris penguins abalone wine-quality owid-crop-yields", "`ops = obp + slg`; hits = average x at-bats; shape factors of beans"),
]
h = os.path.dirname(os.path.abspath(__file__)); out = subprocess.run([sys.executable, h + "/score_laws.py", "-v"] + [os.path.abspath(f) for f in sys.argv[1:]], capture_output=True, text=True, encoding="utf8", cwd=h, env=dict(os.environ, PYTHONUTF8="1")).stdout; R = {}
for l in out.splitlines():
    m = re.match(r"== +(\S+) \| (\d+) x (\d+) \| (\S+) s \| (\d+) of (\d+) \|", l)
    if m: now = R[m[1]] = [int(m[2]), int(m[3]), float(m[4]), int(m[5]), int(m[6]), 0, 0]
    elif l.startswith("   ") and "[" in l: now[6 if ", approximate, " in l else 5] += 1
R.pop("gwas-sumstats", None)  # the same file as ukb-height-gwas
left = set(R) - {t for _, x, _ in AREAS for t in x.split()}
if left: print("NOT IN A GROUP:", left, file=sys.stderr)
print("| data | tables | largest | known laws found | laws reported, exact + approximate | for example |\n|---|---|---|---|---|---|"); S = [0] * 5
for name, x, say in AREAS:
    q = [R[t] for t in x.split() if t in R]; big = max(q, key=lambda r: r[0] * r[1]); a = [len(q)] + [sum(r[i] for r in q) for i in (3, 4, 5, 6)]; S = [u + v for u, v in zip(S, a)]
    print("| %s | %d | %s x %d | %s | %d + %d | %s |" % (name, a[0], format(big[0], ","), big[1], "%d of %d" % (a[1], a[2]) if a[2] else "none known", a[3], a[4], say))
print("| **all** | **%d** | | **%d of %d** | **%d + %d** | |" % tuple(S)); z = sorted(r[2] for r in R.values()); print("\nTime a table: median %.0f s, longest %.0f s; %d tables without any law reported." % (z[len(z) // 2], z[-1], sum(not r[5] + r[6] for r in R.values())))
