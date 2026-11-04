"""One OpenAlex work, as the API returns it, into the rows the warehouse stores.

The API describes a work. It does not decide the cohort: publication year,
subfield and the proceedings flag are stored with an ``api_`` prefix so the
build can keep OAM's values next to them.
"""

from .ids import abstract_text, clean_doi, clean_orcid, numeric_id

WORK_COLUMNS = (
    "work_id", "doi", "title", "abstract",
    "api_publication_year", "api_subfield", "api_is_proceedings",
    "publication_date", "type", "language", "source_id",
    "is_oa", "oa_status", "cited_by_count", "fetched_at",
    "publisher_id", "publisher_name", "is_in_doaj",
    "landing_page_url", "pdf_url", "topic_id", "topic_name",
    "is_retracted", "apc_list_usd", "apc_paid_usd",
    "volume", "issue", "first_page", "last_page",
)
AUTHOR_COLUMNS = (
    "work_id", "author_position", "author_id", "author_name",
    "raw_author_name", "orcid", "is_corresponding",
    "author_position_type", "country_codes",
)
AUTHOR_INSTITUTION_COLUMNS = (
    "work_id", "author_position", "author_id", "institution_id",
    "raw_affiliation_string",
)
LOCATION_COLUMNS = (
    "work_id", "source_id", "source_type", "is_oa", "version", "license",
    "is_primary", "is_best",
)
FUNDER_COLUMNS = ("work_id", "funder_id")
COUNT_COLUMNS = ("work_id", "year", "cited_by_count")
TOPIC_COLUMNS = (
    "work_id", "topic_id", "topic_name", "score", "is_primary",
    "subfield_id", "field_id", "domain_id",
)
KEYWORD_COLUMNS = ("work_id", "keyword", "score")
SDG_COLUMNS = ("work_id", "sdg_id", "sdg_name", "score")
AWARD_COLUMNS = (
    "work_id", "award_id", "funder_id", "funder_award_id", "award_name",
)


def _source_id(location):
    source = (location or {}).get("source") or {}
    if not source.get("id"):
        return None
    return numeric_id(source["id"], letter="S")


def _topic_row(work_id, topic, is_primary):
    if not topic or not topic.get("id"):
        return None
    subfield = topic.get("subfield") or {}
    field = topic.get("field") or {}
    domain = topic.get("domain") or {}
    return {
        "work_id": work_id,
        "topic_id": numeric_id(topic.get("id"), letter="T"),
        "topic_name": topic.get("display_name"),
        "score": topic.get("score"),
        "is_primary": is_primary,
        "subfield_id": numeric_id(subfield.get("id")) if subfield.get("id") else None,
        "field_id": numeric_id(field.get("id")) if field.get("id") else None,
        "domain_id": numeric_id(domain.get("id")) if domain.get("id") else None,
    }


def _usd(apc):
    if not isinstance(apc, dict):
        return None
    value = apc.get("value_usd")
    return value if value is not None else None


def _subfield(work):
    subfield = ((work.get("primary_topic") or {}).get("subfield") or {})
    if not subfield.get("id"):
        return None
    return numeric_id(subfield["id"])


def _proceedings(work):
    """Null raw_type is not a conference paper. OAM reads it the same way."""
    raw_type = (work.get("primary_location") or {}).get("raw_type")
    return raw_type == "proceedings-article"


def flatten_work(work):
    """Rows for one work. Keys match the entity tables."""
    work_id = numeric_id(work.get("id"), letter="W")
    if work_id is None:
        raise ValueError(f"work has no OpenAlex id: {work.get('id')!r}")

    open_access = work.get("open_access") or {}
    primary = work.get("primary_location") or {}
    best = work.get("best_oa_location") or {}
    primary_key = primary.get("id")
    best_key = best.get("id")

    authors = []
    institutions = []
    for position, authorship in enumerate(work.get("authorships") or [], start=1):
        author = authorship.get("author") or {}
        author_id = numeric_id(author.get("id"), letter="A") if author.get("id") else None
        raw = " | ".join(
            s for s in (authorship.get("raw_affiliation_strings") or []) if s
        ) or None
        countries = [c for c in (authorship.get("countries") or []) if c]
        authors.append({
            "work_id": work_id,
            "author_position": position,
            "author_id": author_id,
            "author_name": author.get("display_name"),
            "raw_author_name": authorship.get("raw_author_name"),
            "orcid": clean_orcid(author.get("orcid")),
            "is_corresponding": bool(authorship.get("is_corresponding")),
            "author_position_type": authorship.get("author_position"),
            "country_codes": ",".join(countries) or None,
        })
        for institution in authorship.get("institutions") or []:
            institution_id = (
                numeric_id(institution.get("id"), letter="I")
                if institution.get("id") else None
            )
            if institution_id is None:
                continue
            institutions.append({
                "work_id": work_id,
                "author_position": position,
                "author_id": author_id,
                "institution_id": institution_id,
                "raw_affiliation_string": raw,
            })

    locations = []
    for location in work.get("locations") or []:
        source = location.get("source") or {}
        locations.append({
            "work_id": work_id,
            "source_id": _source_id(location),
            "source_type": source.get("type"),
            "is_oa": bool(location.get("is_oa")),
            "version": location.get("version"),
            "license": location.get("license"),
            "is_primary": primary_key is not None and location.get("id") == primary_key,
            "is_best": best_key is not None and location.get("id") == best_key,
        })

    funders = []
    seen = set()
    for funder in work.get("funders") or []:
        raw_id = funder.get("id") if isinstance(funder, dict) else funder
        funder_id = numeric_id(raw_id, letter="F") if raw_id else None
        if funder_id is None or funder_id in seen:
            continue
        seen.add(funder_id)
        funders.append({"work_id": work_id, "funder_id": funder_id})

    primary_topic = work.get("primary_topic") or {}
    primary_topic_id = primary_topic.get("id")
    topics = []
    seen_topics = set()
    for topic in work.get("topics") or []:
        row = _topic_row(work_id, topic, topic.get("id") == primary_topic_id)
        if row is None or row["topic_id"] in seen_topics:
            continue
        seen_topics.add(row["topic_id"])
        topics.append(row)
    if primary_topic_id and primary_topic_id not in {
        t.get("id") for t in (work.get("topics") or [])
    }:
        row = _topic_row(work_id, primary_topic, True)
        if row is not None:
            topics.append(row)

    keywords = []
    for keyword in work.get("keywords") or []:
        name = keyword.get("display_name") if isinstance(keyword, dict) else None
        if not name:
            continue
        keywords.append({
            "work_id": work_id,
            "keyword": name,
            "score": keyword.get("score"),
        })

    sdgs = []
    for sdg in work.get("sustainable_development_goals") or []:
        if not isinstance(sdg, dict) or not sdg.get("id"):
            continue
        sdgs.append({
            "work_id": work_id,
            "sdg_id": numeric_id(sdg.get("id")),
            "sdg_name": sdg.get("display_name"),
            "score": sdg.get("score"),
        })

    awards = []
    seen_awards = set()
    for award in work.get("awards") or []:
        if not isinstance(award, dict):
            continue
        award_id = numeric_id(award.get("id"), letter="G") if award.get("id") else None
        if award_id is None or award_id in seen_awards:
            continue
        seen_awards.add(award_id)
        funder = award.get("funder_id")
        awards.append({
            "work_id": work_id,
            "award_id": award_id,
            "funder_id": numeric_id(funder, letter="F") if funder else None,
            "funder_award_id": award.get("funder_award_id"),
            "award_name": award.get("display_name"),
        })

    counts = []
    for row in work.get("counts_by_year") or []:
        if row.get("year") is None:
            continue
        counts.append({
            "work_id": work_id,
            "year": int(row["year"]),
            "cited_by_count": int(row.get("cited_by_count") or 0),
        })

    source = primary.get("source") or {}
    host = source.get("host_organization")
    biblio = work.get("biblio") or {}
    primary_row = _topic_row(work_id, primary_topic, True)
    described = {
        "work_id": work_id,
        "doi": clean_doi(work.get("doi")),
        "title": work.get("title") or work.get("display_name"),
        "abstract": abstract_text(work.get("abstract_inverted_index")),
        "api_publication_year": work.get("publication_year"),
        "api_subfield": _subfield(work),
        "api_is_proceedings": _proceedings(work),
        "publication_date": work.get("publication_date"),
        "type": work.get("type"),
        "language": work.get("language"),
        "source_id": _source_id(primary),
        "is_oa": open_access.get("is_oa"),
        "oa_status": open_access.get("oa_status"),
        "cited_by_count": work.get("cited_by_count"),
        "fetched_at": work.get("_oar_fetched_at"),
        "publisher_id": numeric_id(host, letter="I") if host else None,
        "publisher_name": source.get("host_organization_name"),
        "is_in_doaj": source.get("is_in_doaj"),
        "landing_page_url": primary.get("landing_page_url"),
        "pdf_url": primary.get("pdf_url"),
        "topic_id": None if primary_row is None else primary_row["topic_id"],
        "topic_name": None if primary_row is None else primary_row["topic_name"],
        "is_retracted": work.get("is_retracted"),
        "apc_list_usd": _usd(work.get("apc_list")),
        "apc_paid_usd": _usd(work.get("apc_paid")),
        "volume": biblio.get("volume"),
        "issue": biblio.get("issue"),
        "first_page": biblio.get("first_page"),
        "last_page": biblio.get("last_page"),
    }
    return {
        "work": described,
        "authors": authors,
        "author_institutions": institutions,
        "locations": locations,
        "funders": funders,
        "counts_by_year": counts,
        "topics": topics,
        "keywords": keywords,
        "sdgs": sdgs,
        "awards": awards,
    }
