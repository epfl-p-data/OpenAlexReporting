# Units

OpenAlex knows a university, and few of its schools, institutes or labs. If you know which publication belongs to which unit, give OAR two CSV files and the database gains that breakdown. Both files are optional. Without them the database and its guide are what they were.

## The two files

`units.csv` lists the units, one row each.

| Column | Required | Meaning |
|---|---|---|
| `unit_id` | yes | Your own id for the unit. Unique. |
| `name` | yes | Its name. |
| `level` | no | The kind of unit, in your own words: school, institute, lab. |
| `parent_id` | no | The `unit_id` of the unit directly above. Empty at the top. |

```csv
unit_id,name,level,parent_id
ENG,School of Engineering,school,
MECH,Institute of Mechanics,institute,ENG
FLUIDS,Fluid Dynamics Lab,lab,MECH
ROBOT,Robotics Lab,lab,MECH
```

`work_units.csv` says which publication belongs to which unit, one row per publication and unit.

| Column | Required | Meaning |
|---|---|---|
| `unit_id` | yes | A unit of `units.csv`. |
| `doi` | one of the two columns | The DOI, bare or as a URL, in any case. |
| `openalex_id` | one of the two columns | The OpenAlex work id, `W2741809807` or its URL. |

```csv
doi,openalex_id,unit_id
10.1234/abc.2024.001,,FLUIDS
10.1234/abc.2024.001,,ROBOT
https://doi.org/10.1234/XYZ.77,,ROBOT
,W4391234567,FLUIDS
```

A publication of two units has two rows. A file may have both columns and fill either one on each row. Any other column, a title or your repository's record id, is ignored for matching and comes back in the report of unmatched rows. The separator is a comma, a semicolon or a tab.

## Loading them

With the build:

```python
oar.build(name="myuni", institution="I5124864",
          units="units.csv", work_units="work_units.csv")
```

Or on a database that is already built, which takes about a minute and fetches nothing:

```python
oar.add_units("output/myuni-2026-10-14.duckdb", "units.csv", "work_units.csv")
```

`oar.add_units` replaces the units the database had. Nothing else in the file changes. A rebuild, for a new snapshot or a new OAR version, starts from nothing: pass the two files to `oar.build` again, or call `oar.add_units` after it.

The files are checked before anything is built. The build stops, with the values at fault, when a `unit_id` is repeated or has no name, when a `parent_id` or a `unit_id` of `work_units.csv` is not a unit, when a unit is its own ancestor, or when an `openalex_id` is not a work id.

## How a publication is matched

A row matches when its OpenAlex id is a work of the selection, or else when its DOI is. OpenAlex sometimes has two works with one DOI, a stray copy of the same paper. The row then takes one of them, the one in OAM's scope if there is one, so the paper counts once.

A row that does not match is left out of `work_units`, kept in `work_units_unmatched`, and written to `<database>-units-unmatched.csv` beside the database with the columns it came with and two more, `reason` and `found_openalex_id`:

| `reason` | Meaning |
|---|---|
| `not_in_selection` | OpenAlex has the publication and does not attribute it to the selection: it records another affiliation, or none. `found_openalex_id` is that work. |
| `not_in_openalex` | The snapshot has no work with that DOI or id. |
| `no_identifier` | The row has neither a DOI nor an OpenAlex id. |
| `not_found` | No work of the selection has that DOI or id, and the rest of OpenAlex could not be checked: the database was not built with `world="all"`, and the OAM snapshot it came from is no longer installed. |

## A publication without a DOI

Give its OpenAlex id in `openalex_id`. Search the title on [openalex.org](https://openalex.org) and copy the id from the address of the work, `https://openalex.org/W…`.

A row with neither identifier is not guessed from its title. It is reported as `no_identifier`, with the columns it came with, so someone can look it up and fill in the id. A publication OpenAlex does not have cannot be scored at all, with or without a DOI.

## What the database gains

| Table | Rows |
|---|---|
| `dim_units` | The units, as the file gives them. |
| `work_units` | One row per work and unit. A work of a lab is also a row of every unit above the lab, with `is_direct` false. |
| `work_units_unmatched` | The rows that matched no work of the selection. |

The rows of one unit are its works with everything below it, each work once:

```sql
SELECT count(*) AS works, count(m.ncs) AS scored,
       avg(m.ncs) AS mncs, 100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM work_units wu
LEFT JOIN work_metrics m USING (work_id)
WHERE wu.unit_id = 'MECH';
```

A work can be in several units, so the figures of several units never add up. To take units together, filter them, then count `DISTINCT work_id`.

The guide of the database gains a Units section: how many rows matched, the rules above, and five queries with their results, among them every unit with its scores, one unit by year, and how much of each year the files cover.

## Reading the result

- The breakdown is as complete as your files. A year your repository barely covers looks like a year with fewer papers.
- Only works OpenAlex attributes to the selection count. A paper your files give to a lab and OpenAlex gives to nobody is in the unmatched report, not in the lab's figures.
- With a few dozen papers, one highly cited paper moves an average. Take several years together and do not rank small units.
