# Querying

Every function reads the database `oar.build` wrote last. Pass `path=` to read a different one. `oar.connect(path)` returns a read-only DuckDB connection, for a query the functions do not wrap.

Nothing in this module contacts OAM or the network.

## Functions

| Function | What it returns |
|---|---|
| `oar.indicators(ids=None, by="publication_year", counting="full")` | One row of indicators per group. `ids` defaults to the built entity. |
| `oar.doc(path=None)` | Writes the markdown guide next to the database again. |
| `oar.baseline(world=True)` or `country=`, `institution=`, `author=`, `funder=`, `source=`, `ids=` | The same indicators for a reference set. `year=` and `subfield=` narrow it. |
| `oar.partners(level="institution", top=50)` | Co-publications per partner. `level="country"` groups them by country. |
| `oar.works(ids=None)` | One row per paper: title, venue, open access, and the OAM scores. |
| `oar.status()` | The directory, the databases, the snapshot and the selection. |
| `oar.set_data_dir(path)` | Where later calls read and write. |
| `oar.build(...)` | See [Building](building.md). |

`ids` accepts `2741809807`, `"W2741809807"`, `"https://openalex.org/W2741809807"`, a list, or a pandas Series.

`by` is a column, a list of columns, or `None` for a single row. The columns are `publication_year`, `subfield`, `is_proceedings`, `oa_status` and `work_type`.

`counting` is `"full"` or `"frac"`. See [Indicators](indicators.md) for the columns and the weights.

Impact averages skip a paper whose score is NULL. That is a paper outside OAM's scope, or one in a cohort of fewer than 500 works. `P_all` and the collaboration and open-access columns still count it.

## A SQL client

The macros in the file take no Python. `baseline_country_by_year` takes the country code.

```sql
SELECT publication_year, P_all, P_scored, MNCS_full, PP_top10_full
FROM indicators_by_year()
ORDER BY publication_year;

SELECT * FROM indicators_overall();
SELECT * FROM baseline_world_by_year();
SELECT * FROM baseline_country_by_year('CH');
```

The macros use full and fractional columns together. `oar.indicators` is the one that can change the grouping and the counting. A markdown file with the same stem as the database, written by the build, gives the same queries with the schema of that file.

## Reference sets

`baseline` needs exactly one of `world=True`, `country=`, `institution=`, `author=`, `funder=`, `source=` or `ids=`. A year or a subfield can narrow any of them.

```python
oar.baseline(institution="I35440088", year=(2020, 2024))
oar.baseline(country=["CH", "FR"], year=2023)
oar.baseline(funder="F4320320924", by="subfield")
```

`author=` reads `work_authors_world`, which is copied only when the database was built with `world="all"`. The other reference sets work with the default `world="ids"`. A database built with `world=None` refuses a baseline.

Institution ids accept the same shapes as OAM: `35440088`, `"I35440088"` or the full URL. A country is a two-letter code.
