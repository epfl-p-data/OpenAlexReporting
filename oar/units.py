"""Attach an organisation's own units to a database.

OpenAlex does not know the labs and schools of a university. Two CSV files do:
one lists the units and their hierarchy, the other says which publication
belongs to which unit. Both are optional. A database built without them is the
same file it always was.
"""

import csv
import glob
from pathlib import Path

import pandas as pd

from .ids import clean_doi, numeric_id
from .oamdata import parquet_glob, snapshot_info

TABLES = ("dim_units", "work_units", "work_units_unmatched")
_UNIT_COLUMNS = ("unit_id", "name", "level", "parent_id")


def add_units(path, units, work_units):
    """Add units to a database that is already built, or replace the ones it has.

    units       CSV with unit_id and name, and optionally level and parent_id.
    work_units  CSV with unit_id, and doi or openalex_id or both.

    Nothing is fetched and no score changes. The guide is written again. The
    rows that match no work go to ``<database stem>-units-unmatched.csv``, and
    the rows matched to a work outside the selection to ``-units-outside.csv``.
    """
    files = read_units(units, work_units)
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"no database at {path}")
    attach_to(path, files)
    from .doc import write_doc
    write_doc(path)
    return path


def attach_to(path, files):
    import duckdb
    con = duckdb.connect(str(path))
    try:
        reports = attach(con, files)
    finally:
        con.close()
    write_reports(path, reports)


def read_units(units, work_units):
    """Read and check both files. A problem stops here, before anything is built."""
    if units is None or work_units is None:
        raise ValueError("units and work_units go together: give both files, or neither")
    header, dim = _read_csv(units, required=("unit_id", "name"))
    _check_units(dim, units)

    columns, links = _read_csv(work_units, required=("unit_id",))
    if "doi" not in columns and "openalex_id" not in columns:
        raise ValueError(f"{work_units} needs a doi column, an openalex_id column, or both")
    _stop(work_units, "rows have no unit_id",
          [_line(i) for i, row in enumerate(links) if not row["unit_id"]])
    known = {row["unit_id"] for row in dim}
    _stop(work_units, f"unit_id values are not in {units}",
          sorted({row["unit_id"] for row in links} - known))
    ids = [row.get("openalex_id") for row in links]
    numbers = [numeric_id(value, letter="W") if value else None for value in ids]
    _stop(work_units, "openalex_id values are not OpenAlex work ids, such as W2741809807",
          [f"{value} ({_line(i)})" for i, (value, number) in enumerate(zip(ids, numbers))
           if value and number is None])
    return {
        "units": pd.DataFrame({
            column: pd.Series([row.get(column) for row in dim], dtype="string")
            for column in _UNIT_COLUMNS
        }),
        "rows": pd.DataFrame({
            "line": pd.Series(range(len(links)), dtype="int64"),
            "unit_id": pd.Series([row["unit_id"] for row in links], dtype="string"),
            "doi": pd.Series([clean_doi(row.get("doi")) for row in links], dtype="string"),
            "openalex_id": pd.Series(numbers, dtype="Int64"),
        }),
        "columns": columns,
        "links": links,
    }


def _read_csv(path, required):
    """Header and rows of a CSV, every value as text, and empty as None.

    A comma, a semicolon or a tab separates the columns, whichever the header uses.
    """
    with open(path, newline="", encoding="utf-8-sig") as handle:
        first = handle.readline()
        handle.seek(0)
        delimiter = max(",;\t", key=first.count)
        reader = csv.reader(handle, delimiter=delimiter)
        header = [name.strip().lower() for name in next(reader, [])]
        missing = [name for name in required if name not in header]
        if missing:
            raise ValueError(
                f"{path} has no column {', '.join(missing)}. "
                f"Its columns are: {', '.join(header) or 'none'}"
            )
        rows = []
        for values in reader:
            if not any(value.strip() for value in values):
                continue
            row = {name: None for name in header}
            for name, value in zip(header, values):
                row[name] = value.strip() or None
            rows.append(row)
    return header, rows


def _check_units(dim, path):
    _stop(path, "rows have no unit_id",
          [_line(i) for i, row in enumerate(dim) if not row["unit_id"]])
    _stop(path, "units have no name", [row["unit_id"] for row in dim if not row["name"]])
    parents = {}
    repeated = []
    for row in dim:
        if row["unit_id"] in parents:
            repeated.append(row["unit_id"])
        parents[row["unit_id"]] = row.get("parent_id")
    _stop(path, "unit_id values are repeated", sorted(set(repeated)))
    _stop(path, "parent_id values are not units",
          sorted({p for p in parents.values() if p is not None and p not in parents}))
    cleared = set()
    for unit in parents:
        trail = []
        while unit is not None and unit not in cleared:
            if unit in trail:
                loop = trail[trail.index(unit):] + [unit]
                raise ValueError(f"{path}: a unit is its own ancestor: {' > '.join(loop)}")
            trail.append(unit)
            unit = parents[unit]
        cleared.update(trail)


def _line(index):
    """Line number of a row, counting the header."""
    return f"line {index + 2}"


def _stop(path, problem, values):
    values = list(values)
    if values:
        shown = ", ".join(str(value) for value in values[:5])
        more = ", ..." if len(values) > 5 else ""
        raise ValueError(f"{path}: {len(values):,} {problem}: {shown}{more}")


def attach(con, files):
    """Write the unit tables in one transaction. Returns the rows for the two reports."""
    con.register("units_df", files["units"])
    con.register("rows_df", files["rows"])
    con.execute("BEGIN")
    try:
        for table in TABLES:
            con.execute(f"DROP TABLE IF EXISTS {table}")
        columns = ", ".join(f"{column}::VARCHAR AS {column}" for column in _UNIT_COLUMNS)
        con.execute(f"CREATE TABLE dim_units AS SELECT {columns} FROM units_df")
        _match(con)
        # A work of a lab is also a work of everything above the lab. Storing
        # those rows makes a unit's total one filter, with each work once.
        con.execute("""
            CREATE TABLE work_units AS
            WITH RECURSIVE above AS (
                SELECT unit_id, unit_id AS ancestor_id FROM dim_units
                UNION ALL
                SELECT a.unit_id, d.parent_id
                FROM above a
                JOIN dim_units d ON d.unit_id = a.ancestor_id
                WHERE d.parent_id IS NOT NULL
            )
            SELECT
                a.ancestor_id AS unit_id,
                r.work_id::BIGINT AS work_id,
                bool_or(a.ancestor_id = r.unit_id) AS is_direct,
                r.work_id IN (SELECT work_id FROM entity_works) AS in_selection
            FROM (SELECT DISTINCT unit_id, work_id FROM unit_rows WHERE reason IS NULL) r
            JOIN above a USING (unit_id)
            GROUP BY ALL
            ORDER BY 1, 2
        """)
        con.execute("""
            CREATE TABLE work_units_unmatched AS
            SELECT unit_id::VARCHAR AS unit_id, doi::VARCHAR AS doi,
                   openalex_id::BIGINT AS openalex_id, reason,
                   work_id::BIGINT AS work_id
            FROM unit_rows
            WHERE reason IS NOT NULL
            ORDER BY line
        """)
        found = con.execute("""
            SELECT line, reason, work_id FROM unit_rows
            WHERE reason IS NOT NULL ORDER BY line
        """).fetchall()
        outside = con.execute("""
            SELECT line, work_id FROM unit_rows
            WHERE reason IS NULL AND NOT selected ORDER BY line
        """).fetchall()
        _report(con)
        for table in ("unit_rows", "unit_dois", "unit_ids"):
            con.execute(f"DROP TABLE {table}")
        from .schema import apply_comments
        apply_comments(con)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise
    finally:
        con.unregister("units_df")
        con.unregister("rows_df")
    columns = files["columns"] + ["reason", "found_openalex_id"]
    reports = {"unmatched": (columns, []), "outside": (columns, [])}
    for line, reason, work in found:
        reports["unmatched"][1].append(_report_row(files, line, reason, work))
    for line, work in outside:
        reports["outside"][1].append(_report_row(files, line, "outside_selection", work))
    return reports


def _report_row(files, line, reason, work):
    row = dict(files["links"][line])
    row["reason"] = reason
    row["found_openalex_id"] = None if work is None else f"W{work}"
    return row


def _match(con):
    """Give every input row a work id, or the reason it has none.

    A row matches a work by its OpenAlex id or its DOI, the id first, and a
    work of the selection before any other. Several works can carry one DOI,
    usually a stray copy of the same paper. The row then takes one of them, in
    OAM's scope if there is one, so the paper is counted once.

    A work outside the selection is kept, flagged, when the database holds the
    world: its year and its score are there. A database built with world=None
    could say nothing about it, so the row is reported instead.
    """
    doi_source, id_source = _world_sources(con)
    has_world = con.execute("SELECT world <> 'none' FROM build_info").fetchone()[0]
    if doi_source is None:
        print("warning: OpenAlex's DOIs are not at hand, so a DOI outside the selection "
              "is reported as not_found. They come from the database when it is built "
              "with world='all', or from the OAM snapshot it was built from.")
    dois = ["SELECT doi, work_id FROM works WHERE doi IS NOT NULL"]
    if doi_source:
        dois.append(f"SELECT doi, work_id FROM {doi_source}")
    con.execute(f"""
        CREATE TEMP TABLE unit_dois AS
        SELECT d.doi, d.work_id, e.work_id IS NOT NULL AS selected
        FROM ({' UNION ALL '.join(dois)}) d
        SEMI JOIN (SELECT DISTINCT doi FROM rows_df WHERE doi IS NOT NULL) r ON r.doi = d.doi
        LEFT JOIN entity_works e ON e.work_id = d.work_id
        LEFT JOIN works w ON w.work_id = d.work_id
        QUALIFY row_number() OVER (
            PARTITION BY d.doi
            ORDER BY selected DESC, coalesce(w.in_scope, false) DESC, d.work_id
        ) = 1
    """)
    ids = ["SELECT work_id FROM entity_works"]
    if id_source:
        ids.append(f"SELECT work_id FROM {id_source}")
    con.execute(f"""
        CREATE TEMP TABLE unit_ids AS
        SELECT DISTINCT a.work_id, e.work_id IS NOT NULL AS selected
        FROM ({' UNION ALL '.join(ids)}) a
        SEMI JOIN (SELECT DISTINCT openalex_id FROM rows_df WHERE openalex_id IS NOT NULL) r
          ON r.openalex_id = a.work_id
        LEFT JOIN entity_works e ON e.work_id = a.work_id
    """)
    con.execute("""
        CREATE TEMP TABLE unit_rows AS
        SELECT
            r.line, r.unit_id, r.doi, r.openalex_id,
            CASE WHEN i.selected THEN i.work_id
                 WHEN d.selected THEN d.work_id
                 ELSE coalesce(i.work_id, d.work_id) END AS work_id,
            coalesce(i.selected OR d.selected, i.selected, d.selected, false) AS selected,
            CASE
                WHEN i.selected OR d.selected THEN NULL
                WHEN r.doi IS NULL AND r.openalex_id IS NULL THEN 'no_identifier'
                WHEN (i.work_id IS NOT NULL OR d.work_id IS NOT NULL) AND $world THEN NULL
                WHEN i.work_id IS NOT NULL OR d.work_id IS NOT NULL THEN 'not_in_selection'
                WHEN (r.doi IS NULL OR $dois) AND (r.openalex_id IS NULL OR $ids)
                    THEN 'not_in_openalex'
                ELSE 'not_found'
            END AS reason
        FROM rows_df r
        LEFT JOIN unit_ids i ON i.work_id = r.openalex_id
        LEFT JOIN unit_dois d ON d.doi = r.doi
    """, {"dois": bool(doi_source), "ids": bool(id_source), "world": bool(has_world)})


def _world_sources(con):
    """Where every OpenAlex DOI and work id can be read, or None.

    They are not needed to match. They tell a paper OpenAlex gives to someone
    else from a paper OpenAlex does not have. The database has them when it
    was built with world="all" (DOIs) or with a world at all (ids). Otherwise
    OAM has them, when the snapshot this database came from is still installed.
    """
    world, snapshot = con.execute("SELECT world, snapshot FROM build_info").fetchone()
    tables = {row[0] for row in con.execute("""
        SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'
    """).fetchall()}
    doi_source = "work_doi" if "work_doi" in tables else None
    id_source = "works_attrs" if world != "none" else None
    if doi_source and id_source:
        return doi_source, id_source
    try:
        installed = str(snapshot_info()["snapshot"]) == str(snapshot)
    except (ImportError, KeyError, RuntimeError, OSError):
        installed = False
    if installed:
        doi_source = doi_source or _parquet("work_doi")
        id_source = id_source or _parquet("works_attrs")
    return doi_source, id_source


def _parquet(table):
    try:
        pattern = parquet_glob(table)
    except (ImportError, KeyError, RuntimeError, OSError):
        return None
    if not pattern or not glob.glob(pattern, recursive=True):
        return None
    escaped = pattern.replace("'", "''")
    return f"read_parquet('{escaped}')"


def summary(con):
    """Matched publication-unit pairs and their works, inside the selection and
    outside it, then the unmatched rows by reason."""
    matched = con.execute("""
        SELECT in_selection, count(*), count(DISTINCT work_id)
        FROM work_units WHERE is_direct GROUP BY in_selection
    """).fetchall()
    matched = {inside: (pairs, works) for inside, pairs, works in matched}
    matched = (matched.get(True, (0, 0)), matched.get(False, (0, 0)))
    reasons = con.execute("""
        SELECT reason, count(*),
               count(DISTINCT coalesce('W' || openalex_id, doi))
        FROM work_units_unmatched GROUP BY reason ORDER BY 2 DESC, reason
    """).fetchall()
    return matched, reasons


def _report(con):
    units = con.execute("SELECT count(*) FROM dim_units").fetchone()[0]
    rows, matched, works, outside = con.execute("""
        SELECT count(*), count(*) FILTER (WHERE reason IS NULL),
               count(DISTINCT work_id) FILTER (WHERE reason IS NULL),
               count(DISTINCT work_id) FILTER (WHERE reason IS NULL AND NOT selected)
        FROM unit_rows
    """).fetchone()
    share = f"{100 * matched / rows:.1f}%" if rows else "0%"
    print(f"units: {units:,}")
    print(f"publication-unit rows matched: {matched:,} of {rows:,} ({share}), "
          f"on {works:,} works")
    print(f"  {works - outside:,} works of the selection, and {outside:,} works "
          f"OpenAlex does not attribute to it")
    for reason, n, _publications in summary(con)[1]:
        print(f"  {reason}: {n:,} rows")


def write_reports(path, reports):
    """Two CSV files beside the database, each with every column the rows came with:
    the rows that matched nothing, and the rows matched outside the selection."""
    labels = {"unmatched": "unmatched publications",
              "outside": "publications outside the selection"}
    written = []
    for kind, (columns, rows) in reports.items():
        dest = Path(path).with_name(f"{Path(path).stem}-units-{kind}.csv")
        with open(dest, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        print(f"{labels[kind]}: {dest}")
        written.append(dest)
    return written
