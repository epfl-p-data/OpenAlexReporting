## Units

This database also holds the organisation's own units, such as schools, institutes and labs, from two files the organisation supplied: {{n_units}} units in `dim_units`, and the works of each in `work_units`. OpenAlex does not know these units, so the assignment is as good as the files.

### Two definitions of the organisation's output

With units, this database has two answers to "which works are ours", and they are not the same set:

| | The selection | The organisation's files |
|---|---|---|
| Who decides | OpenAlex: the works whose affiliations it attributes to the selection | The organisation: the works its files give to a unit |
| Tables | `works`, `entity_works` | `work_units` |
| What it misses | Works OpenAlex attributes to another institution, or to none | Works the files do not list, and works OpenAlex does not have |
| What is known of a work | Everything: title, authors, affiliations, funders, score | For a work outside the selection, `in_selection = false`: year, subfield, type, open access, institutions and score, from the world tables. No title, authors or funders |

"The two definitions" below counts the works in both, in the selection only, and in the files only.

Which one to use, and say:

- A figure about the whole organisation uses the selection, like every example above this section.
- A figure about a unit uses the files, with every work they list, in the selection or not. That is what the examples of this section do.
- Add `AND wu.in_selection` to keep only the works of a unit that OpenAlex also attributes to the selection. Use it when a unit is compared with the organisation's total, so that both follow the same definition.
- The works of all units together are not the organisation's total under either definition. Do not present one as the other.

### How the files were matched

A publication of the file is matched to an OpenAlex work by its OpenAlex id, or else by its DOI, and to a work of the selection first.

{{match_counts}}

- Matched to a work OpenAlex does not attribute to the selection: OpenAlex has the publication and records another affiliation on it, or none. These works are in `work_units` with `in_selection = false`, and they count for their unit.
- `not_in_openalex`: the snapshot has no work with that DOI or id. Nothing can be said about the publication.
- `no_identifier`: the row has neither a DOI nor an OpenAlex id.
- `not_found`: no work of the selection has that DOI or id, and whether OpenAlex has it elsewhere could not be checked when the units were loaded.
- `not_in_selection`: only in a database built with `world=None`. OpenAlex has the work outside the selection, and this file holds nothing about it.

The unmatched rows are in `work_units_unmatched`, and in no figure.

### Rules for a figure about a unit

- The rows of one unit in `work_units` are its works with everything below it, each work once. A work of a lab is also a row of its institute and of its school, with `is_direct` false. Filter on `is_direct` for the works the file gives to the unit itself.
- A work can be in several units. Never add up the figures of several units: filter the units first, then count `DISTINCT work_id`.
- Take the year, the type and open access from `works_attrs`, which has every work of `work_units`. `works` has only those with `in_selection`.
- A unit with no `parent_id` belongs to nothing above it, so its works are missing from every larger unit.
- Check "Works with a unit, by year" before choosing a period. A year the files barely cover is not a year with fewer papers.
- Give the number of scored papers beside every score. With a few dozen papers, one highly cited paper moves the average: take several years together, and do not rank small units.

### Examples for units

The works under each definition. `in_selection` is the OpenAlex definition and `in_files` is the organisation's. The first row is the works both agree on, the second the works of the selection that the files do not list, and the third the works of the files that OpenAlex does not attribute to the selection.

```sql
-- The two definitions
SELECT
    e.work_id IS NOT NULL AS in_selection,
    u.work_id IS NOT NULL AS in_files,
    count(*) AS works,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM entity_works e
FULL JOIN (SELECT DISTINCT work_id FROM work_units) u USING (work_id)
LEFT JOIN work_metrics m USING (work_id)
GROUP BY ALL
ORDER BY in_selection DESC, in_files DESC;
```

Every unit, with everything below it and every work its files list. `outside_selection` is how many of those works OpenAlex does not attribute to the selection. Add `WHERE u.level = '...'` to keep one level.

```sql
-- Units
SELECT
    u.unit_id,
    u.name,
    u.level,
    count(*) AS works,
    count(*) FILTER (WHERE NOT wu.in_selection) AS outside_selection,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM work_units wu
JOIN dim_units u USING (unit_id)
LEFT JOIN work_metrics m USING (work_id)
GROUP BY ALL
ORDER BY works DESC, u.unit_id;
```

One unit under both definitions. Replace the unit id. The second row keeps only the works OpenAlex attributes to the selection, and is the one to set beside a figure of the whole selection.

```sql
-- One unit, both definitions
SELECT
    d.definition,
    count(*) AS works,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM work_units wu
JOIN (VALUES ('files: every work they list', false),
             ('files, and attributed to the selection by OpenAlex', true)
     ) d(definition, selection_only)
  ON wu.in_selection OR NOT d.selection_only
LEFT JOIN work_metrics m USING (work_id)
WHERE wu.unit_id = '{{unit_id}}'
GROUP BY d.definition, d.selection_only
ORDER BY d.selection_only;
```

One unit by year, every work its files list. The year and open access come from `works_attrs`, so the works outside the selection are counted too.

```sql
-- One unit by year
SELECT
    a.publication_year AS year,
    count(*) AS works,
    count(*) FILTER (WHERE NOT wu.in_selection) AS outside_selection,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10,
    100 * avg(a.is_oa::INT) AS pct_open_access,
    100 * avg((c.n_countries >= 2)::INT) AS pct_international
FROM work_units wu
JOIN works_attrs a USING (work_id)
LEFT JOIN work_metrics m USING (work_id)
LEFT JOIN work_collab c USING (work_id)
WHERE wu.unit_id = '{{unit_id}}'
GROUP BY a.publication_year
ORDER BY year DESC;
```

Several units together, each work once. Here, the units directly below that one.

```sql
-- Several units together
SELECT
    count(*) AS works,
    count(*) FILTER (WHERE NOT x.in_selection) AS outside_selection,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM (
    SELECT DISTINCT wu.work_id, wu.in_selection
    FROM work_units wu
    JOIN dim_units u USING (unit_id)
    WHERE u.parent_id = '{{unit_id}}'
) x
LEFT JOIN work_metrics m USING (work_id);
```

Who OpenAlex attributes the works outside the selection to. A work with several institutions is counted for each, and `none` is a work with no institution at all.

```sql
-- Works of the files outside the selection
SELECT
    coalesce(di.display_name, 'none') AS openalex_institution,
    count(DISTINCT x.work_id) AS works
FROM (SELECT DISTINCT work_id FROM work_units WHERE NOT in_selection) x
LEFT JOIN work_institutions wi ON wi.work_id = x.work_id AND wi.is_direct
LEFT JOIN dim_institutions di USING (institution_id)
GROUP BY ALL
ORDER BY works DESC, openalex_institution;
```

How much of the selection the files cover.

```sql
-- Works with a unit, by year
SELECT
    w.publication_year AS year,
    count(*) AS works,
    count(u.work_id) AS with_unit,
    100.0 * count(u.work_id) / count(*) AS pct_with_unit
FROM works w
LEFT JOIN (SELECT DISTINCT work_id FROM work_units) u USING (work_id)
GROUP BY w.publication_year
ORDER BY year DESC;
```

Rows of the file by unit: matched to a work, how many of those outside the selection, and unmatched.

```sql
-- Unmatched publications by unit
SELECT
    u.unit_id,
    u.name,
    coalesce(m.matched, 0) AS matched,
    coalesce(m.outside_selection, 0) AS outside_selection,
    coalesce(x.unmatched, 0) AS unmatched
FROM dim_units u
LEFT JOIN (
    SELECT unit_id, count(*) AS matched,
           count(*) FILTER (WHERE NOT in_selection) AS outside_selection
    FROM work_units WHERE is_direct GROUP BY unit_id
) m USING (unit_id)
LEFT JOIN (
    SELECT unit_id, count(*) AS unmatched FROM work_units_unmatched GROUP BY unit_id
) x USING (unit_id)
WHERE m.matched IS NOT NULL OR x.unmatched IS NOT NULL
ORDER BY outside_selection DESC, u.unit_id;
```

