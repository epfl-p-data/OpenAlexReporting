# Building

`oar.build` reads the OAM dataset and, unless `details=False`, the OpenAlex API. It writes one DuckDB file. The build is idempotent: the same selection, snapshot, options and unit files return the existing file. `refresh=True` fetches again and writes the file again.

```python
oar.build(name="epfl", institution="I5124864")
oar.build(orcid="0000-0001-9161-999X", world="all")
oar.build(country="CH", year=(2020, 2024), details=False)
oar.build(doi=["10.1038/nature12373", "10.1126/science.1244693"])
```

`units=` and `work_units=` add the organisation's own schools, institutes and labs from two CSV files. They are optional and described in [Units](units.md), which also says which of the two definitions of the output a figure should use.

The selection is passed through to `oam.resolve`. Arguments are combined with AND. An institution includes the works of its sub-units, because that is how OAM resolves `institution=`.

## Steps

1. **Snapshot.** The date is read from OAM. If it is more than 92 days before today, the build warns with the age in days. OpenAlex publishes a snapshot every quarter, so a newer OAM release probably exists. The warning does not stop the build.

2. **Work set.** `oam.resolve(**selection)`. A work that is not in the snapshot is not in the database, even if the API has it.

3. **Units.** Only when `units=` and `work_units=` are given. The two files are read and checked before step 1, so a wrong file stops the build before it starts. Here each publication is matched to a work of the snapshot, by OpenAlex id or by DOI. A matched work that is not in the work set is added to everything below: it is fetched, described and scored like the others, and `works.in_selection` is false for it. `entity_works` and the citation links stay the selection's. The rows outside the selection go to `<stem>-units-outside.csv`, and the rows OpenAlex has no work for to `<stem>-units-unmatched.csv`.

4. **API.** Works are requested by id, 100 at a time:

   `https://api.openalex.org/works?filter=openalex:W1|W2|...&per-page=100`

   The list endpoint stops at 100 authorships. A work that comes back with exactly 100 is requested again at `/works/W…`, which has no such cap. Responses are cached as one gzipped JSON file per work under `<data>/cache/works/`. A later build, of this selection or another, skips what is already there. `refresh=True` ignores the cache.

   The request also asks for topics, keywords, sustainable-development goals, awards, article-processing charges, the retraction flag and the bibliographic pages.

   The list answers a merged work under the id OpenAlex kept. Those ids are fetched one by one and stored under the snapshot's id, so the scores still join. `_oar_canonical_id` in the cache records the id they were merged into. A work that is gone stays `api_status = 'missing'`.

5. **Cohort.** For each work the publication year, the subfield and the proceedings flag are compared with OAM, null-safe. The stored values are OAM's. The API values go in `api_publication_year`, `api_subfield` and `api_is_proceedings`. A difference sets `cohort_changed`. The work type is not compared: OpenAlex reclassifies articles as reviews often enough that the comparison would be noise. A work the API no longer has is kept, with `api_status = 'missing'`, and its open-access status falls back to OAM.

6. **Scores.** `ncs`, the percentile and the top-10% and top-1% flags are set to NULL where the cohort has fewer than 500 works. `citations` stays. Cohort statistics (the mean and the thresholds) are computed from the full `work_metrics` table. `works_status` records why a selected work is outside the scope.

7. **Citation links.** The build requires OAM's edge list and stops before fetching anything when it is missing. `oam.download(edges=True)` installs it, from the `edges-<snapshot>.tar` published beside the main archive (OAM 0.5 or newer). The default Zenodo download does not, and a half-copied file does not count. The build keeps the links that touch the selection. A citing work counts only when it is in scope and not an xpack record, which is when OAM lets it count. An author self-citation is two works that share an author.

8. **File.** Entity tables, the copied world tables and `build_info`. The file is written under a temporary name and renamed when the load has finished. `AGENTS.md` is written beside it, generated from the finished file: every example query is run and its first rows are written under it. `oar.doc(path)` writes that file again. The build stops before it starts when the folder has an `AGENTS.md` that OAR did not write.

9. **Report.** Works resolved, works scored (`count(ncs)`), the share whose cohort changed, the share missing from the API, the number of API requests, and how many citations were received.

## World tables

| `world` | What is copied | Comparisons |
|---|---|---|
| `"ids"` (default) | scores, work attributes, institutions, funders, and the four name tables. OpenAlex's `updated_date` is left out. | world, country, institution, funder, source |
| `"all"` | those, plus authors, DOIs and ORCIDs. About 12 GB. | those, plus an author or an ORCID |
| `None` | the entity's own rows, plus the name tables | the selection only |

`details=False` skips the API. Impact, collaboration and the exclusive open-access status still come from OAM. Titles, authors and the repository copy of a paper do not.

A country the size of the United States is a few million API requests. Build it with `details=False` and the counts come from the world tables alone.

## Where the files go

Each database has a folder of its own, `<name>-<snapshot>/`, with the `.duckdb` file, `AGENTS.md`, and the reports on the unit files. `AGENTS.md` has a fixed name, so two databases cannot share a folder. The API cache is beside those folders and serves them all.

From a checkout of this repository the default directory is `./output`. Anywhere else it is `~/oar-data`. Both are outside git. `oar.set_data_dir(path)` changes it for the rest of the process, and `OAR_DATA_DIR` changes the default.

`OAR_RPS` is the request rate, 10 per second by default. `OAR_WORKERS` is the number of batches in flight, 8 by default. The rate limit is shared by the workers.

## What the database remembers

`build_info` holds the selection, a fingerprint of the unit files, the snapshot date, the OAM version, the OAR version, the scope hash, the citation window, whether self-citations were excluded, the API fetch window, and the counts from the report. A file built by another OAR version is rebuilt. A query does not take a citation window: the scores are whatever OAM was built with, which by default is every citation up to the snapshot, self-citations included.
