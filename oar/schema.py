"""What each table and column means, and how the tables join.

The build writes these sentences into the database as comments, and into the
AGENTS.md that sits next to it. An agent loads that file in every session, so a
column whose name says it all has an empty description and is only listed.
"""


def _table(grain, key, source, columns):
    return {"grain": grain, "key": key, "source": source, "columns": columns}


TABLES = {
    "build_info": _table(
        "One row about this database.",
        "one row",
        "The build.",
        {
            "name": "",
            "selection": "JSON of the selection, for example the institution id.",
            "snapshot": "Date of the OpenAlex snapshot, YYYY-MM-DD.",
            "oam_version": "",
            "scope_hash": "Fingerprint of OAM's scope rules. NULL when OAM was built locally.",
            "citation_window": "Years of citations OAM counted. NULL is every citation up to the snapshot.",
            "exclude_self_citations": "True when OAM dropped author self-citations before scoring.",
            "world": "ids: world id tables copied. all: also authors, DOIs and ORCIDs. none: only this selection.",
            "details": "True when titles, authors and affiliations were fetched from the API.",
            "built_at": "UTC.",
            "n_resolved": "Works in the selection.",
            "n_requests": "API requests of this build.",
            "n_fetched": "Works downloaded.",
            "n_cached": "Works reused from the cache.",
            "n_refetched": "Works fetched twice, because the list endpoint stops at 100 authorships.",
            "n_cohort_changed": "Works whose API year, subfield or proceedings flag differs from OAM.",
            "n_missing": "Works the API no longer has.",
            "oar_version": "Version of OAR that wrote this file. Another version rebuilds it.",
            "fetched_from": "First API fetch.",
            "fetched_to": "Last API fetch.",
            "n_citations_received": "",
            "units_hash": "Fingerprint of the two unit files. NULL without units. Other files rebuild it.",
        },
    ),
    "entity_works": _table(
        "One row per work of the selection, including works the API no longer has.",
        "work_id",
        "OAM.",
        {"work_id": ""},
    ),
    "works": _table(
        "One row per work with a full record: the selection, and, with unit files, the works they list outside it. The text is the API's. The year, subfield and proceedings flag are OAM's, which the score was computed from.",
        "work_id",
        "OAM and the API.",
        {
            "work_id": "",
            "in_selection": "True when OpenAlex attributes the work to the selection. False only for a work the unit files alone list. A figure about the selection filters on it.",
            "doi": "Lowercase, without the resolver. NULL when OpenAlex has none.",
            "title": "",
            "abstract": "",
            "publication_year": "OAM's, the year the score uses.",
            "subfield": "Subfield id, OAM's. Name in dim_topics.",
            "is_proceedings": "True for a conference paper, in OAM. NULL is not one, and is its own cohort key.",
            "api_publication_year": "The API's, at fetch time.",
            "api_subfield": "The API's.",
            "api_is_proceedings": "The API's: raw_type is proceedings-article.",
            "cohort_changed": "True when one of those three differs between the API and OAM.",
            "api_status": "ok; missing: the API no longer has the work; not_fetched: built with details=False.",
            "publication_date": "",
            "type": "Work type, such as article or review. The API's.",
            "language": "Language code.",
            "source_id": "Primary source: the API's, or OAM's when the API has none.",
            "is_oa": "The API's, or OAM's when the work is missing.",
            "oa_status": "gold, diamond, hybrid, bronze, green or closed: exclusive. The API's, or OAM's.",
            "cited_by_count": "Live API count, not the snapshot. Scores use work_metrics.citations.",
            "fetched_at": "",
            "publisher_id": "Host organisation of the primary source, when it is an institution.",
            "publisher_name": "",
            "is_in_doaj": "The primary source is in the Directory of Open Access Journals.",
            "landing_page_url": "Of the primary location.",
            "pdf_url": "Of the primary location.",
            "topic_id": "Primary topic, finer than the subfield.",
            "topic_name": "",
            "is_retracted": "",
            "apc_list_usd": "List article-processing charge.",
            "apc_paid_usd": "Article-processing charge paid.",
            "volume": "",
            "issue": "",
            "first_page": "Text: not always a number.",
            "last_page": "",
            "in_scope": "True when the work passed OAM's scope rules and can carry a score.",
            "excluded_because": "The scope rules it failed, a list. Empty when in scope.",
        },
    ),
    "work_authors": _table(
        "One row per authorship.",
        "work_id, author_position",
        "API.",
        {
            "work_id": "",
            "author_position": "1 for the first author, then 2, 3 and so on.",
            "author_id": "NULL when OpenAlex has none: filter those out before grouping by author.",
            "author_name": "",
            "raw_author_name": "As on the paper.",
            "orcid": "Lowercase, without the URL.",
            "is_corresponding": "",
            "author_position_type": "first, middle or last.",
            "country_codes": "Comma-separated.",
        },
    ),
    "work_author_institutions": _table(
        "One row per institution on an authorship.",
        "work_id, author_position, institution_id",
        "API.",
        {
            "work_id": "",
            "author_position": "",
            "author_id": "Repeated from work_authors.",
            "institution_id": "",
            "raw_affiliation_string": "As on the paper. Several are joined with ' | '.",
        },
    ),
    "work_locations": _table(
        "One row per copy of a work: version of record, repository and so on.",
        "work_id plus the location",
        "API.",
        {
            "work_id": "",
            "source_id": "Host of this copy.",
            "source_type": "journal, repository, conference and other OpenAlex types.",
            "is_oa": "This copy is open access.",
            "version": "submittedVersion, acceptedVersion or publishedVersion.",
            "license": "",
            "is_primary": "",
            "is_best": "Best open-access copy.",
        },
    ),
    "work_funders": _table(
        "One row per work and funder.",
        "work_id, funder_id",
        "API.",
        {
            "work_id": "",
            "funder_id": "",
        },
    ),
    "work_counts_by_year": _table(
        "Citations a work received per year. Live API count, not the snapshot.",
        "work_id, year",
        "API.",
        {
            "work_id": "",
            "year": "The citing year, not the publication year. Only the years the API still returns.",
            "cited_by_count": "",
        },
    ),
    "work_topics": _table(
        "One row per work and topic. A work has several.",
        "work_id, topic_id",
        "API.",
        {
            "work_id": "",
            "topic_id": "",
            "topic_name": "",
            "score": "0 to 1.",
            "is_primary": "At most one per work.",
            "subfield_id": "",
            "field_id": "",
            "domain_id": "",
        },
    ),
    "work_keywords": _table(
        "One row per work and keyword.",
        "work_id, keyword",
        "API.",
        {
            "work_id": "",
            "keyword": "",
            "score": "",
        },
    ),
    "work_sdgs": _table(
        "One row per work and UN Sustainable Development Goal.",
        "work_id, sdg_id",
        "API.",
        {
            "work_id": "",
            "sdg_id": "1 to 17.",
            "sdg_name": "",
            "score": "",
        },
    ),
    "work_awards": _table(
        "One row per work and grant or award it acknowledges.",
        "work_id, award_id",
        "API.",
        {
            "work_id": "",
            "award_id": "",
            "funder_id": "",
            "funder_award_id": "The funder's own grant number.",
            "award_name": "Often NULL.",
        },
    ),
    "work_metrics": _table(
        "OAM's citation scores. One row per in-scope work of the copied world, not only the selection. The scores are NULL when the cohort has fewer than 500 works.",
        "work_id",
        "OAM.",
        {
            "work_id": "",
            "subfield": "As scored.",
            "is_proceedings": "As scored.",
            "institutions_distinct_count": "Institutions on the work. Its fractional weight is 1 over this.",
            "citations": "Up to the snapshot, not the live count. Kept when the cohort is too small to score.",
            "ncs": "Normalised citation score: citations over the cohort mean. The world average is 1.",
            "citation_normalized_percentile": "In the cohort, 0 to 1, 1 the most cited.",
            "is_in_top_10_percent": "Citations at or above the cohort's 90th percentile, and at least 1.",
            "is_in_top_1_percent": "The same with the 99th.",
            "openalex_fwci": "OpenAlex's field-weighted impact, on another window.",
            "openalex_citation_normalized_percentile": "OpenAlex's own.",
            "openalex_is_in_top_10_percent": "OpenAlex's own.",
            "openalex_is_in_top_1_percent": "OpenAlex's own.",
            "cohort_n_works": "",
            "cohort_is_reliable": "The cohort has at least 500 works.",
            "publication_year": "As scored.",
        },
    ),
    "works_attrs": _table(
        "One row per work of the copied world: what a comparison filters on.",
        "work_id",
        "OAM.",
        {
            "work_id": "",
            "publication_year": "",
            "subfield": "Subfield id.",
            "work_type": "",
            "is_proceedings": "",
            "source_id": "Primary source.",
            "oa_status": "In the snapshot.",
            "is_oa": "In the snapshot.",
            "in_scope": "Passed OAM's scope rules.",
            "is_xpac": "An OpenAlex xpac record. OAM does not let these cite.",
        },
    ),
    "work_institutions": _table(
        "One row per work and institution of the copied world, direct or inherited through a parent.",
        "institution_id, work_id, is_direct",
        "OAM.",
        {
            "institution_id": "",
            "work_id": "",
            "is_direct": "True when listed on the work, false for a parent reached through the lineage.",
            "is_corresponding": "On a corresponding authorship.",
        },
    ),
    "work_funders_world": _table(
        "One row per work and funder of the copied world. work_funders is the detailed works' own.",
        "funder_id, work_id",
        "OAM.",
        {
            "funder_id": "",
            "work_id": "",
        },
    ),
    "work_collab": _table(
        "One row per work of the copied world that has a direct institution.",
        "work_id",
        "Computed by the build from work_institutions.",
        {
            "work_id": "",
            "n_inst": "Distinct direct institutions. A lab and its university count as two.",
            "n_countries": "Distinct countries of those.",
            "has_industry": "One of them has type company.",
        },
    ),
    "cohort_stats": _table(
        "One row per cohort of the world.",
        "publication_year, subfield, is_proceedings",
        "Computed from work_metrics as OAM does.",
        {
            "publication_year": "",
            "subfield": "",
            "is_proceedings": "NULL is its own cohort.",
            "n_works": "",
            "mean_citations": "A paper's expected citations: ncs divides by it.",
            "p90": "Where the top 10% starts. Ties all count, with at least 1 citation.",
            "p99": "Where the top 1% starts, same rule.",
            "is_reliable": "n_works is at least 500.",
        },
    ),
    "citations_received": _table(
        "One row per citation of a selected work. The citing work is in OAM's scope and not an xpac record.",
        "cited_id, citing_id",
        "OAM.",
        {
            "cited_id": "",
            "citing_id": "",
            "citing_year": "",
            "citing_in_entity": "The citing work is in the selection: an institutional self-citation.",
            "is_author_self_citation": "The two works share an author.",
        },
    ),
    "references_made": _table(
        "One row per reference made by a selected work in scope.",
        "citing_id, cited_id",
        "OAM.",
        {
            "citing_id": "",
            "cited_id": "",
        },
    ),
    "dim_topics": _table(
        "One row per subfield, with its field and domain.",
        "subfield_id",
        "OAM.",
        {
            "subfield_id": "",
            "subfield_name": "",
            "field_id": "",
            "field_name": "",
            "domain_id": "",
            "domain_name": "",
        },
    ),
    "dim_institutions": _table(
        "One row per institution.",
        "institution_id",
        "OAM.",
        {
            "institution_id": "",
            "display_name": "",
            "country_code": "Two letters.",
            "type": "education, company, healthcare and other OpenAlex types.",
            "ror": "",
        },
    ),
    "dim_sources": _table(
        "One row per journal, conference or repository.",
        "source_id",
        "OAM.",
        {
            "source_id": "",
            "display_name": "",
            "issn_l": "Linking ISSN.",
            "type": "journal, repository, conference and other OpenAlex types.",
            "country_code": "",
            "is_core": "A core source for OpenAlex. OAM's scope is these and conference papers.",
        },
    ),
    "dim_funders": _table(
        "One row per funder.",
        "funder_id",
        "OAM.",
        {
            "funder_id": "",
            "display_name": "",
            "country_code": "",
        },
    ),
    "work_authors_world": _table(
        "One row per work and author of the copied world, for a comparison by author.",
        "author_id, work_id",
        "OAM.",
        {
            "author_id": "",
            "work_id": "",
            "is_corresponding": "",
        },
    ),
    "work_doi": _table(
        "One row per work with a DOI.",
        "work_id",
        "OAM.",
        {
            "doi": "Without the resolver.",
            "work_id": "",
        },
    ),
    "author_orcid": _table(
        "One row per ORCID, to start from one.",
        "orcid",
        "OAM.",
        {
            "orcid": "Without the URL.",
            "author_id": "",
        },
    ),
    "dim_units": _table(
        "One row per unit of the organisation.",
        "unit_id",
        "The units file.",
        {
            "unit_id": "As in the file.",
            "name": "",
            "level": "Kind of unit, in the file's words. NULL when it has none.",
            "parent_id": "The unit directly above. NULL at the top, or when the file does not say.",
        },
    ),
    "work_units": _table(
        "One row per work and unit, a lab's works repeated for every unit above it.",
        "unit_id, work_id",
        "The work-unit file, matched to the snapshot.",
        {
            "unit_id": "",
            "work_id": "Always in works.",
            "is_direct": "True when the file gives the work to this unit itself, false when it comes from a unit below.",
            "in_selection": "The same as works.in_selection.",
        },
    ),
    "work_units_unmatched": _table(
        "One row of the work-unit file that matched no work.",
        "none. A row can lack both identifiers",
        "The work-unit file.",
        {
            "unit_id": "",
            "doi": "Lowercase, without the resolver.",
            "openalex_id": "",
            "reason": "not_in_openalex or no_identifier.",
        },
    ),
}


def apply_comments(con):
    """Store the descriptions in the database, so a SQL client can read them."""
    present_tables = {
        row[0]
        for row in con.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'main'
        """).fetchall()
    }
    for name, spec in TABLES.items():
        if name not in present_tables:
            continue
        con.execute(f"COMMENT ON TABLE {name} IS '{_quote(spec['grain'])}'")
        present = {
            row[0]
            for row in con.execute("""
                SELECT column_name FROM information_schema.columns
                WHERE table_schema = 'main' AND table_name = ?
            """, [name]).fetchall()
        }
        for column, text in spec["columns"].items():
            if column not in present or not text:
                continue
            con.execute(
                f"COMMENT ON COLUMN {name}.{column} IS '{_quote(text)}'"
            )


def _quote(text):
    return text.replace("'", "''")


# How the tables fit together, for AGENTS.md. Every table of TABLES is in one
# group. ``{world}`` is what the copied tables cover.
GROUPS = (
    ("This file", "What was built, and when", ("build_info",)),
    ("The works", "One row per work. `works` has the full record, `entity_works` only the ids of "
     "the selection", ("works", "entity_works")),
    ("Details of those works", "Several rows per work", (
        "work_authors", "work_author_institutions", "work_locations", "work_funders",
        "work_awards", "work_topics", "work_keywords", "work_sdgs", "work_counts_by_year")),
    ("Scores and the world", "{world}, with no title", (
        "work_metrics", "works_attrs", "work_institutions", "work_collab",
        "work_funders_world", "cohort_stats", "work_authors_world", "work_doi", "author_orcid")),
    ("Citations", "One row per citing and cited work, for the selection only",
     ("citations_received", "references_made")),
    ("Units", "The organisation's schools, institutes and labs, and their works",
     ("dim_units", "work_units", "work_units_unmatched")),
    ("Names", "The name behind an id",
     ("dim_institutions", "dim_funders", "dim_sources", "dim_topics")),
)

# (tables on the left, their columns, table on the right, its columns, note).
# The columns on the right are unique there, so a join in this direction never
# multiplies rows.
JOINS = (
    (("works", "entity_works", "works_attrs"), ("work_id",), "work_metrics", ("work_id",),
     "`LEFT JOIN`: a work outside OAM's scope has no row"),
    (("works", "entity_works", "works_attrs"), ("work_id",), "work_collab", ("work_id",),
     "`LEFT JOIN`: a work with no institution has no row"),
    (("works", "entity_works", "work_metrics", "work_institutions", "work_funders_world",
      "work_authors_world"), ("work_id",), "works_attrs", ("work_id",), ""),
    (("entity_works", "work_authors", "work_author_institutions", "work_locations",
      "work_funders", "work_awards", "work_topics", "work_keywords", "work_sdgs",
      "work_counts_by_year", "work_units"), ("work_id",), "works", ("work_id",), ""),
    (("work_author_institutions",), ("work_id", "author_position"),
     "work_authors", ("work_id", "author_position"),
     "Both columns, or every author gets every institution of the paper"),
    (("work_institutions", "work_author_institutions"), ("institution_id",),
     "dim_institutions", ("institution_id",), ""),
    (("work_funders", "work_awards", "work_funders_world"), ("funder_id",),
     "dim_funders", ("funder_id",), ""),
    (("works", "works_attrs", "work_locations"), ("source_id",),
     "dim_sources", ("source_id",), "`LEFT JOIN`: a work can have no source"),
    (("works", "works_attrs", "work_metrics"), ("subfield",),
     "dim_topics", ("subfield_id",), "The names differ, so `USING` does not work"),
    (("work_topics",), ("subfield_id",), "dim_topics", ("subfield_id",), ""),
    (("work_metrics",), ("publication_year", "subfield", "is_proceedings"),
     "cohort_stats", ("publication_year", "subfield", "is_proceedings"),
     "`IS NOT DISTINCT FROM` for `is_proceedings`, which can be NULL"),
    (("citations_received",), ("cited_id",), "works", ("work_id",), "The selected work"),
    (("citations_received",), ("citing_id",), "works_attrs", ("work_id",),
     "The citing work, most often not in `works`"),
    (("references_made",), ("citing_id",), "works", ("work_id",), "The selected work"),
    (("references_made",), ("cited_id",), "works_attrs", ("work_id",),
     "`LEFT JOIN`: the cited work, most often not in `works`, and a few are not in the snapshot"),
    (("work_units", "work_units_unmatched"), ("unit_id",), "dim_units", ("unit_id",), ""),
    (("dim_units",), ("parent_id",), "dim_units", ("unit_id",),
     "The unit above. `work_units` already counts a lab's works for it"),
)
