## Units

This database also holds the organisation's own units, such as schools, institutes and labs, from two files the organisation supplied when the database was built: {{n_units}} units in `dim_units`, and the works of each in `work_units`. OpenAlex does not know these units, so the assignment is as good as the files.

### Two definitions of the organisation's output

"Which works are ours" has two answers here, and they are not the same set. "Which definition to use", at the top of this guide, says when to use each.

| | The selection | The organisation's files |
|---|---|---|
| Who decides | OpenAlex: the works whose affiliations it attributes to the organisation | The organisation: the works its files give to a unit |
| In a query | `works` with `in_selection`, or `entity_works` | `work_units`, joined to `works` |
| What it misses | Works OpenAlex attributes to another institution, or to none | Works the files do not list, and works OpenAlex does not have |
| Comparable with other institutions | Yes | No: nobody else was counted this way |

{{n_outside}} works of the files are outside the selection. The build fetched them like the others, so they have a title, authors, funders and a score. They are in `works` and `work_units` with `in_selection = false`, and they count for their unit. The citations they received are not in `citations_received`, which covers the selection; their citation count and score are in `work_metrics`.

### How the files were matched

A publication of the file is matched to a work of the OpenAlex snapshot by its OpenAlex id, or else by its DOI. When several works carry the DOI, one is kept: a work of the selection first, then one in OAM's scope.

{{match_counts}}

- `not_in_openalex`: the snapshot has no work with that DOI or id. Nothing can be said about the publication.
- `no_identifier`: the row has neither a DOI nor an OpenAlex id.

The unmatched rows are in `work_units_unmatched`, and in no figure.

### Rules for a figure about a unit

- The rows of one unit in `work_units` are its works with everything below it, each work once. A work of a lab is also a row of its institute and of its school, with `is_direct` false. Filter on `is_direct` for the works the file gives to the unit itself.
- A work can be in several units. Never add up the figures of several units: filter the units first, then count `DISTINCT work_id`.
- A unit with no `parent_id` belongs to nothing above it, so its works are missing from every larger unit. All the schools together are therefore not all the works of the files: "Levels of units" gives the share each level covers.
- A unit can bear the name of the organisation itself. It holds the works the files give to it and to the units below it, and nothing more. The organisation's total is the selection, never a unit.
- Names and levels are the files' own words, in the organisation's language, or in several. Look at "Levels of units", then list the names of a level with `SELECT unit_id, name FROM dim_units WHERE level = '...'`, and filter on `unit_id`. Labs are often known by the name of a person, which the files may not have.
- {{coverage}} Check "Works with a unit, by year" before choosing a period. A year the files barely cover is not a year with fewer papers.
- Give the number of scored papers beside every score. With a few dozen papers, one highly cited paper moves the average: take several years together, and do not rank small units.
- Any example of this guide becomes a unit's when `work_units` replaces the `in_selection` filter: join `work_units wu USING (work_id)` and filter `wu.unit_id`.

### Examples for units

The works under each definition. The first row is the works both agree on, the second the works of the selection that the files do not list, and the third the works of the files that OpenAlex does not attribute to the selection.

```sql
-- The two definitions
SELECT
    w.in_selection,
    u.work_id IS NOT NULL AS in_files,
    count(*) AS works,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM works w
LEFT JOIN (SELECT DISTINCT work_id FROM work_units) u USING (work_id)
LEFT JOIN work_metrics m USING (work_id)
GROUP BY ALL
ORDER BY in_selection DESC, in_files DESC;
```

The kinds of unit, as the files name them. `without_parent` is how many of the units have nothing above them. `works` counts each work once, and `pct_of_files` is its share of all the works of the files.

```sql
-- Levels of units
SELECT
    u.level,
    count(DISTINCT u.unit_id) AS units,
    count(DISTINCT u.unit_id) FILTER (WHERE u.parent_id IS NULL) AS without_parent,
    count(DISTINCT wu.work_id) AS works,
    100.0 * count(DISTINCT wu.work_id)
        / (SELECT count(DISTINCT work_id) FROM work_units) AS pct_of_files
FROM dim_units u
LEFT JOIN work_units wu USING (unit_id)
GROUP BY u.level
ORDER BY works DESC, u.level;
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

One unit under each definition that applies to a unit. Replace the unit id. The first row is the unit's own figure. The second keeps only the works OpenAlex attributes to the selection, and is the one to set beside a figure of the whole selection.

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
             ('files, within the selection', true)
     ) d(definition, selection_only)
  ON wu.in_selection OR NOT d.selection_only
LEFT JOIN work_metrics m USING (work_id)
WHERE wu.unit_id = '{{unit_id}}'
GROUP BY d.definition, d.selection_only
ORDER BY d.selection_only;
```

One unit by year, every work its files list.

```sql
-- One unit by year
SELECT
    w.publication_year AS year,
    count(*) AS works,
    count(*) FILTER (WHERE NOT wu.in_selection) AS outside_selection,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10,
    100 * avg(w.is_oa::INT) AS pct_open_access,
    100 * avg((c.n_countries >= 2)::INT) AS pct_international
FROM work_units wu
JOIN works w USING (work_id)
LEFT JOIN work_metrics m USING (work_id)
LEFT JOIN work_collab c USING (work_id)
WHERE wu.unit_id = '{{unit_id}}'
GROUP BY w.publication_year
ORDER BY year DESC;
```

The most cited scored papers of one unit.

```sql
-- Most cited papers of a unit
SELECT w.publication_year AS year, w.title, m.citations, m.ncs, wu.in_selection
FROM work_units wu
JOIN works w USING (work_id)
JOIN work_metrics m USING (work_id)
WHERE wu.unit_id = '{{unit_id}}' AND m.ncs IS NOT NULL
ORDER BY m.citations DESC, w.work_id
LIMIT 20;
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
    count(DISTINCT w.work_id) AS works
FROM works w
LEFT JOIN work_institutions wi ON wi.work_id = w.work_id AND wi.is_direct
LEFT JOIN dim_institutions di USING (institution_id)
WHERE NOT w.in_selection
GROUP BY ALL
ORDER BY works DESC, openalex_institution;
```

How much of the selection the files cover. A year with no work of the files is left out.

```sql
-- Works with a unit, by year
SELECT
    w.publication_year AS year,
    count(*) AS works,
    count(u.work_id) AS with_unit,
    100.0 * count(u.work_id) / count(*) AS pct_with_unit
FROM works w
LEFT JOIN (SELECT DISTINCT work_id FROM work_units) u USING (work_id)
WHERE w.in_selection
GROUP BY w.publication_year
HAVING count(u.work_id) > 0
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

