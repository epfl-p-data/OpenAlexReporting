"""A tiny OAM dataset and the API payloads that describe part of it.

Work 5 is in the selection but absent from the API. Work 9 and work 10 are in
the world and not in the selection. Work 4 sits in a cohort too small to score.
Institution 101 is a lab OpenAlex lists on its own. The DOI of work 3 is also
on work 10, as OpenAlex sometimes has it.
"""

import duckdb

from oar import fetch

ENTITY_IDS = [1, 2, 3, 4, 5]


def write_oam(root, with_edges=True):
    """Parquet tables in the shape a build copies. Returns a globber for them."""
    root.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    tables = {
        "work_metrics": """
            SELECT * FROM (VALUES
                (1, 1702, false, 2, 2, 2.0, 0.9, true, false, 1000, true, 2020),
                (2, 1702, false, 1, 0, 0.0, 0.1, false, false, 1000, true, 2020),
                (3, 1702, false, 2, 2, 5.0, 0.999, true, true, 1000, true, 2020),
                (4, 1702, NULL, 1, 4, 1.0, 0.5, false, false, 10, false, 2021),
                (9, 1702, false, 1, 10, 1.0, 0.5, false, false, 1000, true, 2020),
                (10, 1702, false, 1, 20, 1.0, 0.6, false, false, 1000, true, 2020)
            ) t(work_id, subfield, is_proceedings, institutions_distinct_count,
                citations, ncs, citation_normalized_percentile,
                is_in_top_10_percent, is_in_top_1_percent,
                cohort_n_works, cohort_is_reliable, publication_year)
        """,
        "works_attrs": """
            SELECT * FROM (VALUES
                (1, 2020, 1702, 'article', false, 50, 'gold', true, true, false, DATE '2026-10-14'),
                (2, 2020, 1702, 'article', false, 50, 'closed', false, true, false, DATE '2026-10-14'),
                (3, 2020, 1702, 'article', false, 50, 'green', true, true, false, DATE '2026-10-14'),
                (4, 2021, 1702, 'article', NULL, 50, 'hybrid', true, true, false, DATE '2026-10-14'),
                (5, 2020, 1702, 'article', false, 50, 'bronze', true, true, false, DATE '2026-10-14'),
                (9, 2020, 1702, 'article', false, 50, 'closed', false, true, false, DATE '2026-10-14'),
                (10, 2020, 1702, 'article', false, 50, 'closed', false, true, false, DATE '2026-10-14'),
                (11, 2021, 1702, 'article', false, 50, 'closed', false, true, false, DATE '2026-10-14'),
                (12, 2022, 1702, 'article', false, 50, 'closed', false, true, true, DATE '2026-10-14'),
                (13, 2022, 1702, 'article', false, 50, 'closed', false, true, false, DATE '2026-10-14'),
                (14, 2021, 1702, 'article', false, 50, 'closed', false, true, false, DATE '2026-10-14')
            ) t(work_id, publication_year, subfield, work_type, is_proceedings,
                source_id, oa_status, is_oa, in_scope, is_xpac, updated_date)
        """,
        "work_institutions": """
            SELECT * FROM (VALUES
                (100, 1, true), (200, 1, true),
                (100, 2, true),
                (100, 3, true), (300, 3, true),
                (101, 4, true),
                (100, 5, true),
                (400, 9, true),
                (200, 10, true)
            ) t(institution_id, work_id, is_direct)
        """,
        "work_funders": """
            SELECT * FROM (VALUES (1, 1)) t(funder_id, work_id)
        """,
        "dim_institutions": """
            SELECT * FROM (VALUES
                (100, 'EPFL', 'CH', 'education'),
                (101, 'EPFL lab', 'CH', 'education'),
                (200, 'ETH Zurich', 'CH', 'education'),
                (300, 'Acme', 'US', 'company'),
                (400, 'CNRS', 'FR', 'education')
            ) t(institution_id, display_name, country_code, type)
        """,
        "dim_sources": """
            SELECT * FROM (VALUES
                (50, 'Journal', 'journal'),
                (51, 'Repository', 'repository')
            ) t(source_id, display_name, type)
        """,
        "dim_funders": """
            SELECT * FROM (VALUES (1, 'SNSF', 'CH')) t(funder_id, display_name, country_code)
        """,
        "dim_topics": """
            SELECT * FROM (VALUES
                (1702, 'Artificial Intelligence', 17, 'Computer Science', 3, 'Physical Sciences')
            ) t(subfield_id, subfield_name, field_id, field_name, domain_id, domain_name)
        """,
        "works_status": """
            SELECT * FROM (VALUES
                (1, true, true, true, true, true, true, true, true),
                (2, true, true, true, true, true, true, true, true),
                (3, true, true, true, true, true, true, true, true),
                (4, true, true, true, true, true, true, true, true),
                (5, false, false, true, true, true, true, true, true)
            ) t(work_id, in_scope, is_english, has_authorship, has_subfield,
                has_referenced_works, is_core_or_proceedings, is_not_retracted,
                is_not_paratext)
        """,
        "work_authors": """
            SELECT * FROM (VALUES
                (9, 1), (8, 1), (9, 2), (9, 3), (7, 3),
                (9, 11), (40, 13), (50, 14), (9, 12)
            ) t(author_id, work_id)
        """,
        "work_doi": """
            SELECT * FROM (VALUES
                ('10.0000/w1', 1), ('10.0000/w2', 2), ('10.0000/w3', 3),
                ('10.0000/w4', 4), ('10.0000/w9', 9), ('10.0000/w10', 10),
                ('10.0000/w3', 10)
            ) t(doi, work_id)
        """,
        "edges": """
            SELECT * FROM (VALUES
                (11, 1, 2021),
                (13, 1, 2022),
                (12, 1, 2022),
                (14, 3, 2021),
                (1, 3, 2020),
                (1, 9, 2020)
            ) t(citing_id, cited_id, citing_year)
        """,
    }
    if not with_edges:
        tables.pop("edges", None)
    globs = {}
    for name, query in tables.items():
        directory = root / name
        directory.mkdir()
        path = directory / "part.parquet"
        con.execute(f"COPY ({query}) TO '{path.as_posix()}' (FORMAT PARQUET)")
        globs[name] = (directory / "*.parquet").as_posix()
    return globs


def api_work(work_id, year, subfield=1702, proceedings=False, oa="gold",
             institutions=None, repository=False):
    """A small OpenAlex work, enough for flatten and the cohort comparison."""
    authorships = []
    for position, (author_id, institution_id, name) in enumerate(institutions or [], start=1):
        authorships.append({
            "author_position": "first" if position == 1 else "middle",
            "author": {
                "id": f"https://openalex.org/A{author_id}",
                "display_name": name,
                "orcid": "https://orcid.org/0000-0001-0000-0001" if position == 1 else None,
            },
            "raw_author_name": name,
            "raw_affiliation_strings": [f"{name} lab"],
            "is_corresponding": position == 1,
            "countries": ["CH"],
            "institutions": [{
                "id": f"https://openalex.org/I{institution_id}",
                "display_name": "Somewhere",
                "country_code": "CH",
                "type": "education",
            }],
        })
    locations = [{
        "id": f"loc-{work_id}-journal",
        "is_oa": oa != "closed",
        "version": "publishedVersion",
        "license": "cc-by" if oa == "gold" else None,
        "raw_type": "proceedings-article" if proceedings else "journal-article",
        "source": {
            "id": "https://openalex.org/S50",
            "type": "journal",
            "is_in_doaj": True,
            "host_organization": "https://openalex.org/I999",
            "host_organization_name": "Test Publisher",
        },
    }]
    if repository:
        locations.append({
            "id": f"loc-{work_id}-repo",
            "is_oa": True,
            "version": "submittedVersion",
            "license": None,
            "raw_type": "posted-content",
            "source": {"id": "https://openalex.org/S51", "type": "repository"},
        })
    return {
        "id": f"https://openalex.org/W{work_id}",
        "doi": f"https://doi.org/10.0000/w{work_id}",
        "title": f"Paper {work_id}",
        "abstract_inverted_index": {"Paper": [0], str(work_id): [1]},
        "publication_year": year,
        "publication_date": f"{year}-01-15",
        "type": "article",
        "language": "en",
        "primary_location": locations[0],
        "best_oa_location": locations[-1] if repository else locations[0],
        "locations": locations,
        "open_access": {"is_oa": oa != "closed", "oa_status": oa},
        "cited_by_count": 1,
        "counts_by_year": [{"year": year + 1, "cited_by_count": 1}],
        "authorships": authorships,
        "primary_topic": {
            "id": "https://openalex.org/T10635",
            "display_name": "A topic",
            "score": 0.9,
            "subfield": {"id": f"https://openalex.org/subfields/{subfield}"},
            "field": {"id": "https://openalex.org/fields/17"},
            "domain": {"id": "https://openalex.org/domains/3"},
        },
        "topics": [],
        "keywords": [{"display_name": "testing", "score": 0.5}],
        "sustainable_development_goals": [{
            "id": "https://metadata.un.org/sdg/9",
            "display_name": "Industry, innovation and infrastructure",
            "score": 0.4,
        }],
        "awards": [{
            "id": "https://openalex.org/G100",
            "display_name": "A grant",
            "funder_award_id": "188759",
            "funder_id": "https://openalex.org/F1",
        }],
        "apc_list": {"value_usd": 1000},
        "apc_paid": {"value_usd": 0},
        "is_retracted": False,
        "biblio": {"volume": "1", "issue": "2", "first_page": "3", "last_page": "4"},
        "funders": [{"id": "https://openalex.org/F1", "display_name": "SNSF"}],
    }


def cache_entity():
    """Write the API cache the build will read, and report fetch statistics."""
    payloads = {
        1: api_work(1, 2019, oa="gold", institutions=[(9, 100, "Ada"), (8, 200, "Ben")]),
        2: api_work(2, 2020, oa="closed", institutions=[(9, 100, "Ada")]),
        3: api_work(3, 2020, oa="green", repository=True,
                    institutions=[(9, 100, "Ada"), (7, 300, "Cam")]),
        4: api_work(4, 2021, oa="hybrid", institutions=[(9, 101, "Ada")]),
    }
    for work_id, payload in payloads.items():
        payload["_oar_full"] = True
        fetch.write_work(work_id, payload)
    fetch.write_work(5, {"_oar_missing": True})
    return {"requests": 1, "fetched": 4, "cached": 0, "missing": 1, "refetched": 0}


def snapshot():
    return {
        "snapshot": "2026-10-14",
        "oam_version": "0.4.0",
        "scope_hash": "abc",
        "citation_window": None,
        "exclude_self_citations": False,
        "data_dir": "/oam",
    }
