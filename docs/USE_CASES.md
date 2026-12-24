# Use cases

What was run on real tables, what should work but was not tried, and what this program is wrong for.

| status | meaning |
|---|---|
| **Verified** | run on real tables of this kind; the result is linked |
| **Plausible** | there is a technical reason to expect it to work, but it was tried on made-up tables only, or not at all |
| **Not suitable** | use something else |

"Known laws" are formulas from the documentation of the tables, listed before the run. The numbers are those of the [table in the README](../README.md#what-it-was-tested-on); the raw files are named in [RESULTS.md](RESULTS.md).
The program was improved while looking at most of these tables. On tables it had never seen it found 31 of 118 known laws in the first test and, after repairs, 66 of 89 in the second.

| domain | who needs it | problem | how to use this | status | evidence |
|---|---|---|---|---|---|
| Astronomy | users of catalogues | which columns were measured, and which were computed from them | `ma.laws(table)` | **Verified** | 18 tables, 49 of 70 known laws, among them Kepler's third law on 400,000 asteroids |
| Space weather, sun, earth | people who merge data of several instruments | derived columns without a description | `ma.laws(table)` | **Verified** | 9 tables, 18 of 25 |
| Particle and nuclear physics | students and analysts of open data | constants and unit factors behind a table | `ma.laws(table)`, `law.constants` | **Verified** | 6 tables, 23 of 27; binding energy of nuclei with the constant 782.347 keV |
| Chemistry, materials | users of open data sets | which of the "features" repeat each other | `ma.laws(table)` | **Verified**, weaker | 8 tables, 5 of 9 |
| Genetics, proteins | users of summary statistics | how effect, error and test value hang together | `ma.laws(table)` | **Verified** | 10 tables, 11 of 13, the largest with 2,000,000 rows |
| Health surveys, laboratory data | researchers who clean data | unit conversions, totals and indices among hundreds of columns | `ma.laws(table)` | **Verified**; not for decisions about patients | 13 tables, 81 of 117. At least one reported law in a body scan is wrong: its columns are codes, not measurements |
| Sensors, machines, energy | engineers | balances and geometry; a sensor that breaks them | `ma.laws(table)`, then the rows that miss | **Verified** for finding the laws | 11 tables, 47 of 59. Finding a broken sensor was not tested |
| Sport statistics, plants, food | anyone with a table from the web | what do these columns mean | `ma.laws(table)` | **Verified** | 8 tables, 32 of 40 |
| Preparing data for machine learning | people who train on tables | a feature that is computed from the target gives the answer away | look for laws that contain the target column | **Plausible** | such formulas are what the program looks for; no model was trained for this |
| Accounts, invoices, orders | bookkeepers, auditors | totals that do not add up | [examples/orders.py](../examples/orders.py) | **Plausible** | made-up orders only |
| Spreadsheets whose formulas were lost | anyone who got values without formulas | bring the formulas back | Auto-Relate reports more of them | **Not suitable** as first choice | 876 spreadsheets, 61 % of the labelled formulas in 60 s a table; [comparison](RESULTS.md#spreadsheets-the-real-ar-benchmark) |
| Trends and predictions | anyone with noisy data | how does y grow with x | regression, or symbolic regression such as PySR | **Not suitable** | only formulas that are exact within the rounding, or nearly so, are reported |
| Text, categories, keys | people who design databases | which column determines which | a data profiler | **Not suitable** | text columns are left out |
| Causes | anyone who asks why | does a change of x change y | an experiment | **Not suitable** | a law is a fact about these rows |

Used it for something that is not in the table? [Tell us](https://github.com/sofffik/mlcodec-auto/issues), also when it did not work.
