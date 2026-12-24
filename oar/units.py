"""An organisation's own units, such as schools and labs, in a build.

OpenAlex does not know the labs and schools of a university. Two CSV files do:
one lists the units and their hierarchy, the other says which publication
belongs to which unit. Both are optional and are given to ``oar.build``.

The files are a second definition of the organisation's output. A publication
they list that OpenAlex does not attribute to the selection is built in full
like the others, and flagged.
"""

import csv
import hashlib
from pathlib import Path

import duckdb
import pandas as pd

from .ids import clean_doi, numeric_id

TABLES = ("dim_units", "work_units", "work_units_unmatched")
_UNIT_COLUMNS = ("unit_id", "name", "level", "parent_id")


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
    digest = hashlib.sha256()
    for path in (units, work_units):
        digest.update(Path(path).read_bytes())
        digest.update(b"\0")
    return {
        "hash": digest.hexdigest()[:16],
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


def match(files, ids, doi_glob, attrs_glob):
    """Find the OpenAlex work of every row, in the snapshot. Returns the works
    that are outside the selection, which the build then adds.

    A row is matched by its OpenAlex id, or else by its DOI. Several works can
    carry one DOI, usually a stray copy of the same paper. The row then takes
    one of them: a work of the selection first, then one in OAM's scope, so the
    paper is counted once.
    """
    if doi_glob is None or attrs_glob is None:
        raise RuntimeError(
            "matching the unit files needs OAM's work_doi and works_attrs tables, "
            "which oam.download() installs"
        )
    con = duckdb.connect()
    con.register("rows_df", files["rows"])
    con.register("ids_df", pd.DataFrame({"work_id": pd.Series(ids, dtype="int64")}))
    matches = con.execute(f"""
        WITH by_doi AS (
            SELECT d.doi, d.work_id, s.work_id IS NOT NULL AS selected
            FROM read_parquet('{doi_glob}') d
            SEMI JOIN (SELECT DISTINCT doi FROM rows_df WHERE doi IS NOT NULL) r
              ON r.doi = d.doi
            JOIN read_parquet('{attrs_glob}') a ON a.work_id = d.work_id
            LEFT JOIN ids_df s ON s.work_id = d.work_id
            QUALIFY row_number() OVER (
                PARTITION BY d.doi
                ORDER BY selected DESC, coalesce(a.in_scope, false) DESC, d.work_id
            ) = 1
        ),
        by_id AS (
            SELECT a.work_id, s.work_id IS NOT NULL AS selected
            FROM read_parquet('{attrs_glob}') a
            SEMI JOIN (SELECT DISTINCT openalex_id FROM rows_df WHERE openalex_id IS NOT NULL) r
              ON r.openalex_id = a.work_id
            LEFT JOIN ids_df s ON s.work_id = a.work_id
        )
        SELECT
            r.line, r.unit_id, r.doi, r.openalex_id,
            coalesce(i.work_id, d.work_id) AS work_id,
            coalesce(i.selected, d.selected, false) AS selected,
            CASE
                WHEN i.work_id IS NOT NULL OR d.work_id IS NOT NULL THEN NULL
                WHEN r.doi IS NULL AND r.openalex_id IS NULL THEN 'no_identifier'
                ELSE 'not_in_openalex'
            END AS reason
        FROM rows_df r
        LEFT JOIN by_id i ON i.work_id = r.openalex_id
        LEFT JOIN by_doi d ON d.doi = r.doi
        ORDER BY r.line
    """).fetchdf()
    con.close()
    files["matches"] = matches
    found = matches[matches["reason"].isna() & ~matches["selected"].astype(bool)]
    return sorted({int(work_id) for work_id in found["work_id"]})


def write(con, files):
    """The three unit tables, from the matched rows."""
    con.register("units_df", files["units"])
    con.register("matches_df", files["matches"])
    columns = ", ".join(f"{column}::VARCHAR AS {column}" for column in _UNIT_COLUMNS)
    con.execute(f"CREATE TABLE dim_units AS SELECT {columns} FROM units_df")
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
        FROM (SELECT DISTINCT unit_id, work_id FROM matches_df WHERE reason IS NULL) r
        JOIN above a USING (unit_id)
        GROUP BY ALL
        ORDER BY 1, 2
    """)
    con.execute("""
        CREATE TABLE work_units_unmatched AS
        SELECT unit_id::VARCHAR AS unit_id, doi::VARCHAR AS doi,
               openalex_id::BIGINT AS openalex_id, reason::VARCHAR AS reason
        FROM matches_df
        WHERE reason IS NOT NULL
        ORDER BY line
    """)
    con.unregister("units_df")
    con.unregister("matches_df")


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


def report(files):
    """What the match found, in the build's output."""
    matches = files["matches"]
    matched = matches[matches["reason"].isna()]
    outside = matched[~matched["selected"].astype(bool)]
    share = f"{100 * len(matched) / len(matches):.1f}%" if len(matches) else "0%"
    print(f"units: {len(files['units']):,}")
    print(f"publication-unit rows matched: {len(matched):,} of {len(matches):,} ({share})")
    print(f"  works of the selection: {matched['work_id'].nunique() - outside['work_id'].nunique():,}")
    print(f"  works OpenAlex does not attribute to the selection: "
          f"{outside['work_id'].nunique():,}")
    for reason, n in matches["reason"].dropna().value_counts().items():
        print(f"  {reason}: {n:,} rows")


def write_reports(path, files):
    """Two CSV files beside the database, each with every column the rows came with:
    the rows matched outside the selection, and the rows that matched nothing."""
    columns = files["columns"] + ["reason", "found_openalex_id"]
    kinds = {"outside": ("publications outside the selection", []),
             "unmatched": ("unmatched publications", [])}
    for match in files["matches"].itertuples():
        unmatched = isinstance(match.reason, str)
        if not unmatched and match.selected:
            continue
        row = dict(files["links"][match.line])
        row["reason"] = match.reason if unmatched else "outside_selection"
        row["found_openalex_id"] = None if unmatched else f"W{int(match.work_id)}"
        kinds["unmatched" if unmatched else "outside"][1].append(row)
    written = []
    for kind, (label, rows) in kinds.items():
        dest = Path(path).with_name(f"{Path(path).stem}-units-{kind}.csv")
        with open(dest, "w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            writer.writerows(rows)
        print(f"{label}: {dest}")
        written.append(dest)
    return written
