# {{title}}

How to query this database. The text is the same for every OAR database; the numbers were read from this file.

Open it with DuckDB {{duckdb_version}} or newer, read-only: `duckdb -readonly {{title}}`, or `duckdb.connect(path, read_only=True)` in Python. An older DuckDB cannot read the file. Nothing else is needed: no OAR, no OAM, no network. The indicator queries are stored in the file as macros.

## Where the data comes from

The selection is `{{selection}}`.
The scores, the work set and the world tables come from [OAM](https://github.com/epfl-p-data/OpenAlexImpactMetrics) {{oam_version}}, OpenAlex snapshot {{snapshot}}.
OAM compares each in-scope paper with papers of the same subfield, the same publication year and the same kind of venue, journal or conference, and stores the normalised citation score and the top-10% and top-1% flags. OAM covers peer-reviewed research, about 13% of OpenAlex, which is why scored papers are fewer than all papers.

Titles, abstracts, author names, affiliations, topics, keywords, sustainable-development goals, awards and open-access locations come from the OpenAlex API, fetched between {{fetched_from}} and {{fetched_to}}.

{{analysis}}

OAM's data is released under CC0. Say which snapshot you used. The descriptive fields stay under the OpenAlex licence. This database was built by OAR (OpenAlex Reporting).

{{counts}}

The citation links are required. Install OAM with `oam.download(edges=True)`, which fetches them beside the scores. `oam.download()` without that argument leaves them out, and the build stops.

{{links}}

## Which papers are here, and which are scored

The selection is every work OpenAlex attributes to it in the snapshot, whatever its type: articles, but also preprints, datasets, software, book chapters, peer reviews and errata. Each has one row in `works` and in `entity_works`, with its metadata, authors, affiliations, funders, open access and the API citation count.

OAM scores a work only when it passes all of its scope rules. A work that fails one has no row in `work_metrics`, so every score is NULL after a `LEFT JOIN`. `works.in_scope` says whether it passed, and `works.excluded_because` lists the rules it failed, empty when it passed:

| Reason | Meaning |
|---|---|
| `not_english` | The language OpenAlex gives is not English. |
| `no_authorship` | No author is listed. |
| `no_subfield` | OpenAlex gives no subfield, so there is no cohort to compare with. |
| `no_references` | OpenAlex lists no references. This is usually missing metadata, not a paper without references. |
| `not_core_or_proceedings` | The venue is neither a core journal, as OpenAlex flags it, nor conference proceedings. Repositories, preprint servers, data archives and book publishers fall here. |
| `retracted` | The work is retracted. |
| `paratext` | Front matter, a table of contents, a cover. |

An in-scope work in a cohort of fewer than 500 works has a `work_metrics` row and its raw citation count, but its scores are NULL as well.

{{scope_counts}}

A work can fail several rules. The first column counts every work a rule excludes; the second counts the works excluded by that rule alone, which are the ones that would be scored if only that rule were relaxed.

{{scope_reasons}}

Types of the works outside the scope:

{{scope_types}}

What this means for a report:

- `P_all` and `count(*)` count every type. For a figure called "publications", say which types it includes, or filter on `works.type`. Datasets, software, peer reviews and errata are rarely counted as publications.
- A preprint and the article it became are often two works in OpenAlex, so counting both counts one piece of research twice.
- Out of scope is not the same as not research. A work excluded only for `no_references` or `not_core_or_proceedings` is often a real paper with incomplete metadata or a venue outside the core list. Report the scored share as coverage, not as quality.
- Open access, collaboration, funders, topics and sustainable-development goals do not depend on a score, so they can use every work. Say whether a figure covers all works or only scored ones.

```sql
-- Output by type, and how much of each type is scored
SELECT w.type, count(*) AS works, count(m.ncs) AS scored
FROM works w
LEFT JOIN work_metrics m USING (work_id)
GROUP BY w.type
ORDER BY works DESC;

-- Publications by year, without data, software, reviews of other papers and corrections
SELECT publication_year, count(*) AS publications
FROM works
WHERE type NOT IN ('dataset', 'software', 'peer-review', 'erratum', 'retraction',
                   'paratext', 'supplementary-materials', 'standard')
GROUP BY publication_year
ORDER BY publication_year;

-- Why papers are not scored
SELECT reason, count(*) AS works
FROM works, unnest(excluded_because) AS u(reason)
GROUP BY reason
ORDER BY works DESC;
```

## Rules that keep a query right

Every id is the number OAM stores. `https://openalex.org/W2741809807` is `2741809807`, `I5124864` is `5124864`, and the same for authors (`A`), sources (`S`), funders (`F`), topics (`T`) and awards (`G`). Join on those numbers.

A score is NULL when the paper has none. That covers a paper outside OAM's scope and a paper whose cohort has fewer than 500 works. The row stays, so the paper still counts as a publication. Impact averages skip NULL on their own:

- scored papers are `count(ncs)`, never `count(*)` and never a filter on `cohort_is_reliable`
- PPtop10 is `100 * avg(is_in_top_10_percent::INT)`
- fractional counting is `weighted_avg(value, 1.0 / institutions_distinct_count)`
- the raw citation count in `work_metrics.citations` is kept for every in-scope paper, including a small cohort

When two columns describe the same thing, use the first:

| Question | Use | Not |
|---|---|---|
| Which year, subfield or conference flag | `works.publication_year`, `works.subfield`, `works.is_proceedings` | the `api_` columns, which are kept only to show drift |
| Citations behind a score | `work_metrics.citations` | `works.cited_by_count` and `work_counts_by_year`, which are the live API count |
| Open access of the selection | `works.oa_status` | `works_attrs.oa_status`, which is the snapshot value for the whole world |
| Top 10% and the normalised score | `is_in_top_10_percent`, `ncs` | the `openalex_` columns, which are OpenAlex's own indicators |

`works_attrs`, `work_institutions`, `work_metrics` and `work_collab` cover the copied world and have hundreds of millions of rows. Start from `works` or `entity_works`, or filter the world table first.

The selection's sub-units roll up to it. `entity_institutions.root_id` is the parent. A collaboration count that forgets this treats a lab and its university as two institutions. The stored indicator macros already collapse them. A peer baseline does not collapse that peer's labs.

The percentile runs from 0 to 1 with 1 as the most cited. InCites reads it the other way, so quote `1 - citation_normalized_percentile` when 0 should mean the most cited.

Cohorts are publication year, subfield, and journal or conference. They do not split by document type, so a review and an article in the same subfield and year share a cohort. The top-10% flag includes every paper tied on the threshold, which is why a world share can sit a little above 10%.

The newest publication year is incomplete: those papers have had less time to be cited. Compare a year with its own cohort, which the normalised score already does, and say that the year is partial.

## What this database does not contain

Journal impact factors are not computed. The citation window and the self-citation rule are whatever OAM was built with; this file does not recompute scores. Author lists of the citing papers are not stored: `is_author_self_citation` was computed at build time. OpenAlex knows few sub-units of a university, so a breakdown by school or lab is not available from these tables.

## Reference values

A query about this selection should reproduce these. They come from `indicators_overall()` and `indicators_by_year()`. `P_all` counts every work, of every OpenAlex type, including datasets and software, so filter on `works.type` for a publications-only count.

{{reference_values}}

## Queries

Output, scored papers, mean normalised citation score and the top-10% share by year. Full counting gives every paper weight 1.

```sql
SELECT
    w.publication_year,
    count(*) AS papers,
    count(m.ncs) AS scored,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM works w
LEFT JOIN work_metrics m USING (work_id)
GROUP BY w.publication_year
ORDER BY w.publication_year;
```

The same indicators, with collaboration and open access, are stored as macros:

```sql
SELECT publication_year, P_all, P_scored, MNCS_full, PP_top10_full
FROM indicators_by_year();

SELECT * FROM indicators_overall();
SELECT * FROM baseline_world_by_year();
SELECT * FROM baseline_country_by_year('CH');
```

Fractional top 10%. A paper with four institutions counts as a quarter.

```sql
SELECT
    w.publication_year,
    100 * weighted_avg(m.is_in_top_10_percent::INT, 1.0 / m.institutions_distinct_count) AS pp_top10_frac
FROM works w
JOIN work_metrics m USING (work_id)
WHERE m.ncs IS NOT NULL
GROUP BY w.publication_year
ORDER BY w.publication_year;
```

h-index of the scored papers:

```sql
SELECT max(rk) AS h_index
FROM (
    SELECT row_number() OVER (ORDER BY citations DESC) AS rk, citations
    FROM work_metrics
    WHERE work_id IN (SELECT work_id FROM entity_works) AND ncs IS NOT NULL
)
WHERE citations >= rk;
```

Who the selection publishes with. Sub-units of the selection are removed.

```sql
WITH lineage AS (
    SELECT institution_id, min(root_id) AS root_id
    FROM entity_institutions GROUP BY institution_id
),
direct AS (
    SELECT d.work_id,
           coalesce(l.root_id, d.institution_id) AS institution_id
    FROM entity_direct d
    LEFT JOIN lineage l USING (institution_id)
)
SELECT di.display_name, di.country_code, count(DISTINCT d.work_id) AS works
FROM direct d
JOIN dim_institutions di USING (institution_id)
WHERE d.institution_id NOT IN (SELECT root_id FROM lineage)
GROUP BY 1, 2
ORDER BY works DESC
LIMIT 20;
```

Countries citing the selection, citations by year, and the two self-citation shares. The build requires the citation links, so these tables are filled.

```sql
SELECT di.country_code, count(*) AS citations
FROM citations_received c
JOIN work_institutions wi ON wi.work_id = c.citing_id AND wi.is_direct
JOIN dim_institutions di USING (institution_id)
GROUP BY 1
ORDER BY citations DESC;

SELECT citing_year, count(*) AS citations
FROM citations_received
GROUP BY 1
ORDER BY 1;

SELECT
    100.0 * avg(citing_in_entity::INT) AS institutional_self_pct,
    100.0 * avg(is_author_self_citation::INT) AS author_self_pct
FROM citations_received;
```

Expected citations and the top-10% threshold of a paper's cohort:

```sql
SELECT m.work_id, m.citations, s.mean_citations AS expected, s.p90 AS top10_at
FROM work_metrics m
JOIN entity_works e USING (work_id)
JOIN cohort_stats s
  ON s.publication_year = m.publication_year
 AND s.subfield = m.subfield
 AND s.is_proceedings IS NOT DISTINCT FROM m.is_proceedings
WHERE m.ncs IS NOT NULL;
```

## Tables

{{tables}}

{{world_note}}
