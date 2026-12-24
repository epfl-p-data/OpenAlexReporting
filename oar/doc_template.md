# {{title}}

{{selection}}, OpenAlex snapshot {{snapshot}}: {{works_summary}}

## Read this first

This file is a database, `{{title}}`. It answers the questions a research office asks of InCites: how much the selection publishes, how often it is cited compared with its field, who it publishes with, and how much of it is open access.

What is inside:

- The selection's works, with their full record: title, abstract, authors, affiliations, funders, open access, topics.
- {{world_summary}}
- The citations the selection received and the references it made. Citations between other works are not stored.
{{units_inside}}
{{units_which}}How to use it:

- With an AI assistant: give it this file and access to the database, and ask in plain words. Ask it to show the query it ran.
- Without one: open the database read-only, with `duckdb -readonly {{title}}`, and start from one of the [examples](#examples). Each is followed by its result on this file. Nothing else is needed: no OAR, no OAM, no network.
- Both ways need DuckDB {{duckdb_version}} or newer. `duckdb --version` gives the version of the command line, and `python -c "import duckdb; print(duckdb.__version__)"` the one of Python; they are separate installs. An older one stops with "Trying to read a database file with version number …": the file is fine, upgrade DuckDB with `pip install -U duckdb` or from [duckdb.org](https://duckdb.org/install).
- Before trusting an answer, check one number against those results, for instance the top-10% share of a year in "Impact by year".

Say these when you quote a number:

- Which works it covers. "Papers" can mean three different counts, see [Which count of papers](#which-count-of-papers). OpenAlex counts datasets, software, preprints, peer reviews and errata as works; "Publications by year" leaves most of them out. A preprint and the article it became are often two works.
- Impact covers scored papers only, {{scored_share}} of the selection. A paper outside OAM's scope, or in a cohort of fewer than 500 papers, has no score. Unscored is not the same as not research: many are real papers with incomplete metadata or a venue outside OAM's list, so report the scored share as coverage, not as quality.
- The newest year, the one of the snapshot, is partial: it is not over, and its papers have had less time to be cited. "Last year" is the last complete year. A later year is a mistake in the OpenAlex record.
- The top 10% compares a paper with papers of the same year, subfield and kind of venue, journal or conference. InCites also splits by document type, so the two numbers differ. Every paper tied at the threshold counts, so the world share is a little above 10%.
- The percentile runs from 0 to 1, with 1 the most cited. InCites reads it the other way round.
- Collaboration counts the institutions OpenAlex lists on a paper. A lab and its university count as two.
- Open access, collaboration, funders and topics do not need a score, so they use every work. Say whether a figure covers all works or only scored ones.

What it cannot answer:

- Journal impact factors. They are not computed, in line with DORA.
{{units_limit}}
- Titles or authors of other universities' papers, and citations between them.
- Another citation window or self-citation rule. {{analysis}}

For an AI assistant answering from this file: show the SQL you ran and its result. Say which works a figure covers, all works, a list of types, or scored papers only, and name the snapshot.{{units_assistant}} When a question says papers or publications, choose the count from "Which count of papers". Start from the closest example and keep its rules. The sections below are the reference: where the data comes from, how papers are scored, the rules a query follows, the examples, and every table.

## Where the data comes from

The scores, the work set and the world tables come from [OAM](https://github.com/epfl-p-data/OpenAlexImpactMetrics) {{oam_version}}, OpenAlex snapshot {{snapshot}}.
OAM compares each in-scope paper with papers of the same subfield, the same publication year and the same kind of venue, journal or conference, and stores the normalised citation score and the top-10% and top-1% flags. OAM covers peer-reviewed research, about 13% of OpenAlex, which is why scored papers are fewer than all papers.

Titles, abstracts, author names, affiliations, topics, keywords, sustainable-development goals, awards and open-access locations come from the OpenAlex API, fetched between {{fetched_from}} and {{fetched_to}}.

OAM's data is released under CC0. Say which snapshot you used. The descriptive fields stay under the OpenAlex licence. This database was built by OAR (OpenAlex Reporting).

{{counts}}

{{links}}

## Which papers are here, and which are scored

The selection is every work OpenAlex attributes to it in the snapshot, whatever its type: articles, but also preprints, datasets, software, book chapters, peer reviews and errata. Each has one row in `entity_works` and one in `works` with `in_selection` true, with its metadata, authors, affiliations, funders, open access and the API citation count.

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

`count(*)` counts every type. For a figure called "publications", filter on `works.type`, as "Publications by year" does.

```sql
-- Output by type
SELECT w.type, count(*) AS works, count(m.ncs) AS scored
FROM works w
LEFT JOIN work_metrics m USING (work_id)
WHERE w.in_selection
GROUP BY w.type
ORDER BY works DESC;
```

```sql
-- Publications by year
SELECT w.publication_year AS year, count(*) AS publications
FROM works w
WHERE w.in_selection
  AND w.type NOT IN ('dataset', 'software', 'peer-review', 'erratum', 'retraction',
                     'paratext', 'supplementary-materials', 'standard')
GROUP BY w.publication_year
ORDER BY year DESC;
```

A work with no type is left out of that count.

```sql
-- Why papers are not scored
SELECT reason, count(*) AS works
FROM works, unnest(excluded_because) AS u(reason)
WHERE in_selection
GROUP BY reason
ORDER BY works DESC;
```

## Rules that keep a query right

{{selection_rule}}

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

Quote `1 - citation_normalized_percentile` when 0 should mean the most cited, as in InCites.

A cohort is publication year, subfield and `is_proceedings`. Join `cohort_stats` on all three, with `IS NOT DISTINCT FROM` for `is_proceedings`, as "Cohort thresholds" does.

The scores are stored, not recomputed: a query cannot change the citation window or the self-citation rule. The author lists of citing papers are not stored either; `citations_received.is_author_self_citation` was computed at build time.

### Which count of papers

One set of works gives three counts, and they are far apart. "Which count of papers, by year" shows them side by side.

| The question | Count | In a query |
|---|---|---|
| How many publications, how many papers | Publications: every type but datasets, software, peer reviews and the like | The filter on `works.type` of "Publications by year" |
| A share of all output: open access, collaboration, funders, topics | Every work, as the examples do, or publications. Say which | `count(*)`, with or without that filter |
| Anything about citations or impact | Scored papers | `count(ncs)` |

For another university, a country or the world, the same filter goes on `works_attrs.work_type`. That is the type in the snapshot and `works.type` is the API's, so the selection's count moves a little between the two. In a comparison, read every side from `works_attrs`.

### Searching by name

- Look a name up first, then filter on its id. An institution, a funder or a unit may be recorded in its own language or under its full name, and an acronym often finds nothing. No row means the name is written another way, not that the answer is zero: try a shorter part of it, or the other language. `strip_accents(display_name) ILIKE '%...%'` ignores accents.
- One funder can be several rows of `dim_funders`, for instance one per programme. Take every id that belongs to it, then count `DISTINCT work_id`, as "Works of a funder" does. Adding up the rows counts a paper twice.

### Authors

- `work_authors.author_id` is NULL on some authorships. `GROUP BY author_id` puts all of them in one group, which looks like one very productive person. Filter `author_id IS NOT NULL` first.
- `work_authors` lists every author of a work, co-authors from elsewhere included. For the authors of one institution, join `work_author_institutions` on both `work_id` and `author_position`, and filter its `institution_id`.
- Group by `author_id`, not by name: one person's name is spelled in several ways. OpenAlex can still give one person two ids, or two people one. Check the ids with "Find an author" before a figure about a person, and do not rank people with it.

## Examples

A query about this selection should reproduce these. Full counting gives every paper weight 1. Where a result is long, the first 12 rows are shown.

| Question | Example | Column |
|---|---|---|
| Number of publications | Publications by year | `publications` |
| Works, publications and scored papers | Which count of papers, by year | those columns |
| Times cited | Times cited | `citations`, the snapshot count |
| Times cited without self-citations | Times cited | `without_author_self`, `without_institutional_self` |
| Cited by who | Who cites the selection | `country_code`. Group by `display_name` for institutions |
| Cited in which year | Citations by year | `year` |
| Self-citations | Times cited | `author_self_pct`, `institutional_self_pct` |
| Citation impact | Impact by year | `citations_per_paper`, over scored papers |
| Category normalised citation impact | Impact by year | `mncs`. The world average is 1 |
| % of documents cited | Impact by year | `pct_cited` |
| % in the top 10%, and the count | Impact by year | `pp_top10`, `p_top10` |
| % in the top 1%, and the count | Impact by year | `pp_top1`, `p_top1` |
| h-index | h-index | `h_index`, over scored papers |
| Hot papers | Impact by year | `hot`. Percentile at least 0.999, and at least one citation: the top 0.1% of the cohort |
| Impact relative to the world | Impact relative to the world | `irw`. The world row is 1 |
| Average percentile | Impact by year | `percentile`, from 0 to 1, with 1 the most cited |
| Co-authors, and co-authors per institution | Partners | `coauthors` and `works` |
| International, domestic, industry, single institution | Collaboration by year | those columns. Direct affiliations, as OpenAlex records them |
| Open access | Open access by year | `gold` includes diamond. `bronze` is free to read. `green` is the exclusive status |
| Journal impact factors | | Not computed |
| World, a country, a peer | Compare with a peer, a country and the world | one line of `sets` each |
| Several universities, one figure each | Compare universities over several years | one row each |
| A person | Find an author | `author_id`, to use in the next query |
| A funder | Find a funder, Works of a funder | `works` |

Fractional counting gives a shared paper a weight of one over its number of institutions. That example has the fractional scores and the fractional collaboration shares.

The three counts of [Which count of papers](#which-count-of-papers). Replace the years.

```sql
-- Which count of papers, by year
SELECT
    w.publication_year AS year,
    count(*) AS works,
    count(*) FILTER (WHERE w.type NOT IN ('dataset', 'software', 'peer-review', 'erratum',
                                          'retraction', 'paratext',
                                          'supplementary-materials', 'standard')) AS publications,
    count(m.ncs) AS scored
FROM works w
LEFT JOIN work_metrics m USING (work_id)
WHERE w.in_selection AND w.publication_year BETWEEN 2020 AND 2025
GROUP BY w.publication_year
ORDER BY year DESC;
```

Scored papers, their citations, the mean normalised citation score and the top shares, by year. Averages skip a paper with no score, so the citation and impact columns cover scored papers only. `papers` counts every work.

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
    count(*) FILTER (
        WHERE m.ncs IS NOT NULL
          AND m.citation_normalized_percentile >= 0.999
          AND m.citations >= 1
    ) AS hot,
    avg(m.citation_normalized_percentile) AS percentile
FROM works w
LEFT JOIN work_metrics m USING (work_id)
WHERE w.in_selection
GROUP BY w.publication_year
ORDER BY year DESC;
```

The most cited scored papers of the selection. A peer's papers are in the world tables, and their titles are not, so this list is the selection only.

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

Look up an institution id here, then paste the number into the comparison. A university often has several rows, its hospital or a lab among them: take the one of type `education` with the plain name.

```sql
-- Find an institution
SELECT institution_id, display_name, country_code, type
FROM dim_institutions
WHERE display_name ILIKE '%Zurich%'
ORDER BY display_name
LIMIT 20;
```

The selection, one peer, one country and the world, by year. `papers` counts every work, `publications` leaves out the types "Publications by year" leaves out, and `scored` is `count(ncs)`. Add a line to `sets` for another peer. Replace the years, the institution id and the country code; the id is a number, as in the example above. The world is every work, so it is counted from `works_attrs` and `work_metrics` directly.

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
    SELECT
        publication_year,
        count(*) AS papers,
        count(*) FILTER (WHERE work_type NOT IN ('dataset', 'software', 'peer-review', 'erratum',
                                               'retraction', 'paratext',
                                               'supplementary-materials', 'standard')) AS publications
    FROM works_attrs
    GROUP BY publication_year
),
world_scores AS (
    SELECT
        publication_year,
        count(ncs) AS scored,
        sum(citations) FILTER (WHERE ncs IS NOT NULL) AS citations,
        avg(ncs) AS mncs,
        100 * avg(is_in_top_10_percent::INT) AS pp_top10
    FROM work_metrics
    GROUP BY publication_year
)
SELECT
    a.publication_year AS year,
    s.name,
    count(*) AS papers,
    count(*) FILTER (WHERE a.work_type NOT IN ('dataset', 'software', 'peer-review', 'erratum',
                                               'retraction', 'paratext',
                                               'supplementary-materials', 'standard')) AS publications,
    count(m.ncs) AS scored,
    sum(m.citations) FILTER (WHERE m.ncs IS NOT NULL) AS citations,
    avg(m.ncs) AS mncs,
    100 * avg(m.is_in_top_10_percent::INT) AS pp_top10
FROM sets s
JOIN works_attrs a USING (work_id)
LEFT JOIN work_metrics m USING (work_id)
WHERE a.publication_year BETWEEN 2020 AND 2024
GROUP BY ALL
UNION ALL
SELECT
    p.publication_year,
    'world',
    p.papers,
    p.publications,
    coalesce(s.scored, 0),
    s.citations,
    s.mncs,
    s.pp_top10
FROM world_papers p
LEFT JOIN world_scores s USING (publication_year)
WHERE p.publication_year BETWEEN 2020 AND 2024
ORDER BY year DESC, name;
```

Several universities over a period, one row each. Replace the ids and the years. The peers here are ETH Zurich, the Massachusetts Institute of Technology and Delft University of Technology. `pp_top10_frac` gives a shared paper a weight of one over its number of institutions, which is the fairer figure between universities that collaborate more or less.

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
SELECT
    s.name,
    count(*) AS papers,
    count(*) FILTER (WHERE a.work_type NOT IN ('dataset', 'software', 'peer-review', 'erratum',
                                               'retraction', 'paratext',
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

A paper with four institutions counts as a quarter. The weight is `1 / institutions_distinct_count`, and for a work with no score it falls back to one over `work_collab.n_inst`. Impact averages still skip unscored papers. The collaboration shares use every paper.

```sql
-- Fractional counting
WITH weights AS (
    SELECT
        m.ncs,
        m.citations,
        m.is_in_top_10_percent,
        c.n_inst,
        c.n_countries,
        coalesce(
            1.0 / nullif(m.institutions_distinct_count, 0),
            1.0 / nullif(c.n_inst, 0)
        ) AS weight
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

Mean citations of the scored papers divided by the world's mean citations in the same year. A value of 1 matches the world. `irw_frac` divides the weighted means.

```sql
-- Impact relative to the world
WITH world AS (
    SELECT
        publication_year,
        avg(citations) AS mean_citations,
        sum(citations * 1.0 / institutions_distinct_count)
            / sum(1.0 / institutions_distinct_count) AS mean_citations_frac
    FROM work_metrics
    WHERE ncs IS NOT NULL
    GROUP BY publication_year
)
SELECT
    m.publication_year AS year,
    'selection' AS name,
    avg(m.citations) / any_value(w.mean_citations) AS irw,
    weighted_avg(m.citations, 1.0 / m.institutions_distinct_count)
        / any_value(w.mean_citations_frac) AS irw_frac
FROM entity_works e
JOIN work_metrics m USING (work_id)
JOIN world w ON w.publication_year = m.publication_year
WHERE m.ncs IS NOT NULL
GROUP BY m.publication_year
UNION ALL
SELECT publication_year, 'world', 1.0, 1.0
FROM world
ORDER BY year DESC, name;
```

h-index of the scored papers:

```sql
-- h-index
SELECT max(rk) FILTER (WHERE citations >= rk) AS h_index
FROM (
    SELECT row_number() OVER (ORDER BY m.citations DESC, m.work_id) AS rk,
           m.citations
    FROM work_metrics m
    JOIN entity_works e USING (work_id)
    WHERE m.ncs IS NOT NULL
);
```

Collaboration, from the direct affiliations OpenAlex records. International is two or more countries. Domestic is two or more institutions in one country. Single institution is one institution. Industry is any institution of type `company`. A lab and its university count separately when OpenAlex lists both. One paper can be international and with industry at the same time, so the columns are not a partition.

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

Who the selection publishes with. The first rows are the selection itself, because its own affiliations are in the table. `works` is the co-publications and `coauthors` is the distinct authors on that institution's side.

```sql
-- Partners
SELECT
    di.display_name,
    di.country_code,
    count(DISTINCT wi.work_id) AS works,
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

Look up a person, then use the `author_id` in the next query. `main_institution` is the affiliation most frequent on these works, and tells two people of the same name apart. Several rows with the same name and institution can be one person with several ids: take them together, and count `DISTINCT work_id`.

```sql
-- Find an author
SELECT
    a.author_id,
    mode(a.author_name) AS author_name,
    mode(di.display_name) AS main_institution,
    count(DISTINCT a.work_id) AS works,
    min(w.publication_year) AS first_year,
    max(w.publication_year) AS last_year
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

The rows of `dim_funders` whose name matches, with the works of the selection each one funds. Several rows can be the same funder.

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

Those rows as one funder. A paper that names two of them counts once, so this is less than their sum. Without the filter on `in_selection` it would also count works outside the selection.

```sql
-- Works of a funder
SELECT count(DISTINCT w.work_id) AS works, count(DISTINCT m.work_id) AS scored
FROM work_funders wf
JOIN works w USING (work_id)
JOIN dim_funders f USING (funder_id)
LEFT JOIN work_metrics m ON m.work_id = w.work_id AND m.ncs IS NOT NULL
WHERE w.in_selection AND f.display_name ILIKE '%European Research Council%';
```

Open access by the exclusive status, so gold, hybrid, green, bronze and closed add up to `papers`. Gold includes diamond. Bronze is what OpenAlex calls free to read. The repository columns are a second reading: a repository copy, whatever other status the paper has, split by the version of that copy.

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
    SELECT
        work_id,
        bool_or(source_type = 'repository') AS repository,
        bool_or(source_type = 'repository' AND version = 'submittedVersion') AS submitted,
        bool_or(source_type = 'repository' AND version = 'acceptedVersion') AS accepted,
        bool_or(source_type = 'repository' AND version = 'publishedVersion') AS published
    FROM work_locations
    GROUP BY work_id
) l USING (work_id)
WHERE w.in_selection
GROUP BY w.publication_year
ORDER BY year DESC;
```

Citations of the selection, from the snapshot. An author self-citation is two works that share an author. An institutional self-citation is a selected work citing a selected work. Dropping those links from this count does not change the scores: the scores include self-citations unless OAM was built with `exclude_self_citations`.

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

Countries of the citing works, counting direct affiliations. A citation whose citing work has no institution in the snapshot is absent here; the total is the times-cited example. Group by `di.display_name` instead of `di.country_code` to see institutions.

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

Expected citations and the top-10% threshold of a paper's cohort. `expected` is the cohort mean, which is what `ncs` divides by. `top10_at` is the citation count where the top 10% starts.

```sql
-- Cohort thresholds
SELECT
    m.work_id,
    m.publication_year AS year,
    m.citations,
    s.mean_citations AS expected,
    s.p90 AS top10_at
FROM work_metrics m
JOIN entity_works e USING (work_id)
JOIN cohort_stats s
    ON s.publication_year = m.publication_year
   AND s.subfield = m.subfield
   AND s.is_proceedings IS NOT DISTINCT FROM m.is_proceedings
WHERE m.ncs IS NOT NULL
ORDER BY m.citations DESC, m.work_id;
```

{{units}}## Tables

{{tables}}

{{world_note}}
