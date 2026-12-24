<!-- Written by OAR for epfl-2026-10-14.duckdb. oar.doc() and the next build replace this file: keep your own notes elsewhere. -->

# epfl-2026-10-14.duckdb

École Polytechnique Fédérale de Lausanne (I5124864), OpenAlex snapshot 2026-10-14: 148,555 works, 96,201 of them scored.

A DuckDB database for bibliometric questions, the ones a research office asks of InCites: output, citation impact against the field, collaboration, open access.

- The selection's works with their full record: title, abstract, authors, affiliations, funders, open access, topics.
- Every other work in OpenAlex, 464,765,485 of them, with its year, field, institutions and score, but no title or authors, for comparisons.
- The citations the selection received and the references it made, not those between other works.

Open it read-only: `duckdb -readonly epfl-2026-10-14.duckdb`, or `duckdb.connect("epfl-2026-10-14.duckdb", read_only=True)` in Python. It needs DuckDB 2.0 or newer. "Trying to read a database file with version number …" means DuckDB is too old, not that the file is broken: `pip install -U duckdb`, or [duckdb.org](https://duckdb.org/install). The command line and Python are separate installs.

## How to answer

- Start from the closest [example](#examples) and keep its rules. Names in quotes below are examples. Their results, printed under them, are a check on your setup.
- Show the SQL and its result. Name the snapshot, the works covered (every work, publications, or scored papers).
- "Last year" is the last complete year. The snapshot's own year is partial and its papers had little time to be cited. A later year is a mistake in OpenAlex.
- Impact covers scored papers only, 65% of the selection. Unscored does not mean not research: often the metadata is incomplete or the venue is outside OAM's list. Report that share as coverage, not quality.

It cannot answer:

- Journal impact factors: not computed, in line with DORA.
- A breakdown by school or lab. OpenAlex knows few units of a university.
- Titles or authors of other universities' papers, and citations between them.
- Another citation window or self-citation rule, because scores are stored. OAM counted every citation up to the snapshot, with author self-citations included in the scores.

## Rules

**Selection.** The rows of `entity_works`, or of `works` with `in_selection`. Here that is every row of `works`. Keep the filter all the same: a database built with unit files also has works from outside the selection.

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

**Speed.** `works_attrs`, `work_institutions`, `work_metrics` and `work_collab` cover the world, up to hundreds of millions of rows. Start from `works` or `entity_works`, or filter the world table first.

## How the tables fit together

| Group | Rows | Tables |
|---|---|---|
| This file | What was built, and when | `build_info` |
| The works | One row per work. `works` has the full record, `entity_works` only the ids of the selection | `works`, `entity_works` |
| Details of those works | Several rows per work | `work_authors`, `work_author_institutions`, `work_locations`, `work_funders`, `work_awards`, `work_topics`, `work_keywords`, `work_sdgs`, `work_counts_by_year` |
| Scores and the world | Every work of OpenAlex, the selection included, with no title | `work_metrics`, `works_attrs`, `work_institutions`, `work_collab`, `work_funders_world`, `cohort_stats` |
| Citations | One row per citing and cited work, for the selection only | `citations_received`, `references_made` |
| Names | The name behind an id | `dim_institutions`, `dim_funders`, `dim_sources`, `dim_topics` |

Joins. The key on the right is unique, so a join from left to right never multiplies rows. The other way it does: count `DISTINCT work_id`.

- `works`, `entity_works`, `works_attrs` → `work_metrics` on `work_id`. `LEFT JOIN`: a work outside OAM's scope has no row
- `works`, `entity_works`, `works_attrs` → `work_collab` on `work_id`. `LEFT JOIN`: a work with no institution has no row
- `works`, `entity_works`, `work_metrics`, `work_institutions`, `work_funders_world` → `works_attrs` on `work_id`
- `entity_works`, `work_authors`, `work_author_institutions`, `work_locations`, `work_funders`, `work_awards`, `work_topics`, `work_keywords`, `work_sdgs`, `work_counts_by_year` → `works` on `work_id`
- `work_author_institutions` → `work_authors` on `work_id, author_position`. Both columns, or every author gets every institution of the paper
- `work_institutions`, `work_author_institutions` → `dim_institutions` on `institution_id`
- `work_funders`, `work_awards`, `work_funders_world` → `dim_funders` on `funder_id`
- `works`, `works_attrs`, `work_locations` → `dim_sources` on `source_id`. `LEFT JOIN`: a work can have no source
- `works`, `works_attrs`, `work_metrics` → `dim_topics.subfield_id` on `subfield`. The names differ, so `USING` does not work
- `work_topics` → `dim_topics` on `subfield_id`
- `work_metrics` → `cohort_stats` on `publication_year, subfield, is_proceedings`. `IS NOT DISTINCT FROM` for `is_proceedings`, which can be NULL
- `citations_received` → `works.work_id` on `cited_id`. The selected work
- `citations_received` → `works_attrs.work_id` on `citing_id`. The citing work, most often not in `works`
- `references_made` → `works.work_id` on `citing_id`. The selected work
- `references_made` → `works_attrs.work_id` on `cited_id`. `LEFT JOIN`: the cited work, most often not in `works`, and a few are not in the snapshot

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

| type | works | in_scope | scored |
|---|---:|---:|---:|
| article | 89,377 | 72,960 | 72,457 |
| conference-paper | 26,818 | 19,787 | 18,717 |
| preprint | 7,908 | 238 | 235 |
| book-chapter | 6,523 | 1,692 | 1,674 |

first 4 of 25 rows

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

| year | works | publications | scored |
|---:|---:|---:|---:|
| 2029 | 1 | 1 | 0 |
| 2028 | 1 | 0 | 0 |
| 2026 | 7,739 | 5,975 | 2,369 |
| 2025 | 8,026 | 6,975 | 4,131 |

first 4 of 81 rows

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

| year | papers | scored | citations | citations_per_paper | mncs | pct_cited | p_top10 | pp_top10 | p_top1 | pp_top1 | hot | percentile |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2029 | 1 | 0 | — | — | — | — | 0 | — | 0 | — | 0 | — |
| 2028 | 1 | 0 | — | — | — | — | 0 | — | 0 | — | 0 | — |
| 2026 | 7,739 | 2,369 | 2,930 | 1.24 | 2.33 | 36.85 | 661 | 27.90 | 98 | 4.14 | 16 | 0.57 |
| 2025 | 8,026 | 4,131 | 26,887 | 6.51 | 1.88 | 75.99 | 880 | 21.30 | 134 | 3.24 | 22 | 0.60 |

first 4 of 81 rows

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

| year | title | citations | ncs | top10 |
|---:|---|---:|---:|---|
| 2011 | Hallmarks of Cancer: The Next Generation | 53,019 | 947.65 | true |
| 1991 | A low-cost, high-efficiency solar cell based on dye-sensitized colloidal TiO2 films | 25,181 | 441.81 | true |
| 2009 | QUANTUM ESPRESSO: a modular and open-source software project for quantum simulations of materials | 24,971 | 783.68 | true |
| 2003 | Geant4—a simulation toolkit | 18,154 | 627.82 | true |

first 4 of 20 rows

A university often has several rows, its hospital or a lab among them: take the one of type `education` with the plain name.

```sql
-- Find an institution
SELECT institution_id, display_name, country_code, type
FROM dim_institutions
WHERE display_name ILIKE '%Zurich%'
ORDER BY display_name
LIMIT 20;
```

| institution_id | display_name | country_code | type |
|---:|---|---|---|
| 4210119586 | Center for Pediatric Endocrinology Zurich | CH | facility |
| 4210136130 | Department of Health Canton of Zurich | CH | government |
| 35440088 | ETH Zurich | CH | education |
| 4405257037 | Functional Genomics Center Zurich | CH | facility |

first 4 of 18 rows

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

| year | name | papers | publications | scored | citations | mncs | pp_top10 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 2024 | ETH Zurich | 15,052 | 13,186 | 8,223 | 109,706 | 2.05 | 24.43 |
| 2024 | Switzerland | 93,351 | 84,675 | 47,819 | 535,923 | 1.73 | 19.57 |
| 2024 | selection | 7,982 | 6,915 | 4,457 | 58,542 | 1.83 | 21.11 |
| 2024 | world | 26,822,976 | 13,220,256 | 3,299,088 | 23,303,402 | 1.00 | 10.80 |

first 4 of 20 rows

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

| name | papers | publications | scored | mncs | pp_top10 | pp_top10_frac |
|---|---:|---:|---:|---:|---:|---:|
| Massachusetts Institute of Technology | 79,964 | 72,258 | 47,323 | 2.43 | 27.06 | 21.87 |
| ETH Zurich | 71,019 | 63,049 | 42,049 | 2.07 | 24.21 | 21.69 |
| selection | 36,475 | 31,866 | 22,207 | 1.84 | 20.74 | 17.59 |
| Delft University of Technology | 43,509 | 40,150 | 28,439 | 1.47 | 17.24 | 15.08 |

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

| mncs_frac | citations_frac | pp_top10_frac | pp_international_frac | pp_single_institution_frac |
|---:|---:|---:|---:|---:|
| 1.65 | 2,150,382.41 | 18.28 | 32.48 | 59.15 |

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

| year | irw | irw_frac |
|---:|---:|---:|
| 2026 | 2.60 | 2.25 |
| 2025 | 2.00 | 1.61 |
| 2024 | 1.86 | 1.57 |
| 2023 | 1.80 | 1.65 |

first 4 of 62 rows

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

| h_index |
|---:|
| 661 |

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

| year | papers | international | domestic | single_institution | industry |
|---:|---:|---:|---:|---:|---:|
| 2029 | 1 | 1 | 0 | 0 | 0 |
| 2028 | 1 | 0 | 0 | 1 | 0 |
| 2026 | 7,739 | 5,446 | 797 | 1,496 | 1,381 |
| 2025 | 8,026 | 5,161 | 872 | 1,993 | 551 |

first 4 of 81 rows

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

| display_name | country_code | works | coauthors |
|---|---|---:|---:|
| École Polytechnique Fédérale de Lausanne | CH | 147,746 | 42,496 |
| Centre National de la Recherche Scientifique | FR | 9,266 | 11,737 |
| ETH Zurich | CH | 6,572 | 5,872 |
| University of Lausanne | CH | 5,662 | 4,543 |

first 4 of 20 rows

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

| author_id | author_name | main_institution | works | first_year | last_year |
|---:|---|---|---:|---:|---:|
| 5057736043 | Eluned Anne Smith | Rutherford Appleton Laboratory | 732 | 2011 | 2026 |
| 5038941957 | M. Smith | Imperial College London | 563 | 2012 | 2026 |
| 5107868905 | J. Smith | University of Cambridge | 283 | 2013 | 2019 |
| 5045818893 | Ian F. C. Smith | École Polytechnique Fédérale de Lausanne | 266 | 1983 | 2026 |

first 4 of 20 rows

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

| funder_id | display_name | country_code | works |
|---:|---|---|---:|
| 4320338335 | H2020 European Research Council | — | 2,677 |
| 4320334678 | European Research Council | — | 2,014 |
| 4320338352 | FP7 Ideas: European Research Council | — | 1,080 |
| 4320338453 | HORIZON EUROPE European Research Council | — | 210 |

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

| works | scored |
|---:|---:|
| 5,446 | 4,571 |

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

| year | papers | gold | hybrid | green | bronze | closed | repository | repository_submitted | repository_accepted | repository_published |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2029 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2028 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2026 | 7,739 | 1,731 | 1,347 | 4,435 | 64 | 162 | 7,232 | 5,272 | 791 | 1,502 |
| 2025 | 8,026 | 2,001 | 1,616 | 3,855 | 158 | 396 | 7,292 | 5,932 | 967 | 2,107 |

first 4 of 81 rows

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

| citations | without_author_self | without_institutional_self | institutional_self_pct | author_self_pct |
|---:|---:|---:|---:|---:|
| 5,046,441 | 4,390,771 | 4,686,961 | 7.12 | 12.99 |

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

| country_code | citations |
|---|---:|
| US | 2,764,370 |
| CN | 2,750,904 |
| FR | 1,645,115 |
| DE | 994,401 |

first 4 of 220 rows

```sql
-- Citations by year
SELECT citing_year AS year, count(*) AS citations
FROM citations_received
GROUP BY citing_year
ORDER BY year DESC;
```

| year | citations |
|---:|---:|
| 2026 | 275,709 |
| 2025 | 408,170 |
| 2024 | 406,840 |
| 2023 | 380,210 |

first 4 of 73 rows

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

| work_id | year | citations | expected | top10_at |
|---:|---:|---:|---:|---:|
| 2117692326 | 2011 | 53,019 | 55.95 | 104.00 |
| 1980216394 | 1991 | 25,181 | 56.99 | 69.50 |
| 2120145199 | 2009 | 24,971 | 31.86 | 61.00 |
| 2128158076 | 2003 | 18,154 | 28.92 | 65.00 |

first 4 of 96,201 rows

## Where the data comes from, and what is scored

Scores, the work set and the world tables: [OAM](https://github.com/epfl-p-data/OpenAlexImpactMetrics) 0.4.0, OpenAlex snapshot 2026-10-14, CC0. Text, authors, affiliations, topics, goals, awards and open-access locations: the OpenAlex API, fetched between 2026-11-03 13:10:46 and 2026-11-03 13:35:13, under the OpenAlex licence. Built by OAR (OpenAlex Reporting).

Since the snapshot, OpenAlex changed the year, subfield or venue kind of 913 works, which keep the snapshot's values, and dropped 6, which keep only what OAM has. `citations_received` has the 5,046,441 citations of the selection, and `references_made` its references.

The selection is every work OpenAlex attributes to it, whatever its type. OAM compares a paper with its cohort: same publication year, subfield, and kind of venue, journal or conference. It covers peer-reviewed research, about 13% of OpenAlex. A work out of its scope has no row in `work_metrics`. A work in scope whose cohort has fewer than 500 works has a row and its citations, with NULL scores. Of 148,555 works, 97,805 (65.8%) are in scope and 96,201 (64.8%) are scored.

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

| reason | works | alone |
|---|---:|---:|
| not_core_or_proceedings | 38,444 | 13,841 |
| no_references | 32,662 | 8,197 |
| not_english | 9,828 | 3,130 |
| no_subfield | 2,196 | 40 |
| paratext | 426 | 10 |
| retracted | 40 | 27 |

## Tables

`work_id` and the other ids are OpenAlex ids as numbers. A column whose name says it all is only listed.

### build_info

One row about this database. Key: one row. Source: The build. Rows: 1.

- `selection`: JSON of the selection, for example the institution id.
- `snapshot`: Date of the OpenAlex snapshot, YYYY-MM-DD.
- `scope_hash`: Fingerprint of OAM's scope rules. NULL when OAM was built locally.
- `citation_window`: Years of citations OAM counted. NULL is every citation up to the snapshot.
- `exclude_self_citations`: True when OAM dropped author self-citations before scoring.
- `world`: ids: world id tables copied. all: also authors, DOIs and ORCIDs. none: only this selection.
- `details`: True when titles, authors and affiliations were fetched from the API.
- `built_at`: UTC.
- `n_resolved`: Works in the selection.
- `n_requests`: API requests of this build.
- `n_fetched`: Works downloaded.
- `n_cached`: Works reused from the cache.
- `n_refetched`: Works fetched twice, because the list endpoint stops at 100 authorships.
- `n_cohort_changed`: Works whose API year, subfield or proceedings flag differs from OAM.
- `n_missing`: Works the API no longer has.
- `oar_version`: Version of OAR that wrote this file. Another version rebuilds it.
- `fetched_from`: First API fetch.
- `fetched_to`: Last API fetch.
- `units_hash`: Fingerprint of the two unit files. NULL without units. Other files rebuild it.
- `name`, `oam_version`, `n_citations_received`

### entity_works

One row per work of the selection, including works the API no longer has. Key: work_id. Source: OAM. Rows: 148,555.

- `work_id`

### works

One row per work with a full record: the selection, and, with unit files, the works they list outside it. The text is the API's. The year, subfield and proceedings flag are OAM's, which the score was computed from. Key: work_id. Source: OAM and the API. Rows: 148,555.

- `in_selection`: True when OpenAlex attributes the work to the selection. False only for a work the unit files alone list. A figure about the selection filters on it.
- `doi`: Lowercase, without the resolver. NULL when OpenAlex has none.
- `publication_year`: OAM's, the year the score uses.
- `subfield`: Subfield id, OAM's. Name in dim_topics.
- `is_proceedings`: True for a conference paper, in OAM. NULL is not one, and is its own cohort key.
- `api_publication_year`: The API's, at fetch time.
- `api_subfield`: The API's.
- `api_is_proceedings`: The API's: raw_type is proceedings-article.
- `cohort_changed`: True when one of those three differs between the API and OAM.
- `api_status`: ok; missing: the API no longer has the work; not_fetched: built with details=False.
- `type`: Work type, such as article or review. The API's.
- `language`: Language code.
- `source_id`: Primary source: the API's, or OAM's when the API has none.
- `is_oa`: The API's, or OAM's when the work is missing.
- `oa_status`: gold, diamond, hybrid, bronze, green or closed: exclusive. The API's, or OAM's.
- `cited_by_count`: Live API count, not the snapshot. Scores use work_metrics.citations.
- `publisher_id`: Host organisation of the primary source, when it is an institution.
- `is_in_doaj`: The primary source is in the Directory of Open Access Journals.
- `landing_page_url`: Of the primary location.
- `pdf_url`: Of the primary location.
- `topic_id`: Primary topic, finer than the subfield.
- `apc_list_usd`: List article-processing charge.
- `apc_paid_usd`: Article-processing charge paid.
- `first_page`: Text: not always a number.
- `in_scope`: True when the work passed OAM's scope rules and can carry a score.
- `excluded_because`: The scope rules it failed, a list. Empty when in scope.
- `work_id`, `title`, `abstract`, `publication_date`, `fetched_at`, `publisher_name`, `topic_name`, `is_retracted`, `volume`, `issue`, `last_page`

### work_authors

One row per authorship. Key: work_id, author_position. Source: API. Rows: 2,634,246.

- `author_position`: 1 for the first author, then 2, 3 and so on.
- `author_id`: NULL when OpenAlex has none: filter those out before grouping by author.
- `raw_author_name`: As on the paper.
- `orcid`: Lowercase, without the URL.
- `author_position_type`: first, middle or last.
- `country_codes`: Comma-separated.
- `work_id`, `author_name`, `is_corresponding`

### work_author_institutions

One row per institution on an authorship. Key: work_id, author_position, institution_id. Source: API. Rows: 3,599,090.

- `author_id`: Repeated from work_authors.
- `raw_affiliation_string`: As on the paper. Several are joined with ' | '.
- `work_id`, `author_position`, `institution_id`

### work_locations

One row per copy of a work: version of record, repository and so on. Key: work_id plus the location. Source: API. Rows: 669,632.

- `source_id`: Host of this copy.
- `source_type`: journal, repository, conference and other OpenAlex types.
- `is_oa`: This copy is open access.
- `version`: submittedVersion, acceptedVersion or publishedVersion.
- `is_best`: Best open-access copy.
- `work_id`, `license`, `is_primary`

### work_funders

One row per work and funder. Key: work_id, funder_id. Source: API. Rows: 238,339.

- `work_id`, `funder_id`

### work_counts_by_year

Citations a work received per year. Live API count, not the snapshot. Key: work_id, year. Source: API. Rows: 698,944.

- `year`: The citing year, not the publication year. Only the years the API still returns.
- `work_id`, `cited_by_count`

### work_topics

One row per work and topic. A work has several. Key: work_id, topic_id. Source: API. Rows: 440,415.

- `score`: 0 to 1.
- `is_primary`: At most one per work.
- `work_id`, `topic_id`, `topic_name`, `subfield_id`, `field_id`, `domain_id`

### work_keywords

One row per work and keyword. Key: work_id, keyword. Source: API. Rows: 1,090,346.

- `work_id`, `keyword`, `score`

### work_sdgs

One row per work and UN Sustainable Development Goal. Key: work_id, sdg_id. Source: API. Rows: 49,985.

- `sdg_id`: 1 to 17.
- `work_id`, `sdg_name`, `score`

### work_awards

One row per work and grant or award it acknowledges. Key: work_id, award_id. Source: API. Rows: 229,968.

- `funder_award_id`: The funder's own grant number.
- `award_name`: Often NULL.
- `work_id`, `award_id`, `funder_id`

### work_metrics

OAM's citation scores. One row per in-scope work of the copied world, not only the selection. The scores are NULL when the cohort has fewer than 500 works. Key: work_id. Source: OAM. Rows: 62,446,819.

- `subfield`: As scored.
- `is_proceedings`: As scored.
- `institutions_distinct_count`: Institutions on the work. Its fractional weight is 1 over this.
- `citations`: Up to the snapshot, not the live count. Kept when the cohort is too small to score.
- `ncs`: Normalised citation score: citations over the cohort mean. The world average is 1.
- `citation_normalized_percentile`: In the cohort, 0 to 1, 1 the most cited.
- `is_in_top_10_percent`: Citations at or above the cohort's 90th percentile, and at least 1.
- `is_in_top_1_percent`: The same with the 99th.
- `openalex_fwci`: OpenAlex's field-weighted impact, on another window.
- `openalex_citation_normalized_percentile`: OpenAlex's own.
- `openalex_is_in_top_10_percent`: OpenAlex's own.
- `openalex_is_in_top_1_percent`: OpenAlex's own.
- `cohort_is_reliable`: The cohort has at least 500 works.
- `publication_year`: As scored.
- `work_id`, `cohort_n_works`

### works_attrs

One row per work of the copied world: what a comparison filters on. Key: work_id. Source: OAM. Rows: 464,765,485.

- `subfield`: Subfield id.
- `source_id`: Primary source.
- `oa_status`: In the snapshot.
- `is_oa`: In the snapshot.
- `in_scope`: Passed OAM's scope rules.
- `is_xpac`: An OpenAlex xpac record. OAM does not let these cite.
- `work_id`, `publication_year`, `work_type`, `is_proceedings`

### work_institutions

One row per work and institution of the copied world, direct or inherited through a parent. Key: institution_id, work_id, is_direct. Source: OAM. Rows: 451,997,543.

- `is_direct`: True when listed on the work, false for a parent reached through the lineage.
- `is_corresponding`: On a corresponding authorship.
- `institution_id`, `work_id`

### work_funders_world

One row per work and funder of the copied world. work_funders is the detailed works' own. Key: funder_id, work_id. Source: OAM. Rows: 65,682,439.

- `funder_id`, `work_id`

### work_collab

One row per work of the copied world that has a direct institution. Key: work_id. Source: Computed by the build from work_institutions. Rows: 175,973,680.

- `n_inst`: Distinct direct institutions. A lab and its university count as two.
- `n_countries`: Distinct countries of those.
- `has_industry`: One of them has type company.
- `work_id`

### cohort_stats

One row per cohort of the world. Key: publication_year, subfield, is_proceedings. Source: Computed from work_metrics as OAM does. Rows: 36,640.

- `is_proceedings`: NULL is its own cohort.
- `mean_citations`: A paper's expected citations: ncs divides by it.
- `p90`: Where the top 10% starts. Ties all count, with at least 1 citation.
- `p99`: Where the top 1% starts, same rule.
- `is_reliable`: n_works is at least 500.
- `publication_year`, `subfield`, `n_works`

### citations_received

One row per citation of a selected work. The citing work is in OAM's scope and not an xpac record. Key: cited_id, citing_id. Source: OAM. Rows: 5,046,441.

- `citing_in_entity`: The citing work is in the selection: an institutional self-citation.
- `is_author_self_citation`: The two works share an author.
- `cited_id`, `citing_id`, `citing_year`

### references_made

One row per reference made by a selected work in scope. Key: citing_id, cited_id. Source: OAM. Rows: 3,996,441.

- `citing_id`, `cited_id`

### dim_topics

One row per subfield, with its field and domain. Key: subfield_id. Source: OAM. Rows: 252.

- `subfield_id`, `subfield_name`, `field_id`, `field_name`, `domain_id`, `domain_name`

### dim_institutions

One row per institution. Key: institution_id. Source: OAM. Rows: 143,455.

- `country_code`: Two letters.
- `type`: education, company, healthcare and other OpenAlex types.
- `institution_id`, `display_name`, `ror`

### dim_sources

One row per journal, conference or repository. Key: source_id. Source: OAM. Rows: 268,629.

- `issn_l`: Linking ISSN.
- `type`: journal, repository, conference and other OpenAlex types.
- `is_core`: A core source for OpenAlex. OAM's scope is these and conference papers.
- `source_id`, `display_name`, `country_code`

### dim_funders

One row per funder. Key: funder_id. Source: OAM. Rows: 41,799.

- `funder_id`, `display_name`, `country_code`

Not in this file: `work_authors_world`, `work_doi`, `author_orcid`. A build with world=all copies them, to compare with an outside author or ORCID.
