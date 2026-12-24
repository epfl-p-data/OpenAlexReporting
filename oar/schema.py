"""What each table and column means.

The build writes these sentences into the database as comments, and into the
markdown file that sits next to the database. A description here is the one a
query should trust.
"""


def _table(grain, key, source, columns):
    return {"grain": grain, "key": key, "source": source, "columns": columns}


TABLES = {
    "build_info": _table(
        "One row describing this database.",
        "one row",
        "Written by oar.build.",
        {
            "name": "Name passed to oar.build, used in the file name.",
            "selection": "JSON of the oar.build selection, for example the institution id.",
            "snapshot": "OpenAlex snapshot date the OAM data was built from, YYYY-MM-DD.",
            "oam_version": "Version of the openalex-metrics package that produced the scores.",
            "scope_hash": "Fingerprint of the OAM scope rules. Null when OAM was built locally rather than downloaded.",
            "citation_window": "How many years of citations OAM counted. Null means every citation up to the snapshot.",
            "exclude_self_citations": "True when OAM dropped author self-citations before scoring. The default build keeps them, and citations_received flags them instead.",
            "world": "ids, all, or none. ids copies the world id tables. all also copies authors, DOIs and ORCIDs. none keeps only this selection.",
            "details": "True when titles, authors and affiliations were fetched from the OpenAlex API.",
            "built_at": "UTC time the file was written.",
            "n_resolved": "Works in the selection.",
            "n_requests": "OpenAlex API requests this build made.",
            "n_fetched": "Works whose JSON was downloaded rather than read from the cache.",
            "n_cached": "Works reused from the cache.",
            "n_refetched": "Works fetched a second time because the list endpoint stopped at 100 authorships.",
            "n_cohort_changed": "Works whose API year, subfield or proceedings flag differs from OAM.",
            "n_missing": "Works the API no longer has.",
            "oar_version": "Version of OAR that wrote this file. A different version rebuilds it.",
            "fetched_from": "Earliest API fetch time among the works.",
            "fetched_to": "Latest API fetch time among the works.",
            "n_citations_received": "Rows in citations_received.",
            "units_hash": "Fingerprint of the two unit files the database was built with. Null when it was built without units. Other files rebuild it.",
        },
    ),
    "entity_works": _table(
        "One row per work in the selection, including works the API no longer has.",
        "work_id",
        "OAM, via oam.resolve.",
        {"work_id": "OpenAlex work id as a number. https://openalex.org/W2741809807 is 2741809807."},
    ),
    "works": _table(
        "One row per work with a full record: every work of the selection, and, when unit files were given, the works they list that OpenAlex does not attribute to the selection, with in_selection false. The text comes from the API. The year, subfield and proceedings flag come from OAM, because those are what the score was computed from.",
        "work_id",
        "OAM works_attrs, the OpenAlex API, and OAM works_status.",
        {
            "work_id": "OpenAlex work id as a number.",
            "in_selection": "True when the work is in the selection, which is what OpenAlex attributes to it. Always true unless unit files were given. False for a work the organisation's files list and OpenAlex gives to another institution, or to none. A figure about the selection filters on it.",
            "doi": "DOI without the resolver prefix, lowercased. Null when OpenAlex has none.",
            "title": "Title from the API.",
            "abstract": "Abstract rebuilt from the API inverted index.",
            "publication_year": "Publication year from OAM. This is the year the score uses. Prefer it over api_publication_year.",
            "subfield": "OpenAlex subfield id from OAM. The name is dim_topics.subfield_name.",
            "is_proceedings": "True when OAM treated the work as a conference paper. Null is not a conference paper, and it is its own cohort key.",
            "api_publication_year": "Publication year reported by the API at fetch time.",
            "api_subfield": "Subfield id reported by the API.",
            "api_is_proceedings": "True when the API's primary location has raw_type proceedings-article.",
            "cohort_changed": "True when year, subfield or the proceedings flag differs between the API and OAM. The stored cohort is still OAM's.",
            "api_status": "ok, missing, or not_fetched. missing means the API no longer has the work. not_fetched means the database was built with details=False.",
            "publication_date": "Publication date from the API.",
            "type": "OpenAlex work type from the API, such as article or review.",
            "language": "Language code from the API.",
            "source_id": "Primary source id. The API value, or OAM's when the API has none. The name is dim_sources.display_name.",
            "is_oa": "Open-access flag. The API value, or OAM's when the work is missing.",
            "oa_status": "Exclusive open-access status: gold, diamond, hybrid, bronze, green or closed. API, falling back to OAM.",
            "cited_by_count": "Citation count from the API at fetch time. It is live, not the snapshot. Scores use work_metrics.citations.",
            "fetched_at": "When this work's API record was cached.",
            "publisher_id": "Host organisation of the primary source, an OpenAlex institution id.",
            "publisher_name": "Name of that host organisation, such as a publisher.",
            "is_in_doaj": "True when the primary source is in the Directory of Open Access Journals.",
            "landing_page_url": "Landing page of the primary location.",
            "pdf_url": "PDF url of the primary location, when OpenAlex has one.",
            "topic_id": "Primary OpenAlex topic id. Finer than the subfield.",
            "topic_name": "Name of the primary topic.",
            "is_retracted": "True when the API marks the work retracted.",
            "apc_list_usd": "List article-processing charge in US dollars.",
            "apc_paid_usd": "Article-processing charge actually paid, in US dollars.",
            "volume": "Volume, from the API biblio block.",
            "issue": "Issue.",
            "first_page": "First page. Stored as text because pages are not always numbers.",
            "last_page": "Last page.",
            "in_scope": "True when the work passed every OAM scope rule and can carry a score. False explains a gap between all papers and scored papers.",
            "excluded_because": "Scope rules the work failed. Empty when it is in scope. Values: not_english, no_authorship, no_subfield, no_references, not_core_or_proceedings, retracted, paratext.",
        },
    ),
    "work_authors": _table(
        "One row per authorship on a work in works.",
        "work_id, author_position",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "author_position": "1 for the first author in the API list, then 2, 3, and so on.",
            "author_id": "OpenAlex author id as a number. Null when the authorship has no author id: filter those out before grouping by author.",
            "author_name": "Author display name.",
            "raw_author_name": "Author name as it appeared on the paper.",
            "orcid": "ORCID without the URL, lowercased.",
            "is_corresponding": "True when OpenAlex marks this authorship as corresponding.",
            "author_position_type": "first, middle or last, as the API labels the position.",
            "country_codes": "Comma-separated country codes of this authorship. Split on the comma.",
        },
    ),
    "work_author_institutions": _table(
        "One row per institution on an authorship.",
        "work_id, author_position, institution_id",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "author_position": "Position of the authorship this institution belongs to.",
            "author_id": "Author id, repeated so the row joins to work_authors.",
            "institution_id": "Institution id. The name, country and type are in dim_institutions.",
            "raw_affiliation_string": "Affiliation text as it appeared on the paper. Several strings are joined with ' | '.",
        },
    ),
    "work_locations": _table(
        "One row per copy of a work in works: the version of record, a repository, and so on.",
        "work_id plus the location",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "source_id": "Source that hosts this copy.",
            "source_type": "journal, repository, conference, and the other OpenAlex source types.",
            "is_oa": "True when this copy is open access.",
            "version": "submittedVersion, acceptedVersion or publishedVersion.",
            "license": "Licence of this copy, when OpenAlex knows it.",
            "is_primary": "True for the primary location.",
            "is_best": "True for the best open-access location.",
        },
    ),
    "work_funders": _table(
        "One row per funder of a work in works, from the API.",
        "work_id, funder_id",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "funder_id": "Funder id. The name is dim_funders.display_name.",
        },
    ),
    "work_counts_by_year": _table(
        "Citations a work in works received in each recent year, as the API reported them at fetch time.",
        "work_id, year",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "year": "Year the citations were counted in. This is the citing year, not the publication year.",
            "cited_by_count": "Citations in that year. Live API count, not the OAM snapshot, and only the years the API still returns.",
        },
    ),
    "work_topics": _table(
        "Topics assigned to a work in works. A work has several, with scores.",
        "work_id, topic_id",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "topic_id": "OpenAlex topic id.",
            "topic_name": "Topic name.",
            "score": "OpenAlex score for this topic on this work, from 0 to 1.",
            "is_primary": "True for the primary topic. At most one row per work.",
            "subfield_id": "Subfield of the topic.",
            "field_id": "Field of the topic.",
            "domain_id": "Domain of the topic.",
        },
    ),
    "work_keywords": _table(
        "Keywords assigned to a work in works.",
        "work_id, keyword",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "keyword": "Keyword display name.",
            "score": "OpenAlex score for this keyword on this work.",
        },
    ),
    "work_sdgs": _table(
        "UN Sustainable Development Goals assigned to a work in works.",
        "work_id, sdg_id",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "sdg_id": "Goal number, 1 to 17.",
            "sdg_name": "Goal name.",
            "score": "OpenAlex score for this goal on this work.",
        },
    ),
    "work_awards": _table(
        "Grants and awards acknowledged on a work in works.",
        "work_id, award_id",
        "OpenAlex API.",
        {
            "work_id": "Work id.",
            "award_id": "OpenAlex award id.",
            "funder_id": "Funder of the award.",
            "funder_award_id": "The funder's own award number, such as a grant number.",
            "award_name": "Award title. Often null.",
        },
    ),
    "work_metrics": _table(
        "OAM citation scores. One row per in-scope work in the copied world, not only the selection. Join entity_works or works to restrict to the selection.",
        "work_id",
        "OAM work_metrics. Cohort-relative scores are set to NULL when the cohort has fewer than 500 works.",
        {
            "work_id": "Work id.",
            "subfield": "Subfield the score was computed in.",
            "is_proceedings": "Conference flag the score was computed with.",
            "institutions_distinct_count": "Distinct institutions on the work, the denominator of fractional counting. A shared paper has weight 1 divided by this.",
            "citations": "Citations OAM counted up to the snapshot. Kept even when the cohort is too small to score. This is not the live API count.",
            "ncs": "Citations divided by the mean citations of the cohort. NULL when the cohort has fewer than 500 works. The world average of a reliable set is 1. count(ncs) is the number of scored papers.",
            "citation_normalized_percentile": "Percentile inside the cohort, from 0 to 1, where 1 is the most cited. NULL when the cohort is too small. InCites reads a percentile in the opposite direction: use 1 minus this.",
            "is_in_top_10_percent": "True when citations are at or above the cohort 90th percentile and at least 1. Ties at the threshold all count, so a year can be slightly above 10 percent. NULL when the cohort is too small.",
            "is_in_top_1_percent": "True when citations are at or above the cohort 99th percentile and at least 1. NULL when the cohort is too small.",
            "openalex_fwci": "OpenAlex field-weighted citation impact, stored beside OAM's score. It uses a different window. The examples use ncs.",
            "openalex_citation_normalized_percentile": "OpenAlex's own percentile. The examples use citation_normalized_percentile.",
            "openalex_is_in_top_10_percent": "OpenAlex's own top-10% flag.",
            "openalex_is_in_top_1_percent": "OpenAlex's own top-1% flag.",
            "cohort_n_works": "Works in the cohort, including this one.",
            "cohort_is_reliable": "True when the cohort has at least 500 works. The score columns are NULL when this is false.",
            "publication_year": "Publication year the score was computed in.",
        },
    ),
    "works_attrs": _table(
        "One row per OpenAlex work in the copied world: the attributes a comparison filters on. Hundreds of millions of rows. Filter by the selection before joining it.",
        "work_id",
        "OAM.",
        {
            "work_id": "Work id.",
            "publication_year": "Publication year.",
            "subfield": "Subfield id.",
            "work_type": "OpenAlex work type.",
            "is_proceedings": "Conference flag.",
            "source_id": "Primary source id.",
            "oa_status": "Open-access status from the snapshot.",
            "is_oa": "Open-access flag from the snapshot.",
            "in_scope": "True when the work passed OAM's scope rules.",
            "is_xpac": "True for an OpenAlex xpac record. OAM does not let these cite.",
        },
    ),
    "work_institutions": _table(
        "Work and institution, for the copied world. Direct affiliations and affiliations inherited through a parent.",
        "institution_id, work_id, is_direct",
        "OAM.",
        {
            "institution_id": "Institution id.",
            "work_id": "Work id.",
            "is_direct": "True for an institution listed on the work. False for a parent reached through the lineage.",
            "is_corresponding": "True when the affiliation is on a corresponding authorship.",
        },
    ),
    "work_funders_world": _table(
        "Work and funder, for the copied world. Renamed so it does not collide with the selection's work_funders.",
        "funder_id, work_id",
        "OAM.",
        {
            "funder_id": "Funder id.",
            "work_id": "Work id.",
        },
    ),
    "work_collab": _table(
        "One row per work in the copied world, classifying its direct affiliations.",
        "work_id",
        "Computed at build time from work_institutions and dim_institutions. Direct affiliations, as OpenAlex records them, for every work including the selection. A lab and its university count as two institutions when OpenAlex lists both.",
        {
            "work_id": "Work id.",
            "n_inst": "Distinct direct institutions.",
            "n_countries": "Distinct countries of those institutions.",
            "has_industry": "True when any direct institution has type company.",
        },
    ),
    "cohort_stats": _table(
        "One row per cohort in the world: publication year, subfield, and journal or conference. This is where an expected citation count and the top-10% threshold come from.",
        "publication_year, subfield, is_proceedings",
        "Computed from OAM work_metrics with the same formula OAM uses.",
        {
            "publication_year": "Cohort year.",
            "subfield": "Cohort subfield.",
            "is_proceedings": "True for conference papers. A work joins with IS NOT DISTINCT FROM, because a null flag is its own cohort.",
            "n_works": "Papers in the cohort.",
            "mean_citations": "Mean citations. A paper's expected citations. ncs is citations divided by this.",
            "p90": "90th percentile of citations. A paper is in the top 10% when its citations are at least this and at least 1, so ties at the threshold all count.",
            "p99": "99th percentile of citations, the top-1% threshold, with the same at-least-1 rule.",
            "is_reliable": "True when n_works is at least 500. Scores are NULL below that.",
        },
    ),
    "citations_received": _table(
        "One row per citation of a selected work, from OAM's edge list. The build requires that list.",
        "cited_id, citing_id",
        "OAM store/edges. oam.download(edges=True) installs it, and the build stops without it. A citing work is kept only when it is in scope and not an xpack record, which is when OAM lets it count.",
        {
            "cited_id": "Selected work that was cited.",
            "citing_id": "Work that cited it. Its institutions are in work_institutions.",
            "citing_year": "Publication year of the citing work.",
            "citing_in_entity": "True when the citing work is itself in the selection. That is an institutional self-citation.",
            "is_author_self_citation": "True when the two works share an author. This matches OAM's definition of a self-citation.",
        },
    ),
    "references_made": _table(
        "One row per reference made by a selected work that is itself in scope.",
        "citing_id, cited_id",
        "OAM store/edges. oam.download(edges=True) installs it, and the build stops without it.",
        {
            "citing_id": "Selected work that made the reference.",
            "cited_id": "Work it cited.",
        },
    ),
    "dim_topics": _table(
        "Subfield, field and domain names.",
        "subfield_id",
        "OAM.",
        {
            "subfield_id": "Subfield id. Joins to works.subfield and work_metrics.subfield.",
            "subfield_name": "Subfield name.",
            "field_id": "Field id.",
            "field_name": "Field name.",
            "domain_id": "Domain id.",
            "domain_name": "Domain name.",
        },
    ),
    "dim_institutions": _table(
        "Institution names.",
        "institution_id",
        "OAM.",
        {
            "institution_id": "Institution id.",
            "display_name": "Institution name.",
            "country_code": "Two-letter country code.",
            "type": "education, company, healthcare, and the other OpenAlex types. company is what an industry collaboration counts.",
            "ror": "ROR id.",
        },
    ),
    "dim_sources": _table(
        "Source names: journals, conferences, repositories.",
        "source_id",
        "OAM.",
        {
            "source_id": "Source id.",
            "display_name": "Source name.",
            "issn_l": "Linking ISSN.",
            "type": "journal, repository, conference, and the other OpenAlex source types.",
            "country_code": "Country of the source.",
            "is_core": "True when OpenAlex lists the source as core. OAM's scope uses this, together with conference papers.",
        },
    ),
    "dim_funders": _table(
        "Funder names.",
        "funder_id",
        "OAM.",
        {
            "funder_id": "Funder id.",
            "display_name": "Funder name.",
            "country_code": "Country of the funder.",
        },
    ),
    "work_authors_world": _table(
        "Author and work, for the copied world. Present only when the database was built with world=all. A comparison by author needs it.",
        "author_id, work_id",
        "OAM.",
        {
            "author_id": "Author id.",
            "work_id": "Work id.",
            "is_corresponding": "True when the authorship is corresponding.",
        },
    ),
    "work_doi": _table(
        "DOI of every work. Present only when the database was built with world=all.",
        "work_id",
        "OAM.",
        {
            "doi": "DOI without the resolver prefix.",
            "work_id": "Work id.",
        },
    ),
    "author_orcid": _table(
        "ORCID of an author. Present only when the database was built with world=all. Join it to author_id to start from an ORCID.",
        "orcid",
        "OAM.",
        {
            "orcid": "ORCID without the URL.",
            "author_id": "Author id.",
        },
    ),
    "dim_units": _table(
        "One row per unit of the organisation, such as a school, an institute or a lab. Present only when unit files were given.",
        "unit_id",
        "The units file.",
        {
            "unit_id": "Unit id, as the file gives it.",
            "name": "Unit name.",
            "level": "Kind of unit, in the organisation's own words. Null when the file has none.",
            "parent_id": "The unit directly above, a unit_id. Null at the top, or when the file does not say. It never loops.",
        },
    ),
    "work_units": _table(
        "One row per work and unit, from the organisation's own files. This is a second definition of the organisation's output, beside the selection: it holds works OpenAlex does not attribute to the selection, flagged in_selection = false, and it lacks the selected works the files do not list. A work of a lab is also a row for every unit above the lab, so the rows of one unit are its works with everything below it, each work once. A work can be in several units: never add up units. Present only when unit files were given.",
        "unit_id, work_id",
        "The work-unit file, matched to the snapshot by OpenAlex id, then by DOI, and carried up dim_units.parent_id. When several works share a DOI, one is kept, a selected one and in scope if possible.",
        {
            "unit_id": "Unit id. The name is dim_units.name.",
            "work_id": "Work id. Every one has a row in works.",
            "is_direct": "True when the file gives the work to this unit itself. False when it comes only from a unit below.",
            "in_selection": "The same as works.in_selection: true when OpenAlex attributes the work to the selection, false for a work only the organisation's files claim.",
        },
    ),
    "work_units_unmatched": _table(
        "One row of the work-unit file that could not be used, because OpenAlex does not have the publication. Present only when unit files were given.",
        "none. A row can lack both identifiers",
        "The work-unit file.",
        {
            "unit_id": "Unit id.",
            "doi": "DOI from the file, without the resolver prefix, lowercased.",
            "openalex_id": "OpenAlex work id from the file, as a number.",
            "reason": "not_in_openalex when the snapshot has no work with that DOI or id. no_identifier when the row has neither.",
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
            if column not in present:
                continue
            con.execute(
                f"COMMENT ON COLUMN {name}.{column} IS '{_quote(text)}'"
            )


def _quote(text):
    return text.replace("'", "''")
