# Indicators

`oar.indicators()` returns these columns. A `_full` column gives every paper weight 1. A `_frac` column weights a paper by `1 / institutions_distinct_count`, so a paper with ten institutional affiliations counts as a tenth. `h_index` is full counting only.

`P_all` counts every work in the group, of every OpenAlex type, including datasets and software. Filter on `works.type` for a publications-only count; the guide next to a database gives one. `P_scored` is `count(ncs)`: papers in OAM's scope whose cohort has at least 500 works. A smaller cohort keeps the paper and its raw citation count, and stores NULL for the normalised score, the percentile and the top flags, so an average skips it without a filter. `P_scored` is what `oam.aggregate` calls `P_full`.

Pass `by="publication_year"`, `by="subfield"`, `by=["publication_year", "subfield"]`, or `by=None` for one row. Grouping by subfield adds `subfield_name`.

## The colleague's list

The list is [`bibliometric-needs.csv`](bibliometric-needs.csv). This is where each row lands.

| InCites row | Column | How |
|---|---|---|
| Number of publications | `P_all`, `P_scored` | `P_all` counts every work, of every OpenAlex type, including datasets and software. `P_scored` is the scored subset. Filter on `works.type` for publications only. |
| Times cited | `TCS_full` | Sum of OAM's `citations`, which is the snapshot, not the live API count. |
| Times cited without self-citations | — | Not computed. OAM can be rebuilt with `exclude_self_citations=True`, and a database built from that data carries the choice in `build_info`. |
| Cited by who | `citations_received` joined to `work_institutions` | The institutions and countries of the citing works. The build requires OAM's edge list: `oam.download(edges=True)`. |
| Cited what year | `citations_received.citing_year` | Counted from the same snapshot as the scores. `work_counts_by_year` is the other reading: the API's live per-year counts, recent years only. |
| Self citations | `citing_in_entity`, `is_author_self_citation` | An institutional self-citation is a selected work citing a selected work. An author self-citation is two works that share an author, which is OAM's definition. The scores themselves still include self-citations unless OAM was built with `exclude_self_citations`. |
| Citation impact | `MCS_full` | Mean citations of the scored papers. |
| Category normalised citation impact | `MNCS_full` | Mean of OAM's normalised citation score. The world average is 1. |
| % documents cited | `PP_cited_full` | Share of scored papers with at least one citation. |
| % of documents in top 10% | `PP_top10_full` | Share flagged by OAM. The cohort is year, subfield, and journal or conference. It is not the Web of Science document type. |
| # of documents in top 10% | `P_top10_full` | The count behind that share. |
| % of documents in top 1% | `PP_top1_full` | |
| # of documents in top 1% | `P_top1_full` | |
| h-index | `h_index` | Over the scored papers, full counting. |
| hot papers | `P_hot_full`, `PP_hot_full` | Percentile at least 0.999, and at least one citation. This is the top 0.1% of the cohort, not InCites' two-month window. |
| impact relative to the world | `IRW_full` | The set's mean citations divided by the world's mean citations for the same publication years. |
| Average percentile | `percentile_full`, `percentile_incites_full` | OAM's percentile runs from 0 to 1 with 1 as the most cited. `percentile_incites_full` is `1` minus that, so 0 is the most cited, as in InCites. |
| Co-authors | `oar.partners()` | Distinct authors affiliated with each partner, from the API. |
| Number of co-authors per institution | `oar.partners()` | `works` is the co-publications. `coauthors` is the distinct authors on the partner's side. |
| International collaborations | `P_international_full` | Papers with direct affiliations in at least two countries. |
| Industry collaborations | `P_industry_full` | Papers with a direct affiliation of type `company`. |
| Domestic collaborations | `P_domestic_full` | At least two institutions, all in one country. |
| Organisational only collaborations | `P_single_institution_full` | Exactly one institution. |
| Open access | `P_oa_gold_full` and the rows below | The exclusive status, so the shares add up. |
| Gold access | `P_oa_gold_full` | OpenAlex `gold` and `diamond` together. |
| Green access | `P_oa_green_full` | The exclusive status. `P_green_repository_full` is the other reading: the paper has a repository copy, whatever else it has. `P_green_submitted_full`, `P_green_accepted_full` and `P_green_published_full` split that copy by version. The repository columns exist for the entity, where the locations were fetched, and not for a baseline. |
| Free-to-read access | `P_oa_bronze_full` | OpenAlex `bronze`. |
| Non-open access documents | `P_oa_closed_full` | |
| Journal impact factors | — | Not computed. EPFL signed DORA. |
| Global baseline | `oar.baseline(world=True)` | The same columns over every paper. |
| Country/regional baseline | `oar.baseline(country="CH")` | Papers with an institution in that country. |
| Baseline for pinned items | `oar.baseline(institution=...)` or `ids=` | Any institution, funder, source or list of work ids. An author needs `world="all"`. |

`PP_` columns are percentages of the relevant denominator: `P_all` for collaboration and open access, `P_scored` for impact. The `_frac` versions use the sum of the weights instead.

## Collaboration, and a university's own labs

Direct affiliations are counted, and the entity's sub-units are counted as the entity. A paper from an EPFL lab and ETH Zurich is a domestic collaboration, not an internal one. The sub-units come from the OpenAlex `lineage` filter at build time and are stored in `entity_institutions`. A peer baseline does not collapse that peer's labs. OpenAlex records very few EPFL sub-units, so the difference is small there.

## Two differences from InCites that change a number

OAM's top 10% and top 1% are computed inside a cohort of publication year, subfield, and journal or conference. InCites also splits by document type. A review and an article in the same subfield and year share a cohort here.

OAM's percentile and InCites' percentile point in opposite directions. Quote `percentile_incites` when the reader expects 0 to mean the most cited paper.
