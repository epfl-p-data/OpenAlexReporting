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

`oar.add_units` replaces the units the database had. Run it where the OAM snapshot is installed, so that DOIs outside the selection are found. Nothing else in the file changes. A rebuild, for a new snapshot or a new OAR version, starts from nothing: pass the two files to `oar.build` again, or call `oar.add_units` after it.

The files are checked before anything is built. The build stops, with the values at fault, when a `unit_id` is repeated or has no name, when a `parent_id` or a `unit_id` of `work_units.csv` is not a unit, when a unit is its own ancestor, or when an `openalex_id` is not a work id.

## Two definitions of your output

With units, the database has two answers to "which works are ours", and they are not the same set.

| | The selection | Your files |
|---|---|---|
| Who decides | OpenAlex: the works whose affiliations it attributes to the selection | You: the works your files give to a unit |
| Tables | `works`, `entity_works` | `work_units` |
| What it misses | Works OpenAlex attributes to another institution, or to none | Works your files do not list, and works OpenAlex does not have |

A publication your files list is counted for its unit even when OpenAlex does not attribute it to the selection. It is flagged `in_selection = false` in `work_units`. Its year, type, open access, institutions and score come from the world tables. Its title, authors and funders are not in the database, because only the selection is fetched from the API.

So a unit's figure and the selection's figure follow different definitions, and the totals differ. That is expected. What matters is to say which one a figure uses:

- A figure about the whole organisation uses the selection.
- A figure about a unit uses your files, every work they list.
- Add `AND in_selection` to a unit's query to keep only the works OpenAlex also attributes to the selection, for instance to set a unit beside the organisation's total.

The guide says this on its first page, gives the count of works under each definition, and shows one unit both ways.

A database built with `world=None` holds nothing about a work outside the selection. There such a publication is reported and not counted.

## How a publication is matched

A row matches a work by its OpenAlex id, or else by its DOI, and a work of the selection first. OpenAlex sometimes has two works with one DOI, a stray copy of the same paper. The row then takes one of them, the one in OAM's scope if there is one, so the paper counts once.

Finding a DOI outside the selection needs OpenAlex's full list of DOIs. The build has it. `oar.add_units` has it when the OAM snapshot the database was built from is still installed, or when the database was built with `world="all"`. Otherwise it warns, and those DOIs are reported as `not_found`.

Two CSV files are written beside the database, with the columns the rows came with and two more, `reason` and `found_openalex_id`:

- `<database>-units-outside.csv`: the rows matched to a work outside the selection. This is the list to look at when your total and OpenAlex's differ.
- `<database>-units-unmatched.csv`: the rows that could not be used. They are also in the table `work_units_unmatched`, and in no figure.

| `reason` | Meaning |
|---|---|
| `outside_selection` | In the first file. OpenAlex has the publication and records another affiliation on it, or none. It counts for its unit. |
| `not_in_openalex` | The snapshot has no work with that DOI or id. |
| `no_identifier` | The row has neither a DOI nor an OpenAlex id. |
| `not_found` | No work of the selection has that DOI or id, and the rest of OpenAlex could not be checked. |
| `not_in_selection` | Only with `world=None`: OpenAlex has the work outside the selection, and the database holds nothing about it. |

## A publication without a DOI

Give its OpenAlex id in `openalex_id`. Search the title on [openalex.org](https://openalex.org) and copy the id from the address of the work, `https://openalex.org/W…`.

A row with neither identifier is not guessed from its title. It is reported as `no_identifier`, with the columns it came with, so someone can look it up and fill in the id. A publication OpenAlex does not have cannot be scored at all, with or without a DOI.

## What the database gains

| Table | Rows |
|---|---|
| `dim_units` | The units, as the file gives them. |
| `work_units` | One row per work and unit. A work of a lab is also a row of every unit above the lab, with `is_direct` false. `in_selection` is false for a work OpenAlex does not attribute to the selection. |
| `work_units_unmatched` | The rows that could not be used. |

The rows of one unit are its works with everything below it, each work once:

```sql
SELECT count(*) AS works,
       count(*) FILTER (WHERE NOT wu.in_selection) AS outside_selection,
       count(m.ncs) AS scored,
       avg(m.ncs) AS mncs, 100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM work_units wu
LEFT JOIN work_metrics m USING (work_id)
WHERE wu.unit_id = 'MECH';
```

A work can be in several units, so the figures of several units never add up. To take units together, filter them, then count `DISTINCT work_id`. Take the year from `works_attrs`, which has every work of `work_units`; `works` has only those of the selection.

The guide of the database gains a Units section: the two definitions, how many rows matched, the rules above, and eight queries with their results, among them the works under each definition, every unit with its scores, one unit by year, and who OpenAlex attributes the outside works to.

## Reading the result

- The breakdown is as complete as your files. A year your repository barely covers looks like a year with fewer papers.
- The works of all units together are not the organisation's total under either definition.
- With a few dozen papers, one highly cited paper moves an average. Take several years together and do not rank small units.
