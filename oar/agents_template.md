# {{title}}

{{selection}}, OpenAlex snapshot {{snapshot}}: {{works_summary}}

A DuckDB database for bibliometric questions, the ones a research office asks of InCites: output, citation impact against the field, collaboration, open access.

- The selection's works with their full record: title, abstract, authors, affiliations, funders, open access, topics.
- {{world_summary}}
- The citations the selection received and the references it made, not those between other works.
{{units_inside}}
Open it read-only: `duckdb -readonly {{title}}`, or `duckdb.connect("{{title}}", read_only=True)` in Python. It needs DuckDB {{duckdb_version}} or newer. "Trying to read a database file with version number …" means DuckDB is too old, not that the file is broken: `pip install -U duckdb`, or [duckdb.org](https://duckdb.org/install). The command line and Python are separate installs.

{{units_which}}## How to answer

- Start from the closest [example](#examples) and keep its rules. Names in quotes below are examples. Their results, printed under them, are a check on your setup.
- Show the SQL and its result. Name the snapshot, the works covered (every work, publications, or scored papers){{units_assistant}}.
- "Last year" is the last complete year. The snapshot's own year is partial and its papers had little time to be cited. A later year is a mistake in OpenAlex.
- Impact covers scored papers only, {{scored_share}} of the selection. Unscored does not mean not research: often the metadata is incomplete or the venue is outside OAM's list. Report that share as coverage, not quality.

It cannot answer:

- Journal impact factors: not computed, in line with DORA.
{{units_limit}}
- Titles or authors of other universities' papers, and citations between them.
- Another citation window or self-citation rule, because scores are stored. {{analysis}}

## Rules

**Selection.** {{selection_rule}}

**Which count of papers.** Three counts, far apart; "Publications by year" shows them side by side.

| Question | Count |
|---|---|
| How many papers or publications | Publications: `type NOT IN (...)` as in "Publications by year", which leaves out datasets, software, peer reviews and the like. A work with no type is left out too |
| Shares of output: open access, collaboration, funders, topics | Every work, `count(*)`, or publications. Say which |
| Citations or impact | Scored papers, `count(ncs)` |

A preprint and its article are often two works. For a peer, a country or the world, filter `works_attrs.work_type`, the type in the snapshot. `works.type` is the API's, so the selection's count moves a little between the two: in a comparison, read every side from `works_attrs`.

**Scores.** `ncs` and the top-share flags are NULL for a paper with no score, and averages skip NULL.

- Scored papers: `count(ncs)`, never `count(*)` or a filter on `cohort_is_reliable`.
- PPtop10: `100 * avg(is_in_top_10_percent::INT)`. Ties at the threshold all count, so the world is a little above 10%. InCites also splits by document type, so its figure differs.
- Fractional counting: `weighted_avg(value, 1.0 / institutions_distinct_count)`.
- Percentile: 0 to 1, 1 the most cited. InCites reads it the other way: `1 - citation_normalized_percentile`.
- `work_metrics.citations` exists for every in-scope paper, scored or not.

**Two columns for one thing.** Use the first.

| | Use | Not |
|---|---|---|
| Year, subfield, conference flag | `works.publication_year`, `subfield`, `is_proceedings` | the `api_` columns, kept to show drift |
| Citations behind a score | `work_metrics.citations` | `works.cited_by_count`, `work_counts_by_year`: live API counts |
| Open access of the selection | `works.oa_status` | `works_attrs.oa_status`: the snapshot, for the world |
| Top 10%, normalised score | `is_in_top_10_percent`, `ncs` | the `openalex_` columns: OpenAlex's own indicators |

**Ids** are numbers: `https://openalex.org/W2741809807` is `2741809807`, and the same for `I`, `A`, `S`, `F`, `T`, `G`.

**Names.** Find the id first, then filter on it. An institution, a funder or a unit may be recorded in its own language or under its full name, and an acronym often finds nothing. No row means another spelling, not zero: try a shorter part, or the other language. `strip_accents(display_name) ILIKE '%...%'` ignores accents. One funder can be several rows of `dim_funders`, for instance one per programme: take all its ids and count `DISTINCT work_id`, never the sum.

**Authors.** `author_id` is NULL on some authorships: filter `author_id IS NOT NULL` before grouping, or they merge into one very productive person. `work_authors` includes co-authors from elsewhere: for one institution's authors, join `work_author_institutions` on `work_id` and `author_position` and filter `institution_id`. Group by `author_id`, not name. OpenAlex can give one person two ids, or two people one: check with "Find an author", and do not rank people.

**Collaboration** counts the institutions OpenAlex lists. A lab and its university count as two.

**Speed.** {{speed}}

## How the tables fit together

{{groups}}

Joins. The key on the right is unique, so a join from left to right never multiplies rows. The other way it does: count `DISTINCT work_id`.

{{joins}}

## Examples

A query about this selection should reproduce these. Results longer than 12 rows show the first 4.

| Question | Example |
|---|---|
| Publications, works, scored papers | Publications by year |
| Citation impact, normalised impact (world = 1), % cited, top 10% and 1%, hot papers, percentile | Impact by year |
| Times cited, with and without self-citations | Times cited |
| Cited by whom, and when | Who cites the selection, Citations by year |
| Impact relative to the world (world = 1) | Impact relative to the world |
| Co-authors and partner institutions | Partners |
| International, domestic, industry | Collaboration by year |
| World, country, peer | Compare with a peer, a country and the world; Compare universities over several years |

```sql
-- Output by type
SELECT w.type, count(*) AS works, count(*) FILTER (WHERE w.in_scope) AS in_scope,
       count(m.ncs) AS scored
FROM works w
LEFT JOIN work_metrics m USING (work_id)
WHERE w.in_selection
GROUP BY w.type
ORDER BY works DESC;
```

```sql
-- Publications by year
SELECT w.publication_year AS year, count(*) AS works,
       count(*) FILTER (WHERE w.type NOT IN (
           'dataset', 'software', 'peer-review', 'erratum', 'retraction', 'paratext',
           'supplementary-materials', 'standard')) AS publications,
       count(m.ncs) AS scored
FROM works w
LEFT JOIN work_metrics m USING (work_id)
WHERE w.in_selection
GROUP BY w.publication_year
ORDER BY year DESC;
```

`papers` is every work. The other columns are scored papers only. `hot` is the top 0.1% of the cohort, with at least one citation.

```sql
-- Impact by year
SELECT
    w.publication_year AS year,
    count(*) AS papers,
    count(m.ncs) AS scored,
    sum(m.citations) FILTER (WHERE m.ncs IS NOT NULL) AS citations,
    avg(m.citations) FILTER (WHERE m.ncs IS NOT NULL) AS citations_per_paper,
    avg(m.ncs) AS mncs,
    100 * avg((m.citations > 0)::INT) FILTER (WHERE m.ncs IS NOT NULL) AS pct_cited,
    count(*) FILTER (WHERE m.ncs IS NOT NULL AND m.is_in_top_10_percent) AS p_top10,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10,
    count(*) FILTER (WHERE m.ncs IS NOT NULL AND m.is_in_top_1_percent) AS p_top1,
    100 * avg(m.is_in_top_1_percent::INT) AS pp_top1,
    count(*) FILTER (WHERE m.ncs IS NOT NULL AND m.citations >= 1
                     AND m.citation_normalized_percentile >= 0.999) AS hot,
    avg(m.citation_normalized_percentile) AS percentile
FROM works w
LEFT JOIN work_metrics m USING (work_id)
WHERE w.in_selection
GROUP BY w.publication_year
ORDER BY year DESC;
```

```sql
-- Most cited papers
SELECT w.publication_year AS year, w.title, m.citations, m.ncs,
       m.is_in_top_10_percent AS top10
FROM works w
JOIN work_metrics m USING (work_id)
WHERE w.in_selection AND m.ncs IS NOT NULL
ORDER BY m.citations DESC, w.work_id
LIMIT 20;
```

A university often has several rows, its hospital or a lab among them: take the one of type `education` with the plain name.

```sql
-- Find an institution
SELECT institution_id, display_name, country_code, type
FROM dim_institutions
WHERE display_name ILIKE '%Zurich%'
ORDER BY display_name
LIMIT 20;
```

Replace the years, the institution id and the country code. Add a line to `sets` for another peer. The world is every work, so it is counted from `works_attrs` and `work_metrics` directly.

```sql
-- Compare with a peer, a country and the world
WITH sets AS (
    SELECT 'selection' AS name, work_id FROM entity_works
    UNION ALL
    SELECT DISTINCT 'ETH Zurich', work_id
    FROM work_institutions
    WHERE institution_id = 35440088
    UNION ALL
    SELECT DISTINCT 'Switzerland', wi.work_id
    FROM work_institutions wi
    JOIN dim_institutions di USING (institution_id)
    WHERE di.country_code = 'CH' AND wi.is_direct
),
world_papers AS (
    SELECT publication_year, count(*) AS papers,
           count(*) FILTER (WHERE work_type NOT IN (
               'dataset', 'software', 'peer-review', 'erratum', 'retraction', 'paratext',
               'supplementary-materials', 'standard')) AS publications
    FROM works_attrs
    GROUP BY publication_year
),
world_scores AS (
    SELECT publication_year, count(ncs) AS scored,
           sum(citations) FILTER (WHERE ncs IS NOT NULL) AS citations,
           avg(ncs) AS mncs, 100 * avg(is_in_top_10_percent::INT) AS pp_top10
    FROM work_metrics
    GROUP BY publication_year
)
SELECT a.publication_year AS year, s.name, count(*) AS papers,
       count(*) FILTER (WHERE a.work_type NOT IN (
           'dataset', 'software', 'peer-review', 'erratum', 'retraction', 'paratext',
           'supplementary-materials', 'standard')) AS publications,
       count(m.ncs) AS scored,
       sum(m.citations) FILTER (WHERE m.ncs IS NOT NULL) AS citations,
       avg(m.ncs) AS mncs, 100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM sets s
JOIN works_attrs a USING (work_id)
LEFT JOIN work_metrics m USING (work_id)
WHERE a.publication_year BETWEEN 2020 AND 2024
GROUP BY ALL
UNION ALL
SELECT p.publication_year, 'world', p.papers, p.publications, coalesce(s.scored, 0),
       s.citations, s.mncs, s.pp_top10
FROM world_papers p
LEFT JOIN world_scores s USING (publication_year)
WHERE p.publication_year BETWEEN 2020 AND 2024
ORDER BY year DESC, name;
```

One row per university. The ids are ETH Zurich, the Massachusetts Institute of Technology and Delft University of Technology. `pp_top10_frac` weights a shared paper by one over its institutions, the fairer figure when some collaborate more than others.

```sql
-- Compare universities over several years
WITH sets AS (
    SELECT 'selection' AS name, work_id FROM entity_works
    UNION ALL
    SELECT DISTINCT di.display_name, wi.work_id
    FROM work_institutions wi
    JOIN dim_institutions di USING (institution_id)
    WHERE wi.institution_id IN (35440088, 63966007, 98358874)
)
SELECT s.name, count(*) AS papers,
       count(*) FILTER (WHERE a.work_type NOT IN (
           'dataset', 'software', 'peer-review', 'erratum', 'retraction', 'paratext',
           'supplementary-materials', 'standard')) AS publications,
       count(m.ncs) AS scored,
       avg(m.ncs) AS mncs,
       100 * avg(m.is_in_top_10_percent::INT) AS pp_top10,
       100 * weighted_avg(m.is_in_top_10_percent::INT,
                          1.0 / m.institutions_distinct_count) AS pp_top10_frac
FROM sets s
JOIN works_attrs a USING (work_id)
LEFT JOIN work_metrics m USING (work_id)
WHERE a.publication_year BETWEEN 2020 AND 2024
GROUP BY s.name
ORDER BY pp_top10 DESC, s.name;
```

A paper with four institutions counts as a quarter. A work with no score takes its weight from `work_collab.n_inst`. The collaboration shares use every paper.

```sql
-- Fractional counting
WITH weights AS (
    SELECT m.ncs, m.citations, m.is_in_top_10_percent, c.n_inst, c.n_countries,
           coalesce(1.0 / nullif(m.institutions_distinct_count, 0),
                    1.0 / nullif(c.n_inst, 0)) AS weight
    FROM works w
    LEFT JOIN work_metrics m USING (work_id)
    LEFT JOIN work_collab c USING (work_id)
    WHERE w.in_selection
)
SELECT
    weighted_avg(ncs, weight) AS mncs_frac,
    sum(citations * weight) FILTER (WHERE ncs IS NOT NULL) AS citations_frac,
    100 * weighted_avg(is_in_top_10_percent::INT, weight) AS pp_top10_frac,
    100.0 * sum(weight) FILTER (WHERE n_countries >= 2) / sum(weight) AS pp_international_frac,
    100.0 * sum(weight) FILTER (WHERE n_inst = 1) / sum(weight) AS pp_single_institution_frac
FROM weights;
```

Mean citations of the scored papers over the world's in the same year. `irw_frac` divides the weighted means.

```sql
-- Impact relative to the world
WITH world AS (
    SELECT publication_year, avg(citations) AS mean_citations,
           sum(citations * 1.0 / institutions_distinct_count)
               / sum(1.0 / institutions_distinct_count) AS mean_citations_frac
    FROM work_metrics
    WHERE ncs IS NOT NULL
    GROUP BY publication_year
)
SELECT
    m.publication_year AS year,
    avg(m.citations) / any_value(w.mean_citations) AS irw,
    weighted_avg(m.citations, 1.0 / m.institutions_distinct_count)
        / any_value(w.mean_citations_frac) AS irw_frac
FROM entity_works e
JOIN work_metrics m USING (work_id)
JOIN world w ON w.publication_year = m.publication_year
WHERE m.ncs IS NOT NULL
GROUP BY m.publication_year
ORDER BY year DESC;
```

```sql
-- h-index
SELECT max(rk) FILTER (WHERE citations >= rk) AS h_index
FROM (
    SELECT row_number() OVER (ORDER BY m.citations DESC, m.work_id) AS rk, m.citations
    FROM work_metrics m
    JOIN entity_works e USING (work_id)
    WHERE m.ncs IS NOT NULL
);
```

From direct affiliations. International is two or more countries, domestic two or more institutions in one country, industry any institution of type `company`. A paper can be international and with industry: the columns are not a partition.

```sql
-- Collaboration by year
SELECT
    w.publication_year AS year,
    count(*) AS papers,
    count(*) FILTER (WHERE c.n_countries >= 2) AS international,
    count(*) FILTER (WHERE c.n_inst >= 2 AND c.n_countries = 1) AS domestic,
    count(*) FILTER (WHERE c.n_inst = 1) AS single_institution,
    count(*) FILTER (WHERE c.has_industry) AS industry
FROM works w
LEFT JOIN work_collab c USING (work_id)
WHERE w.in_selection
GROUP BY w.publication_year
ORDER BY year DESC;
```

The first rows are the selection itself. `works` is the co-publications, `coauthors` the distinct authors on that institution's side.

```sql
-- Partners
SELECT di.display_name, di.country_code, count(DISTINCT wi.work_id) AS works,
       count(DISTINCT a.author_id) AS coauthors
FROM work_institutions wi
JOIN entity_works e USING (work_id)
JOIN dim_institutions di USING (institution_id)
LEFT JOIN work_author_institutions a
    ON a.work_id = wi.work_id AND a.institution_id = wi.institution_id
WHERE wi.is_direct
GROUP BY ALL
ORDER BY works DESC, di.display_name
LIMIT 20;
```

`main_institution` is the most frequent affiliation on these works and tells namesakes apart. Several rows with the same name and institution can be one person: take their ids together and count `DISTINCT work_id`.

```sql
-- Find an author
SELECT a.author_id, mode(a.author_name) AS author_name,
       mode(di.display_name) AS main_institution,
       count(DISTINCT a.work_id) AS works,
       min(w.publication_year) AS first_year, max(w.publication_year) AS last_year
FROM work_authors a
JOIN works w USING (work_id)
LEFT JOIN work_author_institutions i
    ON i.work_id = a.work_id AND i.author_position = a.author_position
LEFT JOIN dim_institutions di USING (institution_id)
WHERE w.in_selection
  AND a.author_id IS NOT NULL
  AND a.author_name ILIKE '%Smith%'
GROUP BY a.author_id
ORDER BY works DESC, a.author_id
LIMIT 20;
```

```sql
-- Find a funder
SELECT f.funder_id, f.display_name, f.country_code, count(*) AS works
FROM work_funders wf
JOIN works w USING (work_id)
JOIN dim_funders f USING (funder_id)
WHERE w.in_selection AND f.display_name ILIKE '%European Research Council%'
GROUP BY ALL
ORDER BY works DESC, f.funder_id;
```

Those rows as one funder. A paper that names two of them counts once.

```sql
-- Works of a funder
SELECT count(DISTINCT w.work_id) AS works, count(DISTINCT m.work_id) AS scored
FROM work_funders wf
JOIN works w USING (work_id)
JOIN dim_funders f USING (funder_id)
LEFT JOIN work_metrics m ON m.work_id = w.work_id AND m.ncs IS NOT NULL
WHERE w.in_selection AND f.display_name ILIKE '%European Research Council%';
```

`oa_status` is exclusive, so gold (diamond included), hybrid, green, bronze (free to read) and closed add up to `papers`. The repository columns are a second reading: a repository copy, whatever the status, by version.

```sql
-- Open access by year
SELECT
    w.publication_year AS year,
    count(*) AS papers,
    count(*) FILTER (WHERE w.oa_status IN ('gold', 'diamond')) AS gold,
    count(*) FILTER (WHERE w.oa_status = 'hybrid') AS hybrid,
    count(*) FILTER (WHERE w.oa_status = 'green') AS green,
    count(*) FILTER (WHERE w.oa_status = 'bronze') AS bronze,
    count(*) FILTER (WHERE w.oa_status = 'closed') AS closed,
    count(*) FILTER (WHERE l.repository) AS repository,
    count(*) FILTER (WHERE l.submitted) AS repository_submitted,
    count(*) FILTER (WHERE l.accepted) AS repository_accepted,
    count(*) FILTER (WHERE l.published) AS repository_published
FROM works w
LEFT JOIN (
    SELECT work_id, true AS repository,
           bool_or(version = 'submittedVersion') AS submitted,
           bool_or(version = 'acceptedVersion') AS accepted,
           bool_or(version = 'publishedVersion') AS published
    FROM work_locations
    WHERE source_type = 'repository'
    GROUP BY work_id
) l USING (work_id)
WHERE w.in_selection
GROUP BY w.publication_year
ORDER BY year DESC;
```

An author self-citation is two works that share an author, an institutional one a selected work citing a selected work. Leaving them out here does not change the scores.

```sql
-- Times cited
SELECT
    count(*) AS citations,
    count(*) FILTER (WHERE NOT is_author_self_citation) AS without_author_self,
    count(*) FILTER (WHERE NOT citing_in_entity) AS without_institutional_self,
    100.0 * avg(citing_in_entity::INT) AS institutional_self_pct,
    100.0 * avg(is_author_self_citation::INT) AS author_self_pct
FROM citations_received;
```

By country of the citing work's direct affiliations. A citing work with no institution is absent. Group by `di.display_name` for institutions.

```sql
-- Who cites the selection
SELECT di.country_code, count(*) AS citations
FROM citations_received c
JOIN work_institutions wi ON wi.work_id = c.citing_id AND wi.is_direct
JOIN dim_institutions di USING (institution_id)
GROUP BY di.country_code
ORDER BY citations DESC, di.country_code;
```

```sql
-- Citations by year
SELECT citing_year AS year, count(*) AS citations
FROM citations_received
GROUP BY citing_year
ORDER BY year DESC;
```

`expected` is the cohort mean, which `ncs` divides by. `top10_at` is where the top 10% starts.

```sql
-- Cohort thresholds
SELECT m.work_id, m.publication_year AS year, m.citations,
       s.mean_citations AS expected, s.p90 AS top10_at
FROM work_metrics m
JOIN entity_works e USING (work_id)
JOIN cohort_stats s
    ON s.publication_year = m.publication_year
   AND s.subfield = m.subfield
   AND s.is_proceedings IS NOT DISTINCT FROM m.is_proceedings
WHERE m.ncs IS NOT NULL
ORDER BY m.citations DESC, m.work_id;
```

{{units}}## Where the data comes from, and what is scored

Scores, the work set and the world tables: [OAM](https://github.com/epfl-p-data/OpenAlexImpactMetrics) {{oam_version}}, OpenAlex snapshot {{snapshot}}, CC0. Text, authors, affiliations, topics, goals, awards and open-access locations: the OpenAlex API, fetched between {{fetched_from}} and {{fetched_to}}, under the OpenAlex licence. Built by OAR (OpenAlex Reporting).

{{counts}} {{links}}

The selection is every work OpenAlex attributes to it, whatever its type. OAM compares a paper with its cohort: same publication year, subfield, and kind of venue, journal or conference. It covers peer-reviewed research, about 13% of OpenAlex. A work out of its scope has no row in `work_metrics`. A work in scope whose cohort has fewer than 500 works has a row and its citations, with NULL scores. {{scope_counts}}

`works.in_scope` says whether a work passed, and `works.excluded_because` lists the rules it failed:

- `not_english`: the language OpenAlex gives is not English.
- `no_authorship`: no author listed.
- `no_subfield`: no subfield, so no cohort.
- `no_references`: OpenAlex lists none, usually missing metadata.
- `not_core_or_proceedings`: neither a core journal, as OpenAlex flags it, nor proceedings. Repositories, preprint servers, data archives and book publishers fall here.
- `retracted`.
- `paratext`: front matter, a table of contents, a cover.

`alone` counts the works that fail only that rule, which would be scored without it.

```sql
-- Why papers are not scored
SELECT reason, count(*) AS works,
       count(*) FILTER (WHERE len(excluded_because) = 1) AS alone
FROM works, unnest(excluded_because) AS u(reason)
WHERE in_selection
GROUP BY reason
ORDER BY works DESC;
```

## Tables

`work_id` and the other ids are OpenAlex ids as numbers. A column whose name says it all is only listed.

{{tables}}

{{world_note}}
