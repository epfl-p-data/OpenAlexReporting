# epfl-2026-10-14.duckdb

École Polytechnique Fédérale de Lausanne (I5124864), OpenAlex snapshot 2026-10-14: 148,555 works, 96,201 of them scored.

## Read this first

This file is a database, `epfl-2026-10-14.duckdb`. It answers the questions a research office asks of InCites: how much the selection publishes, how often it is cited compared with its field, who it publishes with, and how much of it is open access.

What is inside:

- The selection's works, with their full record: title, abstract, authors, affiliations, funders, open access, topics.
- Every other work in OpenAlex, 464,765,485 of them, with its year, field, institutions and citation score, but no title or authors. That is what a comparison with another university, a country or the world reads.
- The citations the selection received and the references it made. Citations between other works are not stored.

How to use it:

- With an AI assistant: give it this file and access to the database, and ask in plain words. Ask it to show the query it ran.
- Without one: open the database read-only, with `duckdb -readonly epfl-2026-10-14.duckdb`, and start from one of the [examples](#examples). Each is followed by its result on this file. Nothing else is needed: no OAR, no OAM, no network.
- Both ways need DuckDB 2.0 or newer. `duckdb --version` gives the version of the command line, and `python -c "import duckdb; print(duckdb.__version__)"` the one of Python; they are separate installs. An older one stops with "Trying to read a database file with version number …": the file is fine, upgrade DuckDB with `pip install -U duckdb` or from [duckdb.org](https://duckdb.org/install).
- Before trusting an answer, check one number against those results, for instance the top-10% share of a year in "Impact by year".

Say these when you quote a number:

- Which works it covers. "Papers" can mean three different counts, see [Which count of papers](#which-count-of-papers). OpenAlex counts datasets, software, preprints, peer reviews and errata as works; "Publications by year" leaves most of them out. A preprint and the article it became are often two works.
- Impact covers scored papers only, 65% of the selection. A paper outside OAM's scope, or in a cohort of fewer than 500 papers, has no score. Unscored is not the same as not research: many are real papers with incomplete metadata or a venue outside OAM's list, so report the scored share as coverage, not as quality.
- The newest year, the one of the snapshot, is partial: it is not over, and its papers have had less time to be cited. "Last year" is the last complete year. A later year is a mistake in the OpenAlex record.
- The top 10% compares a paper with papers of the same year, subfield and kind of venue, journal or conference. InCites also splits by document type, so the two numbers differ. Every paper tied at the threshold counts, so the world share is a little above 10%.
- The percentile runs from 0 to 1, with 1 the most cited. InCites reads it the other way round.
- Collaboration counts the institutions OpenAlex lists on a paper. A lab and its university count as two.
- Open access, collaboration, funders and topics do not need a score, so they use every work. Say whether a figure covers all works or only scored ones.

What it cannot answer:

- Journal impact factors. They are not computed, in line with DORA.
- A breakdown by school or lab. OpenAlex knows few sub-units of a university.
- Titles or authors of other universities' papers, and citations between them.
- Another citation window or self-citation rule. OAM counted every citation up to the snapshot, with author self-citations included in the scores.

For an AI assistant answering from this file: show the SQL you ran and its result. Say which works a figure covers, all works, a list of types, or scored papers only, and name the snapshot. When a question says papers or publications, choose the count from "Which count of papers". Start from the closest example and keep its rules. The sections below are the reference: where the data comes from, how papers are scored, the rules a query follows, the examples, and every table.

## Where the data comes from

The scores, the work set and the world tables come from [OAM](https://github.com/epfl-p-data/OpenAlexImpactMetrics) 0.4.0, OpenAlex snapshot 2026-10-14.
OAM compares each in-scope paper with papers of the same subfield, the same publication year and the same kind of venue, journal or conference, and stores the normalised citation score and the top-10% and top-1% flags. OAM covers peer-reviewed research, about 13% of OpenAlex, which is why scored papers are fewer than all papers.

Titles, abstracts, author names, affiliations, topics, keywords, sustainable-development goals, awards and open-access locations come from the OpenAlex API, fetched between 2026-11-03 13:10:46 and 2026-11-03 13:35:13.

OAM's data is released under CC0. Say which snapshot you used. The descriptive fields stay under the OpenAlex licence. This database was built by OAR (OpenAlex Reporting).

Since the snapshot, OpenAlex changed the year, subfield or venue kind of 913 works; they keep the snapshot's values. 6 works are gone from the API and keep only what OAM has.

Citation links are included: 5,046,441 citations of the selection, in `citations_received`, and the references the selection makes, in `references_made`.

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

| Works | Count |
|---|---:|
| All works | 148,555 (100.0%) |
| In OAM's scope | 97,805 (65.8%) |
| Scored, `count(ncs)` | 96,201 (64.8%) |
| In scope, not scored | 1,604 (1.1%) |
| Outside the scope | 50,750 (34.2%) |

A work can fail several rules. The first column counts every work a rule excludes; the second counts the works excluded by that rule alone, which are the ones that would be scored if only that rule were relaxed.

| Reason | Works excluded | Excluded by this reason alone |
|---|---:|---:|
| `not_core_or_proceedings` | 38,444 | 13,841 |
| `no_references` | 32,662 | 8,197 |
| `not_english` | 9,828 | 3,130 |
| `no_subfield` | 2,196 | 40 |
| `paratext` | 426 | 10 |
| `retracted` | 40 | 27 |

Types of the works outside the scope:

| Type | Works |
|---|---:|
| `article` | 16,417 |
| `preprint` | 7,670 |
| `conference-paper` | 7,031 |
| `dataset` | 5,637 |
| `book-chapter` | 4,831 |
| `conference-abstract` | 1,550 |
| `other` | 1,306 |
| `peer-review` | 1,238 |
| `software` | 1,119 |
| `report` | 609 |
| `dissertation` | 543 |
| `book` | 536 |
| `editorial` | 495 |
| `erratum` | 451 |
| `paratext` | 424 |
| `reference-entry` | 353 |
| `supplementary-materials` | 267 |
| `book-review` | 137 |
| `review` | 78 |
| `letter` | 24 |
| `retraction` | 17 |
| `software-paper` | 7 |
| `unknown` | 6 |
| `data-paper` | 3 |
| `standard` | 1 |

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

| type | works | scored |
|---|---:|---:|
| article | 89,377 | 72,457 |
| conference-paper | 26,818 | 18,717 |
| preprint | 7,908 | 235 |
| book-chapter | 6,523 | 1,674 |
| dataset | 5,638 | 1 |
| review | 2,086 | 2,005 |
| conference-abstract | 1,622 | 70 |
| other | 1,427 | 120 |
| peer-review | 1,238 | 0 |
| software | 1,119 | 0 |
| editorial | 894 | 398 |
| book | 611 | 75 |

first 12 of 25 rows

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

| year | publications |
|---:|---:|
| 2029 | 1 |
| 2026 | 5,975 |
| 2025 | 6,975 |
| 2024 | 6,882 |
| 2023 | 6,594 |
| 2022 | 6,148 |
| 2021 | 6,173 |
| 2020 | 6,017 |
| 2019 | 5,918 |
| 2018 | 5,685 |
| 2017 | 5,831 |
| 2016 | 5,515 |

first 12 of 79 rows

A work with no type is left out of that count.

```sql
-- Why papers are not scored
SELECT reason, count(*) AS works
FROM works, unnest(excluded_because) AS u(reason)
WHERE in_selection
GROUP BY reason
ORDER BY works DESC;
```

| reason | works |
|---|---:|
| not_core_or_proceedings | 38,444 |
| no_references | 32,662 |
| not_english | 9,828 |
| no_subfield | 2,196 |
| paratext | 426 |
| retracted | 40 |

## Rules that keep a query right

The selection is the rows of `entity_works`, and the rows of `works` with `in_selection`. In this file that is every row of `works`. The examples filter on it all the same, so that they stay right in a database built with unit files, which adds works from outside the selection.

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

| year | works | publications | scored |
|---:|---:|---:|---:|
| 2025 | 8,026 | 6,975 | 4,131 |
| 2024 | 7,982 | 6,882 | 4,457 |
| 2023 | 7,763 | 6,594 | 4,470 |
| 2022 | 6,992 | 6,148 | 4,349 |
| 2021 | 7,118 | 6,173 | 4,498 |
| 2020 | 6,620 | 6,017 | 4,433 |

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

| year | papers | scored | citations | citations_per_paper | mncs | pct_cited | p_top10 | pp_top10 | p_top1 | pp_top1 | hot | percentile |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2029 | 1 | 0 | — | — | — | — | 0 | — | 0 | — | 0 | — |
| 2028 | 1 | 0 | — | — | — | — | 0 | — | 0 | — | 0 | — |
| 2026 | 7,739 | 2,369 | 2,930 | 1.24 | 2.33 | 36.85 | 661 | 27.90 | 98 | 4.14 | 16 | 0.57 |
| 2025 | 8,026 | 4,131 | 26,887 | 6.51 | 1.88 | 75.99 | 880 | 21.30 | 134 | 3.24 | 22 | 0.60 |
| 2024 | 7,982 | 4,457 | 58,542 | 13.13 | 1.83 | 87.70 | 941 | 21.11 | 153 | 3.43 | 25 | 0.61 |
| 2023 | 7,763 | 4,470 | 85,462 | 19.12 | 1.74 | 91.10 | 905 | 20.25 | 135 | 3.02 | 23 | 0.62 |
| 2022 | 6,992 | 4,349 | 120,403 | 27.69 | 1.89 | 93.31 | 902 | 20.74 | 126 | 2.90 | 29 | 0.63 |
| 2021 | 7,118 | 4,498 | 150,841 | 33.54 | 1.80 | 94.42 | 903 | 20.08 | 140 | 3.11 | 19 | 0.63 |
| 2020 | 6,620 | 4,433 | 200,062 | 45.13 | 1.95 | 95.22 | 954 | 21.52 | 151 | 3.41 | 22 | 0.63 |
| 2019 | 6,591 | 4,384 | 205,791 | 46.94 | 1.92 | 94.89 | 956 | 21.81 | 152 | 3.47 | 29 | 0.63 |
| 2018 | 5,947 | 4,239 | 225,392 | 53.17 | 2.02 | 94.50 | 935 | 22.06 | 154 | 3.63 | 26 | 0.63 |
| 2017 | 6,000 | 4,423 | 236,498 | 53.47 | 1.90 | 95.30 | 911 | 20.60 | 123 | 2.78 | 19 | 0.63 |

first 12 of 81 rows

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

| year | title | citations | ncs | top10 |
|---:|---|---:|---:|---|
| 2011 | Hallmarks of Cancer: The Next Generation | 53,019 | 947.65 | true |
| 1991 | A low-cost, high-efficiency solar cell based on dye-sensitized colloidal TiO2 films | 25,181 | 441.81 | true |
| 2009 | QUANTUM ESPRESSO: a modular and open-source software project for quantum simulations of materials | 24,971 | 783.68 | true |
| 2003 | Geant4—a simulation toolkit | 18,154 | 627.82 | true |
| 2012 | Electronics and optoelectronics of two-dimensional transition metal dichalcogenides | 14,502 | 346.72 | true |
| 2006 | RAxML-VI-HPC: maximum likelihood-based phylogenetic analyses with thousands of taxa and mixed models | 13,423 | 208.39 | true |
| 2011 | Single-layer MoS2 transistors | 13,391 | 317.76 | true |
| 2001 | Photoelectrochemical cells | 11,522 | 127.41 | true |
| 2013 | Sequential deposition as a route to high-performance perovskite-sensitized solar cells | 8,731 | 252.34 | true |
| 2012 | SLIC Superpixels Compared to State-of-the-Art Superpixel Methods | 8,010 | 276.97 | true |
| 2022 | Hallmarks of Cancer: New Dimensions | 7,959 | 425.84 | true |
| 2012 | Lead Iodide Perovskite Sensitized All-Solid-State Submicron Thin Film Mesoscopic Solar Cell with Efficiency Exceeding 9% | 7,324 | 208.24 | true |

first 12 of 20 rows

Look up an institution id here, then paste the number into the comparison. A university often has several rows, its hospital or a lab among them: take the one of type `education` with the plain name.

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
| 4210126328 | IBM Research - Zurich | CH | facility |
| 4210118307 | Life Science Zurich | CH | education |
| 4210128593 | University Children's Hospital Zurich | CH | healthcare |
| 4210100468 | University Hospital Zurich | CH | healthcare |
| 202697423 | University of Zurich | CH | education |
| 4405256927 | Wyss Zurich Translational Center | CH | facility |
| 858936495 | ZHAW Zurich University of Applied Sciences | CH | education |
| 4210104877 | Zurich Chamber of Commerce | CH | other |

first 12 of 18 rows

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

| year | name | papers | publications | scored | citations | mncs | pp_top10 |
|---:|---|---:|---:|---:|---:|---:|---:|
| 2024 | ETH Zurich | 15,052 | 13,186 | 8,223 | 109,706 | 2.05 | 24.43 |
| 2024 | Switzerland | 93,351 | 84,675 | 47,819 | 535,923 | 1.73 | 19.57 |
| 2024 | selection | 7,982 | 6,915 | 4,457 | 58,542 | 1.83 | 21.11 |
| 2024 | world | 26,822,976 | 13,220,256 | 3,299,088 | 23,303,402 | 1.00 | 10.80 |
| 2023 | ETH Zurich | 14,703 | 12,880 | 8,373 | 169,751 | 2.06 | 24.89 |
| 2023 | Switzerland | 95,306 | 86,472 | 47,650 | 809,619 | 1.72 | 19.45 |
| 2023 | selection | 7,763 | 6,602 | 4,470 | 85,462 | 1.74 | 20.25 |
| 2023 | world | 20,072,344 | 17,300,801 | 3,135,104 | 33,280,047 | 1.00 | 10.57 |
| 2022 | ETH Zurich | 14,058 | 12,490 | 8,469 | 233,609 | 2.05 | 23.51 |
| 2022 | Switzerland | 89,324 | 81,990 | 48,403 | 1,104,278 | 1.73 | 19.06 |
| 2022 | selection | 6,992 | 6,156 | 4,349 | 120,403 | 1.89 | 20.74 |
| 2022 | world | 14,893,971 | 11,364,852 | 3,102,817 | 43,596,858 | 1.00 | 10.37 |

first 12 of 20 rows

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

| name | papers | publications | scored | mncs | pp_top10 | pp_top10_frac |
|---|---:|---:|---:|---:|---:|---:|
| Massachusetts Institute of Technology | 79,964 | 72,258 | 47,323 | 2.43 | 27.06 | 21.87 |
| ETH Zurich | 71,019 | 63,049 | 42,049 | 2.07 | 24.21 | 21.69 |
| selection | 36,475 | 31,866 | 22,207 | 1.84 | 20.74 | 17.59 |
| Delft University of Technology | 43,509 | 40,150 | 28,439 | 1.47 | 17.24 | 15.08 |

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

| mncs_frac | citations_frac | pp_top10_frac | pp_international_frac | pp_single_institution_frac |
|---:|---:|---:|---:|---:|
| 1.65 | 2,150,382.41 | 18.28 | 32.48 | 59.15 |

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

| year | name | irw | irw_frac |
|---:|---|---:|---:|
| 2026 | selection | 2.60 | 2.25 |
| 2026 | world | 1.00 | 1.00 |
| 2025 | selection | 2.00 | 1.61 |
| 2025 | world | 1.00 | 1.00 |
| 2024 | selection | 1.86 | 1.57 |
| 2024 | world | 1.00 | 1.00 |
| 2023 | selection | 1.80 | 1.65 |
| 2023 | world | 1.00 | 1.00 |
| 2022 | selection | 1.97 | 1.80 |
| 2022 | world | 1.00 | 1.00 |
| 2021 | selection | 1.86 | 1.77 |
| 2021 | world | 1.00 | 1.00 |

first 12 of 139 rows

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

| h_index |
|---:|
| 661 |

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

| year | papers | international | domestic | single_institution | industry |
|---:|---:|---:|---:|---:|---:|
| 2029 | 1 | 1 | 0 | 0 | 0 |
| 2028 | 1 | 0 | 0 | 1 | 0 |
| 2026 | 7,739 | 5,446 | 797 | 1,496 | 1,381 |
| 2025 | 8,026 | 5,161 | 872 | 1,993 | 551 |
| 2024 | 7,982 | 5,109 | 921 | 1,952 | 636 |
| 2023 | 7,763 | 5,032 | 905 | 1,826 | 589 |
| 2022 | 6,992 | 4,578 | 780 | 1,634 | 636 |
| 2021 | 7,118 | 4,618 | 781 | 1,719 | 628 |
| 2020 | 6,620 | 4,320 | 651 | 1,649 | 521 |
| 2019 | 6,591 | 4,001 | 667 | 1,923 | 528 |
| 2018 | 5,947 | 3,719 | 648 | 1,580 | 515 |
| 2017 | 6,000 | 3,884 | 598 | 1,518 | 504 |

first 12 of 81 rows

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

| display_name | country_code | works | coauthors |
|---|---|---:|---:|
| École Polytechnique Fédérale de Lausanne | CH | 147,746 | 42,496 |
| Centre National de la Recherche Scientifique | FR | 9,266 | 11,737 |
| ETH Zurich | CH | 6,572 | 5,872 |
| University of Lausanne | CH | 5,662 | 4,543 |
| University of Geneva | CH | 5,138 | 3,615 |
| Paul Scherrer Institute | CH | 3,830 | 2,157 |
| Centre Hospitalier Universitaire Vaudois | CH | 3,613 | 2,790 |
| University of Zurich | CH | 2,961 | 4,422 |
| University of California, Berkeley | US | 2,729 | 1,452 |
| University of Cambridge | GB | 2,722 | 2,283 |
| Massachusetts Institute of Technology | US | 2,637 | 2,293 |
| University of Oxford | GB | 2,625 | 2,512 |

first 12 of 20 rows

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

| author_id | author_name | main_institution | works | first_year | last_year |
|---:|---|---|---:|---:|---:|
| 5057736043 | Eluned Anne Smith | Rutherford Appleton Laboratory | 732 | 2011 | 2026 |
| 5038941957 | M. Smith | Imperial College London | 563 | 2012 | 2026 |
| 5107868905 | J. Smith | University of Cambridge | 283 | 2013 | 2019 |
| 5045818893 | Ian F. C. Smith | École Polytechnique Fédérale de Lausanne | 266 | 1983 | 2026 |
| 5051432569 | K. Smith | Los Alamos National Laboratory | 191 | 2023 | 2026 |
| 5151729272 | Caleb Smith | University of Kansas | 146 | 2021 | 2026 |
| 5048399081 | W. H. Smith | University of Wisconsin–Madison | 127 | 2012 | 2026 |
| 5107886681 | N. A. Smith | University of Liverpool | 126 | 2009 | 2018 |
| 5107876242 | I. T. Smith | University of Edinburgh | 97 | 2015 | 2020 |
| 5107898370 | I. T. Smith | University of Edinburgh | 95 | 2015 | 2020 |
| 5042550505 | Nicholas Smith | Fermi National Accelerator Laboratory | 94 | 2022 | 2026 |
| 5112045985 | N. A. Smith | University of Liverpool | 81 | 2008 | 2015 |

first 12 of 20 rows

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

| funder_id | display_name | country_code | works |
|---:|---|---|---:|
| 4320338335 | H2020 European Research Council | — | 2,677 |
| 4320334678 | European Research Council | — | 2,014 |
| 4320338352 | FP7 Ideas: European Research Council | — | 1,080 |
| 4320338453 | HORIZON EUROPE European Research Council | — | 210 |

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

| works | scored |
|---:|---:|
| 5,446 | 4,571 |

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

| year | papers | gold | hybrid | green | bronze | closed | repository | repository_submitted | repository_accepted | repository_published |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2029 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2028 | 1 | 0 | 0 | 1 | 0 | 0 | 1 | 0 | 0 | 0 |
| 2026 | 7,739 | 1,731 | 1,347 | 4,435 | 64 | 162 | 7,232 | 5,272 | 791 | 1,502 |
| 2025 | 8,026 | 2,001 | 1,616 | 3,855 | 158 | 396 | 7,292 | 5,932 | 967 | 2,107 |
| 2024 | 7,982 | 1,942 | 1,568 | 3,770 | 205 | 497 | 7,150 | 5,942 | 805 | 1,958 |
| 2023 | 7,763 | 1,704 | 1,511 | 3,542 | 477 | 529 | 6,884 | 5,917 | 837 | 1,893 |
| 2022 | 6,992 | 1,576 | 1,386 | 3,105 | 331 | 594 | 6,140 | 5,558 | 782 | 1,972 |
| 2021 | 7,118 | 1,612 | 1,197 | 3,459 | 422 | 428 | 6,440 | 5,869 | 753 | 2,057 |
| 2020 | 6,620 | 1,266 | 833 | 3,448 | 549 | 524 | 6,048 | 5,630 | 680 | 2,018 |
| 2019 | 6,591 | 1,006 | 590 | 3,776 | 635 | 584 | 5,978 | 5,410 | 594 | 1,928 |
| 2018 | 5,947 | 849 | 464 | 3,267 | 670 | 697 | 5,292 | 5,095 | 464 | 1,733 |
| 2017 | 6,000 | 889 | 426 | 3,076 | 732 | 877 | 5,207 | 5,051 | 436 | 1,848 |

first 12 of 81 rows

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

| citations | without_author_self | without_institutional_self | institutional_self_pct | author_self_pct |
|---:|---:|---:|---:|---:|
| 5,046,441 | 4,390,771 | 4,686,961 | 7.12 | 12.99 |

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

| country_code | citations |
|---|---:|
| US | 2,764,370 |
| CN | 2,750,904 |
| FR | 1,645,115 |
| DE | 994,401 |
| IT | 938,555 |
| GB | 840,137 |
| CH | 798,652 |
| ES | 594,615 |
| JP | 508,306 |
| IN | 408,495 |
| — | 383,242 |
| KR | 347,549 |

first 12 of 220 rows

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
| 2022 | 373,891 |
| 2021 | 377,640 |
| 2020 | 337,479 |
| 2019 | 297,489 |
| 2018 | 276,022 |
| 2017 | 254,383 |
| 2016 | 232,440 |
| 2015 | 210,889 |

first 12 of 73 rows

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

| work_id | year | citations | expected | top10_at |
|---:|---:|---:|---:|---:|
| 2117692326 | 2011 | 53,019 | 55.95 | 104.00 |
| 1980216394 | 1991 | 25,181 | 56.99 | 69.50 |
| 2120145199 | 2009 | 24,971 | 31.86 | 61.00 |
| 2128158076 | 2003 | 18,154 | 28.92 | 65.00 |
| 2115786064 | 2012 | 14,502 | 41.83 | 84.00 |
| 2168696662 | 2006 | 13,423 | 64.41 | 132.00 |
| 2021994802 | 2011 | 13,391 | 42.14 | 86.00 |
| 4241456496 | 2001 | 11,522 | 90.44 | 178.30 |
| 2114118829 | 2013 | 8,731 | 34.60 | 76.00 |
| 2118246710 | 2012 | 8,010 | 28.92 | 56.00 |
| 4206662285 | 2022 | 7,959 | 18.69 | 36.00 |
| 2169328609 | 2012 | 7,324 | 35.17 | 79.00 |

first 12 of 96,201 rows

## Tables

### build_info

One row describing this database.
Key: one row. Source: Written by oar.build.. Rows: 1.

| Column | Meaning |
|---|---|
| `name` | Name passed to oar.build, used in the file name. |
| `selection` | JSON of the oar.build selection, for example the institution id. |
| `snapshot` | OpenAlex snapshot date the OAM data was built from, YYYY-MM-DD. |
| `oam_version` | Version of the openalex-metrics package that produced the scores. |
| `scope_hash` | Fingerprint of the OAM scope rules. Null when OAM was built locally rather than downloaded. |
| `citation_window` | How many years of citations OAM counted. Null means every citation up to the snapshot. |
| `exclude_self_citations` | True when OAM dropped author self-citations before scoring. The default build keeps them, and citations_received flags them instead. |
| `world` | ids, all, or none. ids copies the world id tables. all also copies authors, DOIs and ORCIDs. none keeps only this selection. |
| `details` | True when titles, authors and affiliations were fetched from the OpenAlex API. |
| `built_at` | UTC time the file was written. |
| `n_resolved` | Works in the selection. |
| `n_requests` | OpenAlex API requests this build made. |
| `n_fetched` | Works whose JSON was downloaded rather than read from the cache. |
| `n_cached` | Works reused from the cache. |
| `n_refetched` | Works fetched a second time because the list endpoint stopped at 100 authorships. |
| `n_cohort_changed` | Works whose API year, subfield or proceedings flag differs from OAM. |
| `n_missing` | Works the API no longer has. |
| `oar_version` | Version of OAR that wrote this file. A different version rebuilds it. |
| `fetched_from` | Earliest API fetch time among the works. |
| `fetched_to` | Latest API fetch time among the works. |
| `n_citations_received` | Rows in citations_received. |
| `units_hash` | Fingerprint of the two unit files the database was built with. Null when it was built without units. Other files rebuild it. |

### entity_works

One row per work in the selection, including works the API no longer has.
Key: work_id. Source: OAM, via oam.resolve.. Rows: 148,555.

| Column | Meaning |
|---|---|
| `work_id` | OpenAlex work id as a number. https://openalex.org/W2741809807 is 2741809807. |

### works

One row per work with a full record: every work of the selection, and, when unit files were given, the works they list that OpenAlex does not attribute to the selection, with in_selection false. The text comes from the API. The year, subfield and proceedings flag come from OAM, because those are what the score was computed from.
Key: work_id. Source: OAM works_attrs, the OpenAlex API, and OAM works_status.. Rows: 148,555.

| Column | Meaning |
|---|---|
| `work_id` | OpenAlex work id as a number. |
| `in_selection` | True when the work is in the selection, which is what OpenAlex attributes to it. Always true unless unit files were given. False for a work the organisation's files list and OpenAlex gives to another institution, or to none. A figure about the selection filters on it. |
| `doi` | DOI without the resolver prefix, lowercased. Null when OpenAlex has none. |
| `title` | Title from the API. |
| `abstract` | Abstract rebuilt from the API inverted index. |
| `publication_year` | Publication year from OAM. This is the year the score uses. Prefer it over api_publication_year. |
| `subfield` | OpenAlex subfield id from OAM. The name is dim_topics.subfield_name. |
| `is_proceedings` | True when OAM treated the work as a conference paper. Null is not a conference paper, and it is its own cohort key. |
| `api_publication_year` | Publication year reported by the API at fetch time. |
| `api_subfield` | Subfield id reported by the API. |
| `api_is_proceedings` | True when the API's primary location has raw_type proceedings-article. |
| `cohort_changed` | True when year, subfield or the proceedings flag differs between the API and OAM. The stored cohort is still OAM's. |
| `api_status` | ok, missing, or not_fetched. missing means the API no longer has the work. not_fetched means the database was built with details=False. |
| `publication_date` | Publication date from the API. |
| `type` | OpenAlex work type from the API, such as article or review. |
| `language` | Language code from the API. |
| `source_id` | Primary source id. The API value, or OAM's when the API has none. The name is dim_sources.display_name. |
| `is_oa` | Open-access flag. The API value, or OAM's when the work is missing. |
| `oa_status` | Exclusive open-access status: gold, diamond, hybrid, bronze, green or closed. API, falling back to OAM. |
| `cited_by_count` | Citation count from the API at fetch time. It is live, not the snapshot. Scores use work_metrics.citations. |
| `fetched_at` | When this work's API record was cached. |
| `publisher_id` | Host organisation of the primary source, an OpenAlex institution id. |
| `publisher_name` | Name of that host organisation, such as a publisher. |
| `is_in_doaj` | True when the primary source is in the Directory of Open Access Journals. |
| `landing_page_url` | Landing page of the primary location. |
| `pdf_url` | PDF url of the primary location, when OpenAlex has one. |
| `topic_id` | Primary OpenAlex topic id. Finer than the subfield. |
| `topic_name` | Name of the primary topic. |
| `is_retracted` | True when the API marks the work retracted. |
| `apc_list_usd` | List article-processing charge in US dollars. |
| `apc_paid_usd` | Article-processing charge actually paid, in US dollars. |
| `volume` | Volume, from the API biblio block. |
| `issue` | Issue. |
| `first_page` | First page. Stored as text because pages are not always numbers. |
| `last_page` | Last page. |
| `in_scope` | True when the work passed every OAM scope rule and can carry a score. False explains a gap between all papers and scored papers. |
| `excluded_because` | Scope rules the work failed. Empty when it is in scope. Values: not_english, no_authorship, no_subfield, no_references, not_core_or_proceedings, retracted, paratext. |

### work_authors

One row per authorship on a work in works.
Key: work_id, author_position. Source: OpenAlex API.. Rows: 2,634,246.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `author_position` | 1 for the first author in the API list, then 2, 3, and so on. |
| `author_id` | OpenAlex author id as a number. Null when the authorship has no author id: filter those out before grouping by author. |
| `author_name` | Author display name. |
| `raw_author_name` | Author name as it appeared on the paper. |
| `orcid` | ORCID without the URL, lowercased. |
| `is_corresponding` | True when OpenAlex marks this authorship as corresponding. |
| `author_position_type` | first, middle or last, as the API labels the position. |
| `country_codes` | Comma-separated country codes of this authorship. Split on the comma. |

### work_author_institutions

One row per institution on an authorship.
Key: work_id, author_position, institution_id. Source: OpenAlex API.. Rows: 3,599,090.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `author_position` | Position of the authorship this institution belongs to. |
| `author_id` | Author id, repeated so the row joins to work_authors. |
| `institution_id` | Institution id. The name, country and type are in dim_institutions. |
| `raw_affiliation_string` | Affiliation text as it appeared on the paper. Several strings are joined with ' | '. |

### work_locations

One row per copy of a work in works: the version of record, a repository, and so on.
Key: work_id plus the location. Source: OpenAlex API.. Rows: 669,632.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `source_id` | Source that hosts this copy. |
| `source_type` | journal, repository, conference, and the other OpenAlex source types. |
| `is_oa` | True when this copy is open access. |
| `version` | submittedVersion, acceptedVersion or publishedVersion. |
| `license` | Licence of this copy, when OpenAlex knows it. |
| `is_primary` | True for the primary location. |
| `is_best` | True for the best open-access location. |

### work_funders

One row per funder of a work in works, from the API.
Key: work_id, funder_id. Source: OpenAlex API.. Rows: 238,339.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `funder_id` | Funder id. The name is dim_funders.display_name. |

### work_counts_by_year

Citations a work in works received in each recent year, as the API reported them at fetch time.
Key: work_id, year. Source: OpenAlex API.. Rows: 698,944.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `year` | Year the citations were counted in. This is the citing year, not the publication year. |
| `cited_by_count` | Citations in that year. Live API count, not the OAM snapshot, and only the years the API still returns. |

### work_topics

Topics assigned to a work in works. A work has several, with scores.
Key: work_id, topic_id. Source: OpenAlex API.. Rows: 440,415.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `topic_id` | OpenAlex topic id. |
| `topic_name` | Topic name. |
| `score` | OpenAlex score for this topic on this work, from 0 to 1. |
| `is_primary` | True for the primary topic. At most one row per work. |
| `subfield_id` | Subfield of the topic. |
| `field_id` | Field of the topic. |
| `domain_id` | Domain of the topic. |

### work_keywords

Keywords assigned to a work in works.
Key: work_id, keyword. Source: OpenAlex API.. Rows: 1,090,346.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `keyword` | Keyword display name. |
| `score` | OpenAlex score for this keyword on this work. |

### work_sdgs

UN Sustainable Development Goals assigned to a work in works.
Key: work_id, sdg_id. Source: OpenAlex API.. Rows: 49,985.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `sdg_id` | Goal number, 1 to 17. |
| `sdg_name` | Goal name. |
| `score` | OpenAlex score for this goal on this work. |

### work_awards

Grants and awards acknowledged on a work in works.
Key: work_id, award_id. Source: OpenAlex API.. Rows: 229,968.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `award_id` | OpenAlex award id. |
| `funder_id` | Funder of the award. |
| `funder_award_id` | The funder's own award number, such as a grant number. |
| `award_name` | Award title. Often null. |

### work_metrics

OAM citation scores. One row per in-scope work in the copied world, not only the selection. Join entity_works or works to restrict to the selection.
Key: work_id. Source: OAM work_metrics. Cohort-relative scores are set to NULL when the cohort has fewer than 500 works.. Rows: 62,446,819.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `subfield` | Subfield the score was computed in. |
| `is_proceedings` | Conference flag the score was computed with. |
| `institutions_distinct_count` | Distinct institutions on the work, the denominator of fractional counting. A shared paper has weight 1 divided by this. |
| `citations` | Citations OAM counted up to the snapshot. Kept even when the cohort is too small to score. This is not the live API count. |
| `ncs` | Citations divided by the mean citations of the cohort. NULL when the cohort has fewer than 500 works. The world average of a reliable set is 1. count(ncs) is the number of scored papers. |
| `citation_normalized_percentile` | Percentile inside the cohort, from 0 to 1, where 1 is the most cited. NULL when the cohort is too small. InCites reads a percentile in the opposite direction: use 1 minus this. |
| `is_in_top_10_percent` | True when citations are at or above the cohort 90th percentile and at least 1. Ties at the threshold all count, so a year can be slightly above 10 percent. NULL when the cohort is too small. |
| `is_in_top_1_percent` | True when citations are at or above the cohort 99th percentile and at least 1. NULL when the cohort is too small. |
| `openalex_fwci` | OpenAlex field-weighted citation impact, stored beside OAM's score. It uses a different window. The examples use ncs. |
| `openalex_citation_normalized_percentile` | OpenAlex's own percentile. The examples use citation_normalized_percentile. |
| `openalex_is_in_top_10_percent` | OpenAlex's own top-10% flag. |
| `openalex_is_in_top_1_percent` | OpenAlex's own top-1% flag. |
| `cohort_n_works` | Works in the cohort, including this one. |
| `cohort_is_reliable` | True when the cohort has at least 500 works. The score columns are NULL when this is false. |
| `publication_year` | Publication year the score was computed in. |

### works_attrs

One row per OpenAlex work in the copied world: the attributes a comparison filters on. Hundreds of millions of rows. Filter by the selection before joining it.
Key: work_id. Source: OAM.. Rows: 464,765,485.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `publication_year` | Publication year. |
| `subfield` | Subfield id. |
| `work_type` | OpenAlex work type. |
| `is_proceedings` | Conference flag. |
| `source_id` | Primary source id. |
| `oa_status` | Open-access status from the snapshot. |
| `is_oa` | Open-access flag from the snapshot. |
| `in_scope` | True when the work passed OAM's scope rules. |
| `is_xpac` | True for an OpenAlex xpac record. OAM does not let these cite. |

### work_institutions

Work and institution, for the copied world. Direct affiliations and affiliations inherited through a parent.
Key: institution_id, work_id, is_direct. Source: OAM.. Rows: 451,997,543.

| Column | Meaning |
|---|---|
| `institution_id` | Institution id. |
| `work_id` | Work id. |
| `is_direct` | True for an institution listed on the work. False for a parent reached through the lineage. |
| `is_corresponding` | True when the affiliation is on a corresponding authorship. |

### work_funders_world

Work and funder, for the copied world. Renamed so it does not collide with the selection's work_funders.
Key: funder_id, work_id. Source: OAM.. Rows: 65,682,439.

| Column | Meaning |
|---|---|
| `funder_id` | Funder id. |
| `work_id` | Work id. |

### work_collab

One row per work in the copied world, classifying its direct affiliations.
Key: work_id. Source: Computed at build time from work_institutions and dim_institutions. Direct affiliations, as OpenAlex records them, for every work including the selection. A lab and its university count as two institutions when OpenAlex lists both.. Rows: 175,973,680.

| Column | Meaning |
|---|---|
| `work_id` | Work id. |
| `n_inst` | Distinct direct institutions. |
| `n_countries` | Distinct countries of those institutions. |
| `has_industry` | True when any direct institution has type company. |

### cohort_stats

One row per cohort in the world: publication year, subfield, and journal or conference. This is where an expected citation count and the top-10% threshold come from.
Key: publication_year, subfield, is_proceedings. Source: Computed from OAM work_metrics with the same formula OAM uses.. Rows: 36,640.

| Column | Meaning |
|---|---|
| `publication_year` | Cohort year. |
| `subfield` | Cohort subfield. |
| `is_proceedings` | True for conference papers. A work joins with IS NOT DISTINCT FROM, because a null flag is its own cohort. |
| `n_works` | Papers in the cohort. |
| `mean_citations` | Mean citations. A paper's expected citations. ncs is citations divided by this. |
| `p90` | 90th percentile of citations. A paper is in the top 10% when its citations are at least this and at least 1, so ties at the threshold all count. |
| `p99` | 99th percentile of citations, the top-1% threshold, with the same at-least-1 rule. |
| `is_reliable` | True when n_works is at least 500. Scores are NULL below that. |

### citations_received

One row per citation of a selected work, from OAM's edge list. The build requires that list.
Key: cited_id, citing_id. Source: OAM store/edges. oam.download(edges=True) installs it, and the build stops without it. A citing work is kept only when it is in scope and not an xpack record, which is when OAM lets it count.. Rows: 5,046,441.

| Column | Meaning |
|---|---|
| `cited_id` | Selected work that was cited. |
| `citing_id` | Work that cited it. Its institutions are in work_institutions. |
| `citing_year` | Publication year of the citing work. |
| `citing_in_entity` | True when the citing work is itself in the selection. That is an institutional self-citation. |
| `is_author_self_citation` | True when the two works share an author. This matches OAM's definition of a self-citation. |

### references_made

One row per reference made by a selected work that is itself in scope.
Key: citing_id, cited_id. Source: OAM store/edges. oam.download(edges=True) installs it, and the build stops without it.. Rows: 3,996,441.

| Column | Meaning |
|---|---|
| `citing_id` | Selected work that made the reference. |
| `cited_id` | Work it cited. |

### dim_topics

Subfield, field and domain names.
Key: subfield_id. Source: OAM.. Rows: 252.

| Column | Meaning |
|---|---|
| `subfield_id` | Subfield id. Joins to works.subfield and work_metrics.subfield. |
| `subfield_name` | Subfield name. |
| `field_id` | Field id. |
| `field_name` | Field name. |
| `domain_id` | Domain id. |
| `domain_name` | Domain name. |

### dim_institutions

Institution names.
Key: institution_id. Source: OAM.. Rows: 143,455.

| Column | Meaning |
|---|---|
| `institution_id` | Institution id. |
| `display_name` | Institution name. |
| `country_code` | Two-letter country code. |
| `type` | education, company, healthcare, and the other OpenAlex types. company is what an industry collaboration counts. |
| `ror` | ROR id. |

### dim_sources

Source names: journals, conferences, repositories.
Key: source_id. Source: OAM.. Rows: 268,629.

| Column | Meaning |
|---|---|
| `source_id` | Source id. |
| `display_name` | Source name. |
| `issn_l` | Linking ISSN. |
| `type` | journal, repository, conference, and the other OpenAlex source types. |
| `country_code` | Country of the source. |
| `is_core` | True when OpenAlex lists the source as core. OAM's scope uses this, together with conference papers. |

### dim_funders

Funder names.
Key: funder_id. Source: OAM.. Rows: 41,799.

| Column | Meaning |
|---|---|
| `funder_id` | Funder id. |
| `display_name` | Funder name. |
| `country_code` | Country of the funder. |

Not in this file: `work_authors_world`, `work_doi`, `author_orcid`. They are copied only when the database is built with world=all, which is what a query about an author or an ORCID needs.
