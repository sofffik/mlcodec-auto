# Where the data come from

**No table of others is stored in this repository.** The scripts in `study/` download them from their publishers. The result files hold names of tables and columns, the formulas found, counts, sizes and times.

The one exception is `docs/images/data.json`, small samples behind the picture of four laws and the animation:

| sample | source |
|---|---|
| orbits of asteroids | NASA/JPL Small-Body Database, https://ssd-api.jpl.nasa.gov/doc/sbdb_query.html |
| binding energies of nuclei | AME2020: Huang et al. and Wang et al., Chinese Physics C 45 (2021) 030002 and 030003; file from https://www-nds.iaea.org/amdc/ |
| masses, radii and temperatures of double stars | Torres, Andersen and Gimenez, Astronomy and Astrophysics Review 18 (2010) 67; table from VizieR, J/other/A+ARv/18.67 |
| blood counts | CDC, National Health and Nutrition Examination Survey (NHANES), public files, https://wwwn.cdc.gov/nchs/nhanes/ |

The licence of this repository does not cover these samples.

## Tables used in the tests

Addresses and documentation of every table are in the scripts: `science_get.py`, `big_get.py` (tables seen while the search was made), `unseen_get.py` (list 1), `unseen2_get.py` (list 2), `unseen3_get.py` (list 3), `datasets.py` (arrays for the coding tests).

| field | publishers |
|---|---|
| Stars, planets, galaxies | ESA Gaia DR3, NASA Exoplanet Archive, NASA/JPL, SDSS, HYG database, OpenNGC, SPARC, Pantheon+SH0ES, GWOSC, VizieR |
| Space weather, sun, earth | NASA OMNI, NOAA (SWPC, NDBC, SURFRAD), USGS, SILSO, Global CMT, Meteostat |
| Particles, nuclei, atoms | CERN Open Data, IAEA, NIST |
| Chemistry, materials | ChEMBL, QM9, PubChem, AqSolDB, JARVIS, ESOL |
| Genes, proteins | gnomAD, UCSC, NCBI, RCSB PDB, GIANT, Neale Lab (UK Biobank), FinnGen R10, SKEMPI 2.0 |
| Medicine, body | CDC NHANES, UCI |
| Sensors, machines, energy | UCI, TUM RGB-D |
| Sport, plants, food, animals, countries | MLB Stats API, UCI, seaborn-data, Our World in Data |

Only published tables were used, and for people only summary statistics or files that are public without a request. Each publisher sets its own terms, some of them for noncommercial use only or with a citation. **Read them before you download a table for your own work**; this list does not grant any right.

The Real-AR benchmark (Auto-Relate, arXiv 2606.07060) came to us without a licence. Its spreadsheets and labels are not stored here, only counts for each file.
