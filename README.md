# OAR — bibliometric reporting from OpenAlex

[![PyPI](https://img.shields.io/pypi/v/openalex-reporting)](https://pypi.org/project/openalex-reporting/)

OAR builds a bibliometric database for a university. The same call works for a researcher, a country, a funder or a list of DOIs. The result is one DuckDB file and an `AGENTS.md` beside it. That file holds the documentation and the queries, each with its result. Reading them needs DuckDB 2.0 or newer and nothing else.

The citation scores come from [OAM](https://github.com/epfl-p-data/OpenAlexImpactMetrics). OAM compares each paper with papers of the same subfield, the same publication year and the same kind of venue, journal or conference. OAR keeps those scores and adds titles, authors, affiliations and the open-access copy.

A paper is scored only when it is in OAM's scope, peer-reviewed research in English, about 13% of OpenAlex. `count(*)` counts every work in the set, of every OpenAlex type, including datasets and software. `count(ncs)` counts the ones an impact average uses. For EPFL the two are 148,555 and 96,201, and a report should say which one it shows.

## Get started

Python 3.11 or newer.

```bash
pip install 'openalex-reporting[build]'
```

`oar.build` reads an OAM dataset. Install it once, on the machine that builds the database. One call fetches both Zenodo files: the scores, 12 GB, and the citation links published beside them, 9.9 GB.

```python
import oam
oam.download(edges=True)       # into ~/oam-data
```

`oam.download()` without `edges=True` skips the links, and `oar.build` then stops. From archives already on disk, give the folder that holds both `oam-<snapshot>.tar` and `edges-<snapshot>.tar`: `oam.download("path/to/dist", edges=True)`.

The institution id is the number in its OpenAlex URL. `https://openalex.org/I5124864` is EPFL, so the argument is `I5124864`. Set `OPENALEX_API_KEY` before building. A university is about ten thousand requests; without a key the daily limit is too low. Copy `.env.example` to `.env` to keep the key out of the shell history.

```python
import oar

oar.build(name="epfl", institution="I5124864")
```

The database gets a folder of its own, `epfl-2026-10-14/`. It lands in `./output` when Python imports this checkout, which it does when you run it from the repository directory, and in `~/oar-data` otherwise. `oar.set_data_dir(path)` or the environment variable `OAR_DATA_DIR` puts it somewhere else. `output/` is not committed.

For EPFL that is about 150,000 works, about 13,000 API requests, and a file of 8.0 GB. The build took about 30 minutes once the download had finished. A second call with the same selection does nothing if that snapshot was already built. The API responses are cached per work, so the next institution reuses the papers the two share.

The same call works for an author, an ORCID, a country, a funder or a list of DOIs. `world="all"` also copies authors, DOIs and ORCIDs, which a comparison against a researcher needs. A country the size of the United States is a few million API requests; build it with `details=False` and the counts come from the world tables alone. [Building](docs/building.md) has every option.

## What you get

A folder with two files, for example `epfl-2026-10-14/` with `epfl-2026-10-14.duckdb` and `AGENTS.md`. To share the database, share those two files in a folder of their own. An AI assistant that reads `AGENTS.md` by itself, such as OpenCode, needs no other instruction when opened there.

The database has two parts. The selection is this set of works, described by the API: title, abstract, authors, affiliations, funders, locations. Its rows in `works` have `in_selection` true, and the queries filter on it. The publication year, the subfield and the journal-or-conference flag come from the OAM snapshot, because those three are what a score was computed from. The world is every work's id, score and institutional affiliation, copied from OAM, about 8 GB. A comparison with another institution, a country or the world reads it. It holds ids and names. `world=None` keeps only the selection, and those comparisons then see only it.

`AGENTS.md` is the whole documentation, for an assistant and for a person: what the file holds, the rules a query follows, how the tables join, the example queries, which papers are scored, and every table and column. An assistant loads it in every session, so it is kept short. The text is [`oar/agents_template.md`](oar/agents_template.md), the same for every database. The build fills in the numbers, runs each query and writes the first rows of its result. `oar.doc(path)` writes it again after the template changes. An `AGENTS.md` that OAR did not write is never replaced: the build stops and says so.

[The EPFL one](docs/example-epfl.md) is a full example.

## Schools, institutes and labs

OpenAlex knows few units inside a university. If you know which publication belongs to which unit, two CSV files add that breakdown: `units.csv` lists the units and their hierarchy, and `work_units.csv` gives a DOI or an OpenAlex id for each publication of a unit. Both are optional.

```python
oar.build(name="epfl", institution="I5124864",
          units="units.csv", work_units="work_units.csv")
```

The database gains `dim_units` and `work_units`, and `AGENTS.md` a Units section with its own queries. A lab's works also count for the institute and the school above it, each work once.

Your files are a second definition of your output, beside OpenAlex's. A publication they list is built in full and counts for its unit even when OpenAlex does not attribute it to the institution. It is flagged `in_selection = false`.

| The question is about | Use |
|---|---|
| The institution as a whole, alone or compared | The selection: what OpenAlex attributes to it. `works` with `WHERE in_selection` |
| A school, an institute or a lab | Your files: `work_units` for that unit |
| A unit beside the institution's total | Your files, within the selection: `work_units` with `AND in_selection` |

`AGENTS.md` has this table near the top, and every query in it says which definition it uses. [Units](docs/units.md) has the columns of the two files and the rules.

## A query

Scored papers, the mean normalised citation score and the top-10% share. EPFL, 2021 to 2024, from the snapshot of 14 October 2026:

```sql
SELECT w.publication_year AS year,
       count(m.ncs) AS scored,
       avg(m.ncs) AS mncs,
       100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM works w
LEFT JOIN work_metrics m USING (work_id)
WHERE w.in_selection AND w.publication_year BETWEEN 2021 AND 2024
GROUP BY w.publication_year
ORDER BY year;
```

| year | scored | mncs | pp_top10 |
|---|---:|---:|---:|
| 2021 | 4,498 | 1.80 | 20.08 |
| 2022 | 4,349 | 1.89 | 20.74 |
| 2023 | 4,470 | 1.74 | 20.25 |
| 2024 | 4,457 | 1.83 | 21.11 |

`in_selection` keeps the works OpenAlex attributes to the selection, which is every work unless the database was built with unit files. `count(ncs)` is the scored papers. `mncs` is the mean of OAM's normalised citation score, and the world average is 1. `pp_top10` is the share OAM flagged in the top 10% of their cohort. `AGENTS.md` has the same figures together with collaboration, open access, a peer, a country and the world.

## An example

`examples/epfl.py` builds EPFL and prints it next to ETH Zurich and next to Switzerland.

## Data and licence

The descriptive fields come from the [OpenAlex API](https://openalex.org). The scores and the world tables come from OAM's snapshot, which is released under CC0. Say which snapshot you used. `build_info` in the file records it.

OAR is released under the MIT licence. See [LICENSE](LICENSE).
