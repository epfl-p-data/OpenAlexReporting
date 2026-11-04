# Schema

One DuckDB file. Every id is the number OAM stores: `https://openalex.org/W2741809807` is `2741809807`, and `I5124864` is `5124864`. Any table joins any other on those numbers.

`build_info` is one row: the selection, the snapshot, the OAM version, the scope hash, the citation window, whether self-citations were excluded, `world`, `details`, and the counts the build printed.

## Entity

These describe the selection. They are empty of text when the database was built with `details=False`.

**entity_works** — `work_id`. The selection, including works the API no longer has.

**works** — one row per work.

| Column | Source |
|---|---|
| `work_id`, `doi`, `title`, `abstract` | API. The abstract is rebuilt from the inverted index. |
| `publication_year`, `subfield`, `is_proceedings` | OAM. These are the cohort the score was computed in. |
| `api_publication_year`, `api_subfield`, `api_is_proceedings` | API, kept so the difference is visible. |
| `cohort_changed` | True when any of those three differs, compared null-safe. |
| `api_status` | `ok`, `missing`, or `not_fetched`. |
| `publication_date`, `type`, `language`, `source_id` | API. `source_id` falls back to OAM when the API has none. |
| `is_oa`, `oa_status` | API, falling back to OAM for a missing work. |
| `cited_by_count` | API, live at fetch time. The snapshot count is `work_metrics.citations`. |
| `fetched_at` | When this work was cached. |
| `publisher_id`, `publisher_name`, `is_in_doaj` | API, from the primary source. |
| `landing_page_url`, `pdf_url` | API, the primary location. |
| `topic_id`, `topic_name` | API primary topic. Finer than the subfield. |
| `is_retracted`, `apc_list_usd`, `apc_paid_usd` | API. |
| `volume`, `issue`, `first_page`, `last_page` | API biblio. Pages are text. |
| `in_scope` | OAM. False when the work failed a scope rule. |
| `excluded_because` | The failed rules: `not_english`, `no_authorship`, `no_subfield`, `no_references`, `not_core_or_proceedings`, `retracted`, `paratext`. Empty when the work is in scope. |

**work_authors** — `work_id`, `author_position`, `author_id`, `author_name`, `raw_author_name`, `orcid`, `is_corresponding`, `author_position_type`, `country_codes`. `author_position` is 1 for the first author in the API list. `author_position_type` is `first`, `middle` or `last`. `country_codes` is comma-separated.

**work_topics** — `work_id`, `topic_id`, `topic_name`, `score`, `is_primary`, `subfield_id`, `field_id`, `domain_id`.

**work_keywords** — `work_id`, `keyword`, `score`.

**work_sdgs** — `work_id`, `sdg_id`, `sdg_name`, `score`. `sdg_id` is the UN goal number.

**work_awards** — `work_id`, `award_id`, `funder_id`, `funder_award_id`, `award_name`. `funder_award_id` is the funder's own grant number.

**work_author_institutions** — `work_id`, `author_position`, `author_id`, `institution_id`, `raw_affiliation_string`. The institutions are the ones on that authorship.

**work_locations** — `work_id`, `source_id`, `source_type`, `is_oa`, `version`, `license`, `is_primary`, `is_best`. One row per location. A repository row is what the non-exclusive green counts use.

**work_funders** — `work_id`, `funder_id`. From the API.

**work_counts_by_year** — `work_id`, `year`, `cited_by_count`. The API's recent per-year counts.

**entity_direct** — `work_id`, `institution_id`. Direct affiliations of the entity's works, copied out of the world table so a query does not scan it.

**entity_institutions** — `institution_id`, `root_id`. The entity and its sub-units. A collaboration count replaces `institution_id` with `root_id`.

## World

Copied from OAM. With `world="ids"` the fact tables are complete. With `world=None` they hold only the entity's rows, and `world_year` is empty, so impact relative to the world is null.

| Table | Contents |
|---|---|
| `work_metrics` | OAM's scores. `citations` is kept for every in-scope work. `ncs`, `citation_normalized_percentile` and the top 10% and top 1% flags are NULL when `cohort_is_reliable` is false, which is a cohort below 500. `count(ncs)` is the scored count. |
| `works_attrs` | One row per OpenAlex work: year, subfield, type, source, open-access status, `is_proceedings`. |
| `work_institutions` | Work and institution, direct and through the lineage. `is_direct` distinguishes the two. |
| `work_funders_world` | Work and funder. Renamed so it does not collide with the entity's `work_funders`. |
| `work_collab` | Per work: distinct direct institutions, distinct countries, and whether any of them is a company. Baselines read this. The entity's own collaboration is recomputed so its labs collapse. |
| `world_year` | Per publication year, the world's citation totals for scored papers, full and fractional. `IRW` divides by this. |
| `cohort_stats` | One row per cohort: `n_works`, `mean_citations` (the expected citations), `p90` and `p99` (the top-10% and top-1% thresholds), `is_reliable`. Join with `IS NOT DISTINCT FROM` on `is_proceedings`. |
| `citations_received` | One row per citation of a selected work: `cited_id`, `citing_id`, `citing_year`, `citing_in_entity`, `is_author_self_citation`. The build requires OAM's edge list, installed with `oam.download(edges=True)`. |
| `references_made` | One row per reference made by an in-scope selected work, from the same edge list. |
| `dim_institutions` | `display_name`, `country_code`, `type`, `ror`. |
| `dim_sources` | `display_name`, `issn_l`, `type`, `country_code`, `is_core`. |
| `dim_funders` | `display_name`, `country_code`. |
| `dim_topics` | Subfield, field and domain, ids and names. |

`world="all"` adds `work_authors_world`, `work_doi` and `author_orcid`. An author baseline needs the first of those. An ORCID is resolved through `author_orcid` only if you join it yourself; `oar.baseline(author=)` takes an author id.

## Macros

`indicators_by_year()`, `indicators_overall()`, `baseline_world_by_year()`, and `baseline_country_by_year(cc)`. See [Querying](querying.md).
