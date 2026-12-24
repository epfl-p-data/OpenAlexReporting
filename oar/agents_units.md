## Units

{{n_units}} units in `dim_units`, and the works of each in `work_units`, from two files the organisation supplied. OpenAlex does not know these units, so the assignment is as good as the files. "Which definition to use", above, says when to use them.

- The rows of one unit are its works with everything below it, each once. A lab's work is also a row of its institute and school, with `is_direct` false. Filter on `is_direct` for the works given to the unit itself.
- A work can be in several units: never add units up. Filter them, then count `DISTINCT work_id`.
- A unit with no `parent_id` is in no larger unit, so all the schools together are not all the works of the files. "Levels of units" gives the share each level covers.
- A unit can bear the name of the organisation. It holds the works given to it and to the units below it, nothing more. The organisation's total is the selection, never a unit.
- Names and levels are the files' own words, in one language or several. See "Levels of units", list a level with `SELECT unit_id, name FROM dim_units WHERE level = '...'`, then filter on `unit_id`. A lab known by a person's name may not be recorded that way.
- {{coverage}} A year the files barely cover is not a year with fewer papers: check "Works with a unit, by year".
- Give the number of scored papers beside every score. With a few dozen, one highly cited paper moves the average: take several years together, and do not rank small units.
- Any example becomes a unit's when `JOIN work_units wu USING (work_id)` and `wu.unit_id = '...'` replace the `in_selection` filter.

{{n_outside}} works of the files are outside the selection. They have a full record, are scored like the others, and count for their unit. The citations they received are not in `citations_received`, only their count in `work_metrics`.

A publication of the files is matched by its OpenAlex id, or else its DOI. When several works carry the DOI, one is kept: a selected one first, then one in OAM's scope. Rows that match nothing are in `work_units_unmatched` and in no figure: `not_in_openalex`, the snapshot has no such DOI or id; `no_identifier`, the row has neither.

{{match_counts}}

`in_selection` and `in_files` both true: the works both definitions agree on.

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

`works` counts each work once. `pct_of_files` is its share of all the works of the files.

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

`outside_selection` is the works OpenAlex does not attribute to the selection. Add `WHERE u.level = '...'` to keep one level.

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

The first row is the unit's own figure, the second the one to set beside the whole selection. Replace the unit id.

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

Each work once. Here, the units directly below that one.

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

Who OpenAlex attributes those works to. A work counts for each of its institutions. `none` is a work with no institution.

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

How much of the selection the files cover, for the years they have.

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

