## Units

This database also holds the organisation's own units, such as schools, institutes and labs, from two files the organisation supplied: {{n_units}} units in `dim_units`, and the works of each in `work_units`. OpenAlex does not know these units, so the assignment is as good as the files.

A publication of the file is matched to a work of the selection by its OpenAlex id, or else by its DOI. The rest is in `work_units_unmatched`, and in no figure about a unit:

{{match_counts}}

- `not_in_selection`: OpenAlex has the publication but does not attribute it to this selection, often because it records another affiliation, or none. `work_units_unmatched.work_id` is that work.
- `not_in_openalex`: the snapshot has no work with that DOI or id.
- `no_identifier`: the row has neither a DOI nor an OpenAlex id.
- `not_found`: no work of the selection has that DOI or id, and whether OpenAlex has it elsewhere could not be checked when the units were loaded.

Rules for a figure about a unit:

- The rows of one unit in `work_units` are its works with everything below it, each work once. A work of a lab is also a row of its institute and of its school, with `is_direct` false. Filter on `is_direct` for the works the file gives to the unit itself.
- A work can be in several units. Never add up the figures of several units: filter the units first, then count `DISTINCT work_id`.
- A unit with no `parent_id` belongs to nothing above it, so its works are missing from every larger unit.
- Check "Works with a unit, by year" before choosing a period. A year the files barely cover is not a year with fewer papers.
- Give the number of scored papers beside every score. With a few dozen papers, one highly cited paper moves the average: take several years together, and do not rank small units.

Every unit, with everything below it. Add `WHERE u.level = '...'` to keep one level.

```sql
-- Units
SELECT
    u.unit_id,
    u.name,
    u.level,
    count(*) AS works,
    count(*) FILTER (WHERE wu.is_direct) AS direct,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM work_units wu
JOIN dim_units u USING (unit_id)
LEFT JOIN work_metrics m USING (work_id)
GROUP BY ALL
ORDER BY works DESC, u.unit_id;
```

One unit by year. Replace the unit id. The same join restricts any other example of this guide to a unit: add `JOIN work_units wu USING (work_id)` and `WHERE wu.unit_id = '...'`.

```sql
-- One unit by year
SELECT
    w.publication_year AS year,
    count(*) AS works,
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

Several units together, each work once. Here, the units directly below that one.

```sql
-- Several units together
SELECT
    count(*) AS works,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM (
    SELECT DISTINCT wu.work_id
    FROM work_units wu
    JOIN dim_units u USING (unit_id)
    WHERE u.parent_id = '{{unit_id}}'
) x
LEFT JOIN work_metrics m USING (work_id);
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

Rows of the file by unit, matched or not. A unit with a low share is under-reported here.

```sql
-- Unmatched publications by unit
SELECT
    u.unit_id,
    u.name,
    coalesce(m.matched, 0) AS matched,
    coalesce(x.unmatched, 0) AS unmatched,
    100.0 * coalesce(m.matched, 0)
        / (coalesce(m.matched, 0) + coalesce(x.unmatched, 0)) AS pct_matched
FROM dim_units u
LEFT JOIN (
    SELECT unit_id, count(*) AS matched FROM work_units WHERE is_direct GROUP BY unit_id
) m USING (unit_id)
LEFT JOIN (
    SELECT unit_id, count(*) AS unmatched FROM work_units_unmatched GROUP BY unit_id
) x USING (unit_id)
WHERE m.matched IS NOT NULL OR x.unmatched IS NOT NULL
ORDER BY unmatched DESC, u.unit_id;
```

