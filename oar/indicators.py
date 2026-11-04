"""The indicators, the baselines and the partner lists.

The SQL they share lives in ``oar/sql/macros.sql``. A build stores the usual
shapes as table macros, so a SQL client gets the same numbers:

    SELECT * FROM indicators_by_year();
    SELECT * FROM indicators_overall();
    SELECT * FROM baseline_world_by_year();
    SELECT * FROM baseline_country_by_year('CH');

Impact counts a work when its normalised score is present. A paper in a cohort
smaller than 500 keeps its row and its raw citation count, but the score, the
percentile and the top-10% and top-1% flags are NULL, so averages skip it.
``P_all`` counts every work in the group, of every OpenAlex type, including
datasets and software. ``P_scored`` is ``count(ncs)``, and it matches
``oam.aggregate(...).P_full``.
"""

from importlib.resources import files
from string import Template

from . import config
from .db import connect
from .ids import numeric_id, work_id

_SQL = Template(files("oar").joinpath("sql/macros.sql").read_text())

_COLLAB_ENTITY = """
collab AS (
    SELECT
        c.work_id,
        count(DISTINCT c.institution_id) AS n_inst,
        count(DISTINCT di.country_code) AS n_countries,
        coalesce(bool_or(di.type = 'company'), false) AS has_industry
    FROM (
        SELECT
            d.work_id,
            CASE WHEN l.root_id IS NOT NULL THEN l.root_id ELSE d.institution_id END
                AS institution_id
        FROM entity_direct d
        JOIN ids ON ids.work_id = d.work_id
        LEFT JOIN (${lineage}) l ON l.institution_id = d.institution_id
    ) c
    LEFT JOIN dim_institutions di ON di.institution_id = c.institution_id
    GROUP BY c.work_id
)
""".strip()

_COLLAB_WORLD = """
collab AS (
    SELECT c.work_id, c.n_inst, c.n_countries,
           coalesce(c.has_industry, false) AS has_industry
    FROM work_collab c
    JOIN ids ON ids.work_id = c.work_id
)
""".strip()

_LINEAGE = ("SELECT institution_id, min(root_id) AS root_id "
            "FROM entity_institutions GROUP BY institution_id")
_NO_LINEAGE = ("SELECT NULL::BIGINT AS institution_id, NULL::BIGINT AS root_id "
               "WHERE FALSE")

_LOCATION_FLAGS = (
    ("any_repo", "green_repository"),
    ("submitted", "green_submitted"),
    ("accepted", "green_accepted"),
    ("published", "green_published"),
)


def _groups(by):
    if by is None or by == []:
        return []
    groups = [by] if isinstance(by, str) else list(by)
    unknown = [g for g in groups if g not in config.GROUPABLE]
    if unknown:
        raise ValueError(
            f"cannot group by {unknown}; choose from {list(config.GROUPABLE)}"
        )
    return groups


def _location_sql(with_locations):
    """Columns for a repository copy. Empty when the scope has no locations."""
    if not with_locations:
        return "", ""
    defined, outer = [], []
    for flag, name in _LOCATION_FLAGS:
        defined.append(
            f"sum(CASE WHEN {flag} THEN 1 ELSE 0 END) AS P_{name}_full"
        )
        defined.append(
            f"100.0 * sum(CASE WHEN {flag} THEN 1 ELSE 0 END) "
            f"/ nullif(count(*), 0) AS PP_{name}_full"
        )
        defined.append(
            f"sum(CASE WHEN {flag} AND w_frac IS NOT NULL THEN w_frac ELSE 0 END) "
            f"AS P_{name}_frac"
        )
        defined.append(
            f"100.0 * sum(CASE WHEN {flag} AND w_frac IS NOT NULL THEN w_frac ELSE 0 END) "
            f"/ nullif(sum(w_frac) FILTER (WHERE w_frac IS NOT NULL), 0) AS PP_{name}_frac"
        )
        for prefix in ("P_", "PP_"):
            for counting in ("full", "frac"):
                outer.append(f"a.{prefix}{name}_{counting}")
    return ",\n        " + ",\n        ".join(defined), ",\n    " + ",\n    ".join(outer)


def indicator_sql(scope, groups, with_locations=True, collab="entity", lineage=None):
    """The indicator SELECT. ``scope`` is a query returning ``work_id``."""
    group_select = "".join(f"{g}, " for g in groups)
    group_by = f"GROUP BY {', '.join(groups)}" if groups else ""
    group_select_w = "".join(f"w.{g}, " for g in groups)
    group_by_w = f"GROUP BY {', '.join(f'w.{g}' for g in groups)}" if groups else ""
    if groups:
        over = (f"PARTITION BY {', '.join(groups)} "
                f"ORDER BY coalesce(citations, 0) DESC, work_id")
        join = " AND ".join(
            f"a.{g} IS NOT DISTINCT FROM h.{g}" for g in groups
        )
        join_e = " AND ".join(
            f"a.{g} IS NOT DISTINCT FROM e.{g}" for g in groups
        )
    else:
        over = "ORDER BY coalesce(citations, 0) DESC, work_id"
        join = "TRUE"
        join_e = "TRUE"
    if "subfield" in groups:
        others = [g for g in groups if g != "subfield"]
        order = "ORDER BY " + ", ".join(others + ["P_all DESC", "subfield"])
    elif groups:
        order = "ORDER BY " + ", ".join(groups)
    else:
        order = ""
    location_cols, location_outer = _location_sql(with_locations)
    collab_sql = _COLLAB_ENTITY if collab == "entity" else _COLLAB_WORLD
    if collab == "entity":
        collab_sql = Template(collab_sql).substitute(lineage=lineage or _LINEAGE)
    return _SQL.substitute(
        scope=scope,
        collab=collab_sql,
        group_select=group_select,
        group_by=group_by,
        group_by_h=group_by,
        group_select_w=group_select_w,
        group_by_w=group_by_w,
        over=over,
        join_h=join,
        join_e=join_e,
        group_select_a="".join(f"a.{g}, " for g in groups),
        location_cols=location_cols,
        location_outer=location_outer,
        order=order,
    )


def _keep(frame, counting):
    if counting == "both":
        return frame
    if counting not in ("full", "frac"):
        raise ValueError("counting must be 'full' or 'frac'")
    other = "_frac" if counting == "full" else "_full"
    drop = [column for column in frame.columns if column.endswith(other)]
    return frame.drop(columns=drop)


def _with_names(con, frame, groups):
    if "subfield" not in groups or frame.empty:
        return frame
    names = con.execute(
        "SELECT subfield_id AS subfield, subfield_name FROM dim_topics"
    ).fetchdf()
    frame = frame.merge(names, on="subfield", how="left")
    columns = frame.columns.tolist()
    columns.remove("subfield_name")
    columns.insert(columns.index("subfield") + 1, "subfield_name")
    return frame[columns]


def _ids_sql(ids):
    if ids is None:
        return "SELECT work_id FROM entity_works"
    numbers = _parse_ids(ids)
    if not numbers:
        raise ValueError("ids is empty")
    values = ", ".join(f"({n})" for n in numbers)
    return f"SELECT * FROM (VALUES {values}) AS t(work_id)"


def _parse_ids(ids):
    if hasattr(ids, "tolist"):
        ids = ids.tolist()
    return [work_id(value) for value in ids]


def _open(path):
    return connect(path)


def indicators(ids=None, by="publication_year", counting="full", path=None):
    """One row of indicators per group. ``ids`` defaults to the built entity.

    by        a column, a list of columns, or None for a single row
    counting  "full" gives every work weight 1. "frac" weights a shared
              work by 1/institutions_distinct_count
    """
    groups = _groups(by)
    con = _open(path)
    sql = indicator_sql(
        _ids_sql(ids), groups, with_locations=True, collab="entity",
    )
    frame = _keep(con.execute(sql).fetchdf(), counting)
    return _with_names(con, frame, groups)


def baseline(country=None, institution=None, author=None, funder=None,
             source=None, year=None, subfield=None, world=False, ids=None,
             by="publication_year", counting="full", path=None):
    """The same indicators for a reference set: the world, a country, or a peer.

    A database built with ``world=None`` has no baselines. Author and ORCID
    peers need a database built with ``world='all'``.
    """
    groups = _groups(by)
    con = _open(path)
    mode = con.execute("SELECT world FROM build_info").fetchone()[0]
    if mode == "none" and ids is None:
        raise RuntimeError(
            "this database was built with world=None, so it has no world, "
            "country or peer baselines. Rebuild with world='ids'."
        )
    scope = _baseline_scope(
        con, country=country, institution=institution, author=author,
        funder=funder, source=source, year=year, subfield=subfield,
        world=world, ids=ids,
    )
    sql = indicator_sql(
        scope, groups, with_locations=False, collab="world", lineage=_NO_LINEAGE,
    )
    frame = _keep(con.execute(sql).fetchdf(), counting)
    return _with_names(con, frame, groups)


def _baseline_scope(con, country, institution, author, funder, source,
                    year, subfield, world, ids):
    chosen = [("world", world), ("country", country), ("institution", institution),
              ("author", author), ("funder", funder), ("source", source), ("ids", ids)]
    given = [name for name, value in chosen if value not in (None, False, [])]
    if len(given) != 1:
        raise ValueError(
            "baseline() needs one of world=True, country=, institution=, "
            "author=, funder=, source= or ids="
        )
    filters = []
    if year is not None:
        filters.append(_year_sql(year))
    if subfield is not None:
        filters.append(_in("a.subfield", _numbers(subfield)))
    where = (" AND " + " AND ".join(filters)) if filters else ""

    if world:
        scope = "SELECT work_id FROM works_attrs a"
        if filters:
            scope += " WHERE " + " AND ".join(filters)
        return scope
    if ids is not None:
        scope = _ids_sql(ids)
        if not filters:
            return scope
        return (f"SELECT i.work_id FROM ({scope}) i "
                f"JOIN works_attrs a ON a.work_id = i.work_id WHERE "
                + " AND ".join(filters))
    if country is not None:
        codes = [_country(value) for value in _many(country)]
        scope = (
            "SELECT DISTINCT wi.work_id FROM work_institutions wi "
            "JOIN dim_institutions di ON di.institution_id = wi.institution_id "
            f"WHERE {_in('di.country_code', codes)}"
        )
    elif institution is not None:
        numbers = _id_list(institution, "I", "institution")
        scope = ("SELECT DISTINCT work_id FROM work_institutions "
                 f"WHERE {_in('institution_id', numbers)}")
    elif author is not None:
        _require_table(con, "work_authors_world", "an author baseline")
        numbers = _id_list(author, "A", "author")
        scope = ("SELECT DISTINCT work_id FROM work_authors_world "
                 f"WHERE {_in('author_id', numbers)}")
    elif funder is not None:
        numbers = _id_list(funder, "F", "funder")
        scope = ("SELECT DISTINCT work_id FROM work_funders_world "
                 f"WHERE {_in('funder_id', numbers)}")
    else:
        numbers = _id_list(source, "S", "source")
        scope = ("SELECT work_id FROM works_attrs "
                 f"WHERE {_in('source_id', numbers)}")
    if not filters:
        return scope
    return (f"SELECT s.work_id FROM ({scope}) s "
            f"JOIN works_attrs a ON a.work_id = s.work_id WHERE "
            + " AND ".join(filters))


def partners(level="institution", ids=None, top=50, path=None):
    """Who the entity publishes with. ``level`` is ``institution`` or ``country``.

    Co-author counts come from the API tables, so they are empty when the
    database was built with ``details=False``. The entity's own sub-units are
    not listed as partners.
    """
    if level not in ("institution", "country"):
        raise ValueError("level must be 'institution' or 'country'")
    con = _open(path)
    scope = _ids_sql(ids)
    limit = int(top)
    direct = f"""
        WITH ids AS ({scope}),
        lineage AS ({_LINEAGE}),
        direct AS (
            SELECT d.work_id,
                   CASE WHEN l.root_id IS NOT NULL THEN l.root_id
                        ELSE d.institution_id END AS institution_id
            FROM entity_direct d
            JOIN ids ON ids.work_id = d.work_id
            LEFT JOIN lineage l ON l.institution_id = d.institution_id
        )
    """
    if level == "country":
        sql = direct + f"""
            SELECT di.country_code,
                   count(DISTINCT d.work_id) AS works
            FROM direct d
            JOIN dim_institutions di ON di.institution_id = d.institution_id
            WHERE d.institution_id NOT IN (SELECT root_id FROM lineage)
              AND di.country_code IS NOT NULL
            GROUP BY di.country_code
            ORDER BY works DESC, di.country_code
            LIMIT {limit}
        """
        return con.execute(sql).fetchdf()
    sql = direct + f"""
        SELECT
            p.institution_id AS partner_id,
            di.display_name,
            di.country_code,
            di.type,
            p.works,
            p.coauthors
        FROM (
            SELECT
                d.institution_id,
                count(DISTINCT d.work_id) AS works,
                count(DISTINCT wai.author_id) AS coauthors
            FROM direct d
            LEFT JOIN work_author_institutions wai
                   ON wai.work_id = d.work_id
                  AND wai.institution_id = d.institution_id
            WHERE d.institution_id NOT IN (SELECT root_id FROM lineage)
            GROUP BY d.institution_id
        ) p
        LEFT JOIN dim_institutions di ON di.institution_id = p.institution_id
        ORDER BY p.works DESC, p.institution_id
        LIMIT {limit}
    """
    return con.execute(sql).fetchdf()


def works(ids=None, path=None):
    """One row per work: the descriptive fields next to the OAM scores."""
    con = _open(path)
    scope = _ids_sql(ids)
    return con.execute(f"""
        SELECT
            w.work_id, w.doi, w.title, w.publication_year, w.publication_date,
            w.type, w.language, w.subfield, t.subfield_name,
            w.is_proceedings, w.source_id, s.display_name AS source_name,
            w.is_oa, w.oa_status, w.cited_by_count,
            w.cohort_changed, w.api_status,
            w.api_publication_year, w.api_subfield, w.api_is_proceedings,
            m.citations, m.ncs, m.citation_normalized_percentile,
            m.is_in_top_10_percent, m.is_in_top_1_percent,
            m.cohort_is_reliable, m.institutions_distinct_count,
            w.abstract
        FROM works w
        JOIN ({scope}) i ON i.work_id = w.work_id
        LEFT JOIN work_metrics m ON m.work_id = w.work_id
        LEFT JOIN dim_topics t ON t.subfield_id = w.subfield
        LEFT JOIN dim_sources s ON s.source_id = w.source_id
        ORDER BY w.publication_year, w.work_id
    """).fetchdf()


def install_macros(con):
    """Store the entity and baseline queries in the database, for a SQL client."""
    specs = {
        "indicators_by_year": indicator_sql(
            "SELECT work_id FROM entity_works", ["publication_year"],
            with_locations=True, collab="entity"),
        "indicators_overall": indicator_sql(
            "SELECT work_id FROM entity_works", [],
            with_locations=True, collab="entity"),
        "baseline_world_by_year": indicator_sql(
            "SELECT work_id FROM works_attrs", ["publication_year"],
            with_locations=False, collab="world", lineage=_NO_LINEAGE),
    }
    for name, sql in specs.items():
        con.execute(f"CREATE OR REPLACE MACRO {name}() AS TABLE {sql}")
    country = indicator_sql(
        "SELECT DISTINCT wi.work_id FROM work_institutions wi "
        "JOIN dim_institutions di ON di.institution_id = wi.institution_id "
        "WHERE di.country_code = cc",
        ["publication_year"], with_locations=False, collab="world",
        lineage=_NO_LINEAGE,
    )
    con.execute(
        f"CREATE OR REPLACE MACRO baseline_country_by_year(cc) AS TABLE {country}"
    )


def _many(value):
    if isinstance(value, (str, bytes)) or not hasattr(value, "__iter__"):
        return [value]
    return list(value)


def _numbers(value):
    return [int(v) for v in _many(value)]


def _id_list(value, letter, name):
    numbers = []
    for item in _many(value):
        number = numeric_id(item, letter=letter)
        if number is None:
            raise ValueError(f"{name}: not an OpenAlex id: {item!r}")
        numbers.append(number)
    return numbers


def _country(value):
    code = str(value).strip().upper()
    if len(code) == 2 and code.isalpha():
        return code
    raise ValueError(f"country={value!r} must be a two-letter country code")


def _in(column, values):
    rendered = []
    for value in values:
        if isinstance(value, str):
            rendered.append("'" + value.replace("'", "''") + "'")
        else:
            rendered.append(str(int(value)))
    if len(rendered) == 1:
        return f"{column} = {rendered[0]}"
    return f"{column} IN ({', '.join(rendered)})"


def _year_sql(year):
    """A list is those years. A tuple or ``2014-2023`` is the range between them."""
    if isinstance(year, list):
        return _in("a.publication_year", [int(v) for v in year])
    if isinstance(year, tuple):
        low, high = int(year[0]), int(year[1])
    elif isinstance(year, str) and "-" in year:
        low_s, high_s = year.split("-", 1)
        low, high = int(low_s), int(high_s)
    else:
        return f"a.publication_year = {int(year)}"
    if low > high:
        raise ValueError(f"year={year!r} starts after it ends")
    return f"a.publication_year BETWEEN {low} AND {high}"


def _require_table(con, table, purpose):
    found = con.execute(
        "SELECT count(*) FROM information_schema.tables WHERE table_name = ?",
        [table],
    ).fetchone()[0]
    if not found:
        raise RuntimeError(
            f"{purpose} needs {table}. Rebuild with world='all' to copy it."
        )

