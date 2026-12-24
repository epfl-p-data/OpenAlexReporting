# Units

OpenAlex knows a university, and few of its schools, institutes or labs. If you know which publication belongs to which unit, give `oar.build` two CSV files and the database gains that breakdown. Both files are optional.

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

## Building with them

```python
oar.build(name="myuni", institution="I5124864",
          units="units.csv", work_units="work_units.csv")
```

The two files are part of the build, like the selection. A publication they list that OpenAlex does not attribute to the selection is added to the build and fetched from the API with the others, so it has its title, authors and funders. There is no way to add units to a database afterwards: build it again with the files. The API responses are cached, so the second build fetches only what is new.

The same call with the same two files returns the existing database. Other files, or no files, build it again.

The files are checked before anything is built. The build stops, with the values at fault, when a `unit_id` is repeated or has no name, when a `parent_id` or a `unit_id` of `work_units.csv` is not a unit, when a unit is its own ancestor, or when an `openalex_id` is not a work id.

## Which definition to use

With units, the database holds two definitions of your output. They overlap, neither contains the other, and they give different totals. That is expected. Choose one before any figure, and say which.

| The question is about | Use | In a query |
|---|---|---|
| The organisation as a whole, alone or beside another university, a country or the world | **The selection**: the works OpenAlex attributes to the organisation. It is the same method for every institution, so only this one can be compared | `works` with `WHERE in_selection`, or `entity_works` |
| A school, an institute or a lab | **Your files**: every work they give to the unit, whether OpenAlex attributes it to the organisation or not | `work_units` for that unit, joined to `works` |
| A unit set beside the organisation's total, or a share of that total | **Your files, within the selection**: the unit's works that OpenAlex also attributes to the organisation | `work_units` for that unit, with `AND in_selection` |

Why two:

- OpenAlex reads affiliations from the papers. It misses a paper that names the organisation in a way it does not recognise, and many records have no affiliation at all. Your files know better which papers are yours, so a unit's figure should not depend on those gaps.
- Your files are not a list of everything the organisation published. They cover the years and the units your repository covers. So the works of all units together are not the organisation's total, and the selection stays the definition for the organisation as a whole.
- No other institution was counted with your files. A comparison with a peer, a country or the world uses the selection on both sides.

Never count the rows of `works` without one of these filters. That is both definitions merged, which nobody uses.

The `AGENTS.md` written beside the database has the same table near the top, counts the works under each definition, and shows one unit both ways. Every example in it about the selection filters on `in_selection`, so its figures are the same with or without units.

## How a publication is matched

A row is matched to a work of the OpenAlex snapshot by its OpenAlex id, or else by its DOI. OpenAlex sometimes has two works with one DOI, a stray copy of the same paper. The row then takes one of them: a work of the selection first, then one in OAM's scope, so the paper counts once.

Two CSV files are written beside the database, with the columns the rows came with and two more, `reason` and `found_openalex_id`:

- `<database>-units-outside.csv`: the rows matched to a work outside the selection. This is the list to look at when your total and OpenAlex's differ.
- `<database>-units-unmatched.csv`: the rows that could not be used. They are also in the table `work_units_unmatched`, and in no figure.

| `reason` | Meaning |
|---|---|
| `outside_selection` | In the first file. OpenAlex has the publication and records another affiliation on it, or none. It counts for its unit. |
| `not_in_openalex` | The snapshot has no work with that DOI or id. |
| `no_identifier` | The row has neither a DOI nor an OpenAlex id. |

## A publication without a DOI

Give its OpenAlex id in `openalex_id`. Search the title on [openalex.org](https://openalex.org) and copy the id from the address of the work, `https://openalex.org/W…`.

A row with neither identifier is not guessed from its title. It is reported as `no_identifier`, with the columns it came with, so someone can look it up and fill in the id. A publication OpenAlex does not have cannot be scored at all, with or without a DOI.

## What the database gains

| Table | Rows |
|---|---|
| `dim_units` | The units, as the file gives them. |
| `work_units` | One row per work and unit. A work of a lab is also a row of every unit above the lab, with `is_direct` false. `in_selection` is false for a work OpenAlex does not attribute to the selection. |
| `work_units_unmatched` | The rows that could not be used. |
| `works`, and the tables of authors, affiliations, locations, funders, topics, keywords, goals and awards | Also the works of the files outside the selection, with `works.in_selection` false. |

`entity_works`, `citations_received` and `references_made` stay the selection's.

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

A work can be in several units, so the figures of several units never add up. To take units together, filter them, then count `DISTINCT work_id`.

`AGENTS.md` gains a Units section: the two definitions, how many rows matched, the rules above, and ten queries with their results, among them the works under each definition, every unit with its scores, one unit by year, its most cited papers, and who OpenAlex attributes the outside works to.

## Reading the result

- The breakdown is as complete as your files. A year your repository barely covers looks like a year with fewer papers.
- With a few dozen papers, one highly cited paper moves an average. Take several years together and do not rank small units.
