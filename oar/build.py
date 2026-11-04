"""Build one self-contained database from OAM and, when asked, the OpenAlex API.

The snapshot decides which works, and the year, subfield and proceedings flag
they keep. The API adds titles, authors, affiliations and locations. Once the
file is written, neither OAM nor the network is needed.
"""

import glob
import json
import re
import time
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb
import pandas as pd

from . import config, fetch, flatten
from .indicators import install_macros
from .ids import numeric_id
from .oamdata import edges_installed, parquet_glob, resolve_ids, snapshot_info

_DIMS = ("dim_topics", "dim_institutions", "dim_sources", "dim_funders")

_API_TABLES = {
    "api_works": flatten.WORK_COLUMNS,
    "api_authors": flatten.AUTHOR_COLUMNS,
    "api_author_institutions": flatten.AUTHOR_INSTITUTION_COLUMNS,
    "api_locations": flatten.LOCATION_COLUMNS,
    "api_funders": flatten.FUNDER_COLUMNS,
    "api_counts": flatten.COUNT_COLUMNS,
    "api_topics": flatten.TOPIC_COLUMNS,
    "api_keywords": flatten.KEYWORD_COLUMNS,
    "api_sdgs": flatten.SDG_COLUMNS,
    "api_awards": flatten.AWARD_COLUMNS,
}
_INT = {
    "work_id", "author_position", "author_id", "institution_id", "source_id",
    "funder_id", "api_publication_year", "api_subfield", "cited_by_count",
    "year", "publisher_id", "topic_id", "subfield_id", "field_id", "domain_id",
    "sdg_id", "award_id",
}
_DOUBLE = {"score", "apc_list_usd", "apc_paid_usd"}
_BOOL = {
    "api_is_proceedings", "is_oa", "is_corresponding", "is_primary", "is_best",
    "is_in_doaj", "is_retracted",
}
# Staging names become these. api_works is folded into works and not kept.
_API_RENAMES = {
    "api_authors": "work_authors",
    "api_author_institutions": "work_author_institutions",
    "api_locations": "work_locations",
    "api_funders": "work_funders",
    "api_counts": "work_counts_by_year",
    "api_topics": "work_topics",
    "api_keywords": "work_keywords",
    "api_sdgs": "work_sdgs",
    "api_awards": "work_awards",
}


def build(name=None, world="ids", details=True, refresh=False, **selection):
    """Build a database for one selection and return its path.

    The selection is anything ``oam.resolve`` accepts: ``institution=``,
    ``author=``, ``orcid=``, ``country=``, ``funder=``, ``source=``, ``doi=``,
    ``year=`` and the rest, combined with AND.

    world     "ids" copies the world id tables a baseline needs, about 8 GB.
              "all" also copies authors, DOIs and ORCIDs, so a researcher can
              be a peer. None keeps only this selection, and baselines are off.
    details   fetch titles, authors and affiliations from the API. False builds
              the indicators from OAM alone.
    refresh   ignore the cache and an existing database and build again.
    """
    if world not in ("ids", "all", None):
        raise ValueError("world must be 'ids', 'all' or None")
    _require_links()
    info = snapshot_info()
    _warn_if_stale(info["snapshot"])
    dest = config.DATA_DIR / _filename(name, selection, info["snapshot"])
    if dest.is_file() and not refresh and _same(dest, selection, info, world, details):
        print(f"already built: {dest}")
        config.remember(dest)
        from .doc import write_doc
        write_doc(dest)
        return dest

    print(f"OAM snapshot {info['snapshot']} from {info['data_dir']}")
    ids = resolve_ids(selection)
    print(f"resolved {len(ids):,} works")
    if not ids:
        raise RuntimeError("the selection matches no works in the OAM snapshot")

    stats = {"requests": 0, "fetched": 0, "cached": 0, "missing": 0, "refetched": 0}
    lineage = []
    if details:
        stats = fetch.fetch_works(ids, refresh=refresh)
    institutions = _many(selection.get("institution"))
    if institutions:
        try:
            lineage = fetch.fetch_lineage(institutions, refresh=refresh)
        except fetch.OpenAlexError as exc:
            print(f"warning: sub-units were not fetched ({exc}). "
                  f"They will be counted as separate institutions.")
            lineage = [
                (numeric_id(item, letter="I"), numeric_id(item, letter="I"))
                for item in institutions
            ]
        print(f"institution lineage: {len(lineage):,} ids")

    started = time.time()
    path = _assemble(
        dest, ids, info, selection, name, world, details, stats, lineage,
    )
    config.remember(path)
    _report(path, info["snapshot"])
    print(f"built in {time.time() - started:,.0f}s: {path}")
    from .doc import write_doc
    write_doc(path)
    return path


def status(path=None):
    """Print the data directory, the databases in it, and what the current one holds."""
    print(f"data: {config.DATA_DIR}")
    databases = sorted(p for p in config.DATA_DIR.glob("*.duckdb") if p.is_file())
    if not databases:
        print("database: none")
        return
    try:
        current = Path(path) if path else config.current_db()
    except RuntimeError:
        current = None
    for database in databases:
        mark = ""
        if current is not None and database.resolve() == current.resolve():
            mark = " (current)"
        print(f"database: {database}{mark}")
    if current is None or not current.is_file():
        return
    con = duckdb.connect(str(current), read_only=True)
    info = con.execute("SELECT * FROM build_info").fetchone()
    columns = [row[0] for row in con.execute("DESCRIBE build_info").fetchall()]
    described = dict(zip(columns, info))
    print(f"snapshot: {described['snapshot']}")
    print(f"selection: {described['selection']}")
    print(f"world: {described['world']}   details: {described['details']}")
    analysis = "every citation up to the snapshot"
    if described["citation_window"] not in (None, "None"):
        analysis = f"citation window {described['citation_window']}"
    if described["exclude_self_citations"]:
        analysis += ", self-citations excluded"
    else:
        analysis += ", self-citations included"
    print(f"analysis: {analysis}")
    n = con.execute("SELECT count(*) FROM entity_works").fetchone()[0]
    scored = con.execute("""
        SELECT count(m.ncs) FROM entity_works e
        LEFT JOIN work_metrics m ON m.work_id = e.work_id
    """).fetchone()[0]
    print(f"works: {n:,} resolved, {scored:,} scored")


def _warn_if_stale(snapshot, today=None):
    today = today or date.today()
    try:
        snap = date.fromisoformat(str(snapshot))
    except ValueError:
        print(f"warning: OAM snapshot date {snapshot!r} could not be read")
        return
    age = (today - snap).days
    if age > config.SNAPSHOT_MAX_AGE_DAYS:
        print(f"warning: the OAM snapshot {snapshot} is {age} days old. "
              f"OpenAlex releases a snapshot every quarter, so a newer OAM "
              f"release probably exists.")


def _filename(name, selection, snapshot):
    base = name or _default_name(selection)
    base = re.sub(r"[^A-Za-z0-9._-]+", "-", str(base)).strip("-").lower() or "oar"
    return f"{base[:80]}-{snapshot}.duckdb"


def _default_name(selection):
    bits = []
    for key in ("institution", "author", "orcid", "country", "funder",
                "source", "subfield", "year"):
        if selection.get(key) is not None:
            bits.append(f"{key}-{_piece(selection[key])}")
    if selection.get("doi") is not None:
        bits.append(f"doi-{len(_many(selection['doi']))}")
    return "-".join(bits) or "selection"


def _piece(value):
    if isinstance(value, (str, int)) or not hasattr(value, "__iter__"):
        return value
    items = list(value)
    shown = "-".join(str(item) for item in items[:3])
    return shown if len(items) <= 3 else f"{shown}-n{len(items)}"


def _many(value):
    if value is None:
        return []
    if isinstance(value, (str, bytes)) or not hasattr(value, "__iter__"):
        return [value]
    return list(value)


def _canonical(selection):
    payload = {}
    for key, value in selection.items():
        if isinstance(value, tuple):
            value = list(value)
        payload[key] = value
    return json.dumps(payload, sort_keys=True, default=str)


def _same(dest, selection, info, world, details):
    try:
        con = duckdb.connect(str(dest), read_only=True)
        row = con.execute("""
            SELECT selection, snapshot, scope_hash, world, details,
                   citation_window, exclude_self_citations, has_citation_links
            FROM build_info
        """).fetchone()
    except duckdb.Error:
        return False
    if row is None:
        return False
    window = info["citation_window"]
    recorded = None if row[5] in (None, "None") else row[5]
    expected = None if window in (None, "None") else str(window)
    return (
        row[0] == _canonical(selection)
        and row[1] == info["snapshot"]
        and row[2] == info["scope_hash"]
        and row[3] == ("none" if world is None else world)
        and bool(row[4]) == bool(details)
        and recorded == expected
        and bool(row[6]) == bool(info["exclude_self_citations"])
        and bool(row[7]) == _links_available()
    )


def _assemble(dest, ids, info, selection, name, world, details, stats, lineage):
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.stem + ".partial.duckdb")
    for leftover in (partial, Path(str(partial) + ".wal")):
        if leftover.exists():
            leftover.unlink()
    con = duckdb.connect(str(partial))
    tmp = config.DATA_DIR / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    con.execute("SET memory_limit='8GB'")
    con.execute(f"SET temp_directory='{tmp.as_posix()}'")
    con.execute("SET preserve_insertion_order=false")
    try:
        _entity_works(con, ids)
        _copy_world(con, world)
        _cohort_stats(con)
        _entity_status(con)
        if details:
            _load_api(con, ids)
        else:
            _empty_api(con)
        _works(con, details)
        _entity_children(con)
        _lineage_table(con, lineage)
        _collab_table(con)
        _world_year(con, world)
        _citation_links(con, world)
        _build_info(con, name, selection, info, world, details, stats, True)
        install_macros(con)
        from .schema import apply_comments
        apply_comments(con)
        con.close()
    except Exception:
        con.close()
        raise
    partial.replace(dest)
    return dest


def _entity_works(con, ids):
    frame = pd.DataFrame({"work_id": pd.Series(ids, dtype="int64")})
    con.register("ids_df", frame)
    con.execute("CREATE TABLE entity_works AS SELECT work_id::BIGINT AS work_id FROM ids_df")
    con.unregister("ids_df")


def _copy_world(con, world):
    tables = dict(config.WORLD_TABLES)
    if world == "all":
        tables.update(config.WORLD_ALL_TABLES)
    for source, dest in tables.items():
        glob = parquet_glob(source).replace("'", "''")
        print(f"copying {source}")
        started = time.time()
        # updated_date is OpenAlex's last-modified date. Nothing queries it.
        keep = "COLUMNS(lambda c: c <> 'updated_date')"
        if world is None and source not in _DIMS:
            con.execute(f"""
                CREATE TABLE {dest} AS
                SELECT {keep} FROM (
                    SELECT s.* FROM read_parquet('{glob}') s
                    SEMI JOIN entity_works e ON e.work_id = s.work_id
                )
            """)
        else:
            con.execute(f"""
                CREATE TABLE {dest} AS
                SELECT {keep} FROM read_parquet('{glob}')
            """)
        if dest == "work_metrics":
            con.execute("""
                UPDATE work_metrics SET
                    ncs = NULL,
                    citation_normalized_percentile = NULL,
                    is_in_top_10_percent = NULL,
                    is_in_top_1_percent = NULL
                WHERE NOT coalesce(cohort_is_reliable, false)
            """)
        n = con.execute(f"SELECT count(*) FROM {dest}").fetchone()[0]
        print(f"  {n:,} rows in {time.time() - started:,.0f}s")


def _empty_api(con):
    _create_api(con)
    for source, dest in _API_RENAMES.items():
        con.execute(f"CREATE TABLE {dest} AS SELECT * FROM {source} WHERE FALSE")


def _create_api(con):
    """Staging tables. TEMP so they are not part of the file a query sees."""
    specs = {
        "api_works": """
            work_id BIGINT, doi VARCHAR, title VARCHAR, abstract VARCHAR,
            api_publication_year INTEGER, api_subfield INTEGER,
            api_is_proceedings BOOLEAN, publication_date DATE,
            type VARCHAR, language VARCHAR, source_id BIGINT,
            is_oa BOOLEAN, oa_status VARCHAR, cited_by_count INTEGER,
            fetched_at TIMESTAMP,
            publisher_id BIGINT, publisher_name VARCHAR, is_in_doaj BOOLEAN,
            landing_page_url VARCHAR, pdf_url VARCHAR,
            topic_id BIGINT, topic_name VARCHAR,
            is_retracted BOOLEAN, apc_list_usd DOUBLE, apc_paid_usd DOUBLE,
            volume VARCHAR, issue VARCHAR, first_page VARCHAR, last_page VARCHAR
        """,
        "api_authors": """
            work_id BIGINT, author_position INTEGER, author_id BIGINT,
            author_name VARCHAR, raw_author_name VARCHAR, orcid VARCHAR,
            is_corresponding BOOLEAN, author_position_type VARCHAR,
            country_codes VARCHAR
        """,
        "api_author_institutions": """
            work_id BIGINT, author_position INTEGER, author_id BIGINT,
            institution_id BIGINT, raw_affiliation_string VARCHAR
        """,
        "api_locations": """
            work_id BIGINT, source_id BIGINT, source_type VARCHAR,
            is_oa BOOLEAN, version VARCHAR, license VARCHAR,
            is_primary BOOLEAN, is_best BOOLEAN
        """,
        "api_funders": "work_id BIGINT, funder_id BIGINT",
        "api_counts": "work_id BIGINT, year INTEGER, cited_by_count INTEGER",
        "api_topics": """
            work_id BIGINT, topic_id BIGINT, topic_name VARCHAR, score DOUBLE,
            is_primary BOOLEAN, subfield_id BIGINT, field_id BIGINT, domain_id BIGINT
        """,
        "api_keywords": "work_id BIGINT, keyword VARCHAR, score DOUBLE",
        "api_sdgs": "work_id BIGINT, sdg_id BIGINT, sdg_name VARCHAR, score DOUBLE",
        "api_awards": """
            work_id BIGINT, award_id BIGINT, funder_id BIGINT,
            funder_award_id VARCHAR, award_name VARCHAR
        """,
    }
    for name, columns in specs.items():
        con.execute(f"CREATE TEMP TABLE {name} ({columns})")


def _load_api(con, ids):
    _create_api(con)
    buckets = {name: [] for name in _API_TABLES}
    keys = {
        "api_works": "work",
        "api_authors": "authors",
        "api_author_institutions": "author_institutions",
        "api_locations": "locations",
        "api_funders": "funders",
        "api_counts": "counts_by_year",
        "api_topics": "topics",
        "api_keywords": "keywords",
        "api_sdgs": "sdgs",
        "api_awards": "awards",
    }
    pending = 0
    for done, work_id in enumerate(ids, start=1):
        payload = fetch.read_work(work_id)
        if not payload or payload.get("_oar_missing"):
            continue
        rows = flatten.flatten_work(payload)
        for table, key in keys.items():
            value = rows[key]
            buckets[table].extend(value if isinstance(value, list) else [value])
        pending += 1
        if pending >= 2000:
            _flush(con, buckets)
            buckets = {name: [] for name in _API_TABLES}
            pending = 0
            print(f"flattened {done:,} of {len(ids):,} works")
    _flush(con, buckets)
    for source, dest in _API_RENAMES.items():
        con.execute(f"CREATE TABLE {dest} AS SELECT * FROM {source}")


def _flush(con, buckets):
    for table, columns in _API_TABLES.items():
        rows = buckets[table]
        if not rows:
            continue
        frame = pd.DataFrame(rows, columns=columns)
        for column in columns:
            if column in _INT:
                frame[column] = pd.to_numeric(frame[column], errors="coerce").astype("Int64")
        con.register("_chunk", frame)
        casts = []
        for column in columns:
            if column in _INT:
                casts.append(f"{column}::BIGINT" if column == "work_id" or column.endswith("_id")
                             else f"{column}::INTEGER")
            elif column in _DOUBLE:
                casts.append(f"try_cast({column} AS DOUBLE)")
            elif column in _BOOL:
                casts.append(f"{column}::BOOLEAN")
            elif column == "publication_date":
                casts.append(f"try_cast({column} AS DATE)")
            elif column == "fetched_at":
                casts.append(f"try_cast({column} AS TIMESTAMP)")
            else:
                casts.append(f"{column}::VARCHAR")
        con.execute(f"INSERT INTO {table} SELECT {', '.join(casts)} FROM _chunk")
        con.unregister("_chunk")


def _works(con, details):
    """OAM keeps the cohort fields. The API keeps everything it describes."""
    flag = "TRUE" if details else "FALSE"
    con.execute(f"""
        CREATE TABLE works AS
        SELECT
            e.work_id,
            api.doi,
            api.title,
            api.abstract,
            a.publication_year::INTEGER AS publication_year,
            a.subfield::INTEGER AS subfield,
            a.is_proceedings,
            api.api_publication_year::INTEGER AS api_publication_year,
            api.api_subfield::INTEGER AS api_subfield,
            api.api_is_proceedings,
            CASE
                WHEN api.work_id IS NULL THEN FALSE
                ELSE (
                    api.api_publication_year::INTEGER
                        IS DISTINCT FROM a.publication_year::INTEGER
                    OR api.api_subfield::INTEGER IS DISTINCT FROM a.subfield::INTEGER
                    OR api.api_is_proceedings IS DISTINCT FROM a.is_proceedings
                )
            END AS cohort_changed,
            CASE
                WHEN NOT {flag} THEN 'not_fetched'
                WHEN api.work_id IS NULL THEN 'missing'
                ELSE 'ok'
            END AS api_status,
            api.publication_date,
            api.type,
            api.language,
            coalesce(api.source_id, a.source_id)::BIGINT AS source_id,
            coalesce(api.is_oa, a.is_oa) AS is_oa,
            coalesce(api.oa_status, a.oa_status) AS oa_status,
            api.cited_by_count,
            api.fetched_at,
            api.publisher_id,
            api.publisher_name,
            api.is_in_doaj,
            api.landing_page_url,
            api.pdf_url,
            api.topic_id,
            api.topic_name,
            api.is_retracted,
            api.apc_list_usd,
            api.apc_paid_usd,
            api.volume,
            api.issue,
            api.first_page,
            api.last_page,
            s.in_scope,
            coalesce(s.excluded_because, []::VARCHAR[]) AS excluded_because
        FROM entity_works e
        LEFT JOIN works_attrs a ON a.work_id = e.work_id
        LEFT JOIN api_works api ON api.work_id = e.work_id
        LEFT JOIN entity_status s ON s.work_id = e.work_id
    """)


def _entity_children(con):
    con.execute("""
        CREATE TABLE entity_direct AS
        SELECT wi.work_id, wi.institution_id
        FROM work_institutions wi
        SEMI JOIN entity_works e ON e.work_id = wi.work_id
        WHERE wi.is_direct
    """)


def _lineage_table(con, lineage):
    frame = pd.DataFrame(lineage, columns=["institution_id", "root_id"])
    if frame.empty:
        frame = pd.DataFrame(
            {"institution_id": pd.Series(dtype="int64"),
             "root_id": pd.Series(dtype="int64")}
        )
    else:
        frame["institution_id"] = frame["institution_id"].astype("int64")
        frame["root_id"] = frame["root_id"].astype("int64")
    con.register("lineage_df", frame)
    con.execute("""
        CREATE TABLE entity_institutions AS
        SELECT institution_id::BIGINT AS institution_id, root_id::BIGINT AS root_id
        FROM lineage_df
    """)
    con.unregister("lineage_df")


def _collab_table(con):
    print("classifying collaborations")
    started = time.time()
    con.execute("""
        CREATE TABLE work_collab AS
        SELECT
            wi.work_id,
            count(DISTINCT wi.institution_id) AS n_inst,
            count(DISTINCT di.country_code) AS n_countries,
            coalesce(bool_or(di.type = 'company'), false) AS has_industry
        FROM work_institutions wi
        LEFT JOIN dim_institutions di ON di.institution_id = wi.institution_id
        WHERE wi.is_direct
        GROUP BY wi.work_id
    """)
    n = con.execute("SELECT count(*) FROM work_collab").fetchone()[0]
    print(f"  {n:,} works in {time.time() - started:,.0f}s")


def _world_year(con, world):
    if world is None:
        con.execute("""
            CREATE TABLE world_year (
                publication_year BIGINT, n_full BIGINT, tcs_full HUGEINT,
                w_frac DOUBLE, tcs_w_frac DOUBLE
            )
        """)
        return
    print("world baseline by year")
    con.execute("""
        CREATE TABLE world_year AS
        SELECT
            publication_year,
            count(ncs) AS n_full,
            sum(citations) FILTER (WHERE ncs IS NOT NULL) AS tcs_full,
            sum(1.0 / institutions_distinct_count) FILTER (
                WHERE ncs IS NOT NULL AND institutions_distinct_count > 0) AS w_frac,
            sum(citations * 1.0 / institutions_distinct_count) FILTER (
                WHERE ncs IS NOT NULL AND institutions_distinct_count > 0) AS tcs_w_frac
        FROM work_metrics
        GROUP BY publication_year
    """)


def _table_glob(table):
    """SQL-safe parquet glob, or None when that OAM table is not on disk."""
    try:
        pattern = parquet_glob(table)
    except (KeyError, RuntimeError, OSError):
        return None
    if not pattern or not glob.glob(pattern, recursive=True):
        return None
    return pattern.replace("'", "''")


def _links_available():
    if edges_installed() is False:
        return False
    return _table_glob("edges") is not None and _table_glob("works_attrs") is not None


def _require_links():
    """The citation links are part of the database. A download without them stops here."""
    if _links_available():
        return
    raise RuntimeError(
        "OAR needs OAM's citation links. Install them with oam.download(edges=True). "
        "The default download leaves them out, and a half-copied file does not count."
    )


def _cohort_stats(con):
    pattern = _table_glob("work_metrics")
    if pattern is None:
        raise RuntimeError("OAM work_metrics is missing, so cohort statistics cannot be built")
    print("cohort statistics")
    con.execute(f"""
        CREATE TABLE cohort_stats AS
        SELECT
            publication_year,
            subfield,
            is_proceedings,
            count(*)::BIGINT AS n_works,
            avg(citations) AS mean_citations,
            quantile_cont(citations, 0.90) AS p90,
            quantile_cont(citations, 0.99) AS p99,
            (count(*) >= 500) AS is_reliable
        FROM read_parquet('{pattern}')
        GROUP BY 1, 2, 3
    """)


def _entity_status(con):
    """Why a selected work is outside OAM's scope. Empty list means it is in scope."""
    pattern = _table_glob("works_status")
    if pattern is None:
        print("warning: OAM works_status is missing. in_scope will be null.")
        con.execute("""
            CREATE TEMP TABLE entity_status (
                work_id BIGINT, in_scope BOOLEAN, excluded_because VARCHAR[]
            )
        """)
        return
    con.execute(f"""
        CREATE TEMP TABLE entity_status AS
        SELECT
            s.work_id,
            s.in_scope,
            list_filter(
                [
                    CASE WHEN NOT s.is_english THEN 'not_english' END,
                    CASE WHEN NOT s.has_authorship THEN 'no_authorship' END,
                    CASE WHEN NOT s.has_subfield THEN 'no_subfield' END,
                    CASE WHEN NOT s.has_referenced_works THEN 'no_references' END,
                    CASE WHEN NOT s.is_core_or_proceedings THEN 'not_core_or_proceedings' END,
                    CASE WHEN NOT s.is_not_retracted THEN 'retracted' END,
                    CASE WHEN NOT s.is_not_paratext THEN 'paratext' END
                ],
                lambda x: x IS NOT NULL
            ) AS excluded_because
        FROM read_parquet('{pattern}') s
        SEMI JOIN entity_works e ON e.work_id = s.work_id
    """)


def _empty_links(con):
    con.execute("""
        CREATE TABLE citations_received (
            cited_id BIGINT, citing_id BIGINT, citing_year INTEGER,
            citing_in_entity BOOLEAN, is_author_self_citation BOOLEAN
        )
    """)
    con.execute("""
        CREATE TABLE references_made (citing_id BIGINT, cited_id BIGINT)
    """)


def _citation_links(con, world):
    """Citation links that touch the selection.

    A citing work counts only when OAM would count it: in scope, and not an
    xpack record. That is the set behind work_metrics.citations.
    """
    _require_links()
    edges = _table_glob("edges")
    attrs = _table_glob("works_attrs")
    print("citation links")
    started = time.time()
    con.execute(f"""
        CREATE TEMP TABLE counted_citers AS
        SELECT work_id
        FROM read_parquet('{attrs}')
        WHERE in_scope AND NOT coalesce(is_xpac, false)
    """)
    _empty_links(con)
    files = sorted(glob.glob(edges.replace("''", "'"), recursive=True))
    step = 200
    for start in range(0, len(files), step):
        chunk = files[start:start + step]
        con.execute("""
            INSERT INTO citations_received
            SELECT
                e.cited_id,
                e.citing_id,
                e.citing_year::INTEGER,
                e.citing_id IN (SELECT work_id FROM entity_works),
                FALSE
            FROM read_parquet(?) e
            SEMI JOIN entity_works ent ON ent.work_id = e.cited_id
            SEMI JOIN counted_citers c ON c.work_id = e.citing_id
        """, [chunk])
        con.execute("""
            INSERT INTO references_made
            SELECT e.citing_id, e.cited_id
            FROM read_parquet(?) e
            SEMI JOIN entity_works ent ON ent.work_id = e.citing_id
            SEMI JOIN counted_citers c ON c.work_id = e.citing_id
        """, [chunk])
    _flag_self_citations(con)
    if world is None:
        _citing_context(con, attrs, _table_glob("work_institutions"))
    n = con.execute("SELECT count(*) FROM citations_received").fetchone()[0]
    print(f"  {n:,} citations received in {time.time() - started:,.0f}s")


def _flag_self_citations(con):
    """An author self-citation is a link whose two works share an author."""
    authors = _table_glob("work_authors")
    if authors is None:
        print("warning: OAM work_authors is missing, so self-citations are not flagged")
        return
    con.execute(f"""
        CREATE TEMP TABLE link_authors AS
        SELECT a.work_id, a.author_id
        FROM read_parquet('{authors}') a
        WHERE a.work_id IN (
            SELECT cited_id FROM citations_received
            UNION
            SELECT citing_id FROM citations_received
        )
    """)
    con.execute("""
        CREATE TEMP TABLE self_pairs AS
        SELECT DISTINCT d.work_id AS cited_id, c.work_id AS citing_id
        FROM link_authors d
        JOIN citations_received r ON r.cited_id = d.work_id
        JOIN link_authors c
          ON c.work_id = r.citing_id AND c.author_id = d.author_id
    """)
    con.execute("""
        UPDATE citations_received
        SET is_author_self_citation = TRUE
        WHERE (cited_id, citing_id) IN (SELECT cited_id, citing_id FROM self_pairs)
    """)


def _citing_context(con, attrs, institutions):
    """world=None keeps only the selection. Add the works that cite it, so
    "cited by who" can still be answered."""
    con.execute(f"""
        INSERT INTO works_attrs BY NAME
        SELECT COLUMNS(lambda c: c <> 'updated_date') FROM (
            SELECT s.*
            FROM read_parquet('{attrs}') s
            SEMI JOIN (SELECT DISTINCT citing_id AS work_id FROM citations_received) c
              ON c.work_id = s.work_id
            ANTI JOIN works_attrs a ON a.work_id = s.work_id
        )
    """)
    if institutions is None:
        return
    con.execute(f"""
        INSERT INTO work_institutions BY NAME
        SELECT COLUMNS(lambda c: c <> 'updated_date') FROM (
            SELECT s.*
            FROM read_parquet('{institutions}') s
            SEMI JOIN (SELECT DISTINCT citing_id AS work_id FROM citations_received) c
              ON c.work_id = s.work_id
            ANTI JOIN work_institutions w
              ON w.work_id = s.work_id AND w.institution_id = s.institution_id
        )
    """)


def _build_info(con, name, selection, info, world, details, stats, has_links):
    changed = con.execute(
        "SELECT count(*) FROM works WHERE cohort_changed"
    ).fetchone()[0]
    missing = con.execute(
        "SELECT count(*) FROM works WHERE api_status = 'missing'"
    ).fetchone()[0]
    resolved = con.execute("SELECT count(*) FROM entity_works").fetchone()[0]
    received = con.execute("SELECT count(*) FROM citations_received").fetchone()[0]
    fetched_from, fetched_to = con.execute(
        "SELECT min(fetched_at), max(fetched_at) FROM works"
    ).fetchone()
    window = info["citation_window"]
    con.execute("""
        CREATE TABLE build_info (
            name VARCHAR, selection VARCHAR, snapshot VARCHAR,
            oam_version VARCHAR, scope_hash VARCHAR,
            citation_window VARCHAR, exclude_self_citations BOOLEAN,
            world VARCHAR, details BOOLEAN, built_at TIMESTAMP,
            n_resolved BIGINT, n_requests BIGINT, n_fetched BIGINT,
            n_cached BIGINT, n_refetched BIGINT,
            n_cohort_changed BIGINT, n_missing BIGINT,
            has_citation_links BOOLEAN, fetched_from TIMESTAMP,
            fetched_to TIMESTAMP, n_citations_received BIGINT
        )
    """)
    con.execute(
        "INSERT INTO build_info VALUES "
        "(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            name, _canonical(selection), info["snapshot"], info["oam_version"],
            info["scope_hash"],
            None if window is None else str(window),
            bool(info["exclude_self_citations"]),
            "none" if world is None else world,
            bool(details),
            datetime.now(timezone.utc),
            resolved, stats.get("requests", 0), stats.get("fetched", 0),
            stats.get("cached", 0), stats.get("refetched", 0),
            changed, missing,
            bool(has_links), fetched_from, fetched_to, received,
        ],
    )


def _report(path, snapshot):
    con = duckdb.connect(str(path), read_only=True)
    resolved, scored, changed, missing, requests, links = con.execute("""
        SELECT
            (SELECT count(*) FROM entity_works),
            (SELECT count(m.ncs) FROM entity_works e
             LEFT JOIN work_metrics m ON m.work_id = e.work_id),
            (SELECT count(*) FROM works WHERE cohort_changed),
            (SELECT count(*) FROM works WHERE api_status = 'missing'),
            (SELECT n_requests FROM build_info),
            (SELECT n_citations_received FROM build_info)
    """).fetchone()
    print(f"works resolved: {resolved:,}")
    print(f"works scored: {scored:,}")
    print(f"{_share(changed, resolved)} changed cohort since the snapshot of {snapshot}")
    print(f"{_share(missing, resolved)} missing from the OpenAlex API")
    print(f"API requests: {requests:,}")
    print(f"citations received: {links:,}")
    print(f"database: {path} ({path.stat().st_size / 1e9:.2f} GB)")


def _share(count, total):
    if not total:
        return f"0% ({count:,})"
    return f"{100.0 * count / total:.1f}% ({count:,})"
