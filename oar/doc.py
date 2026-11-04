"""The markdown file that sits next to a database and explains how to query it.

``oar.build`` writes it. ``oar.doc()`` writes it again for the current database.
The text is ``doc_template.md``, the same for every database. This module only
fills its ``{{placeholders}}``: the table descriptions come from ``oar.schema``
and the numbers from the file, so they match the database they describe.
"""

import re
from pathlib import Path

import duckdb

from . import config
from .schema import TABLES

TEMPLATE = Path(__file__).with_name("doc_template.md")


def doc(path=None):
    """Write the markdown for a database and return its path. Defaults to the current one."""
    target = Path(path) if path else config.current_db()
    return write_doc(target)


def write_doc(path):
    """Write `<database stem>.md` beside `path`, from the file itself."""
    path = Path(path)
    con = duckdb.connect(str(path), read_only=True)
    try:
        text = _render(con, path)
    finally:
        con.close()
    dest = path.with_suffix(".md")
    dest.write_text(text)
    print(f"documentation: {dest}")
    return dest


def _render(con, path):
    info = _row(con, "SELECT * FROM build_info")
    values = {
        "title": path.name,
        "duckdb_version": ".".join(duckdb.__version__.split(".")[:2]),
        "selection": info["selection"],
        "oam_version": info["oam_version"] or "",
        "snapshot": info["snapshot"],
        "fetched_from": _when(info["fetched_from"]),
        "fetched_to": _when(info["fetched_to"]),
        "analysis": _analysis(info),
        "counts": _counts(con, info),
        "links": _links_sentence(info),
        "scope_counts": _scope_counts(con),
        "scope_reasons": _scope_reasons(con),
        "scope_types": _scope_types(con),
        "reference_values": _overall(con) + "\n\n" + _by_year(con, info["snapshot"]),
        "tables": "\n\n".join(
            block for name, spec in TABLES.items() if (block := _table_block(con, name, spec))
        ),
        "world_note": _missing_note(con),
    }
    return _fill(TEMPLATE.read_text(), values)


def _fill(template, values):
    names = set(re.findall(r"\{\{(\w+)\}\}", template))
    if names != set(values):
        raise RuntimeError(
            f"{TEMPLATE.name} and doc.py disagree on placeholders: "
            f"unfilled {sorted(names - set(values))}, unused {sorted(set(values) - names)}"
        )
    return re.sub(r"\{\{(\w+)\}\}", lambda m: str(values[m.group(1)]), template)


def _row(con, sql):
    relation = con.execute(sql)
    columns = [item[0] for item in relation.description]
    values = relation.fetchone()
    return dict(zip(columns, values))


def _when(value):
    if value is None:
        return "an unknown time"
    return str(value)[:19]


def _analysis(info):
    if info["citation_window"] in (None, "None"):
        text = "OAM counted every citation up to the snapshot"
    else:
        text = f"OAM counted citations in a window of {info['citation_window']}"
    if info["exclude_self_citations"]:
        text += ", with author self-citations removed before the scores were computed."
    else:
        text += ", with author self-citations included in the scores."
    return text


def _counts(con, info):
    return (
        f"Works in the selection: {info['n_resolved']:,}. "
        f"Scored works, `count(ncs)`: {_scored(con):,}. "
        f"Cohort changed since the snapshot: {info['n_cohort_changed']:,}. "
        f"Missing from the API: {info['n_missing']:,}."
    )


def _links_sentence(info):
    return (
        f"Citation links are included: {info['n_citations_received']:,} citations "
        "of the selection, in `citations_received`, and the references the "
        "selection makes, in `references_made`."
    )


def _scored(con):
    return con.execute("""
        SELECT count(m.ncs)
        FROM entity_works e
        LEFT JOIN work_metrics m USING (work_id)
    """).fetchone()[0]


def _scope_counts(con):
    total, in_scope, scored = con.execute("""
        SELECT count(*), count(*) FILTER (WHERE w.in_scope), count(m.ncs)
        FROM works w
        LEFT JOIN work_metrics m USING (work_id)
    """).fetchone()
    rows = [
        ("All works", total),
        ("In OAM's scope", in_scope),
        ("Scored, `count(ncs)`", scored),
        ("In scope, not scored", in_scope - scored),
        ("Outside the scope", total - in_scope),
    ]
    return _table(("Works", "Count"), [(label, _pct(n, total)) for label, n in rows])


def _scope_reasons(con):
    rows = con.execute("""
        SELECT reason,
               count(*) AS works,
               count(*) FILTER (WHERE len(excluded_because) = 1) AS alone
        FROM works, unnest(excluded_because) AS u(reason)
        GROUP BY reason
        ORDER BY works DESC
    """).fetchall()
    if not rows:
        return "Every work in the selection is in scope."
    return _table(
        ("Reason", "Works excluded", "Excluded by this reason alone"),
        [(f"`{reason}`", f"{works:,}", f"{alone:,}") for reason, works, alone in rows],
    )


def _scope_types(con):
    rows = con.execute("""
        SELECT coalesce(type, 'unknown'), count(*)
        FROM works
        WHERE NOT coalesce(in_scope, false)
        GROUP BY 1
        ORDER BY 2 DESC
    """).fetchall()
    if not rows:
        return "None."
    return _table(("Type", "Works"), [(f"`{kind}`", f"{n:,}") for kind, n in rows])


def _overall(con):
    row = con.execute("""
        SELECT P_all, P_scored,
               round(MNCS_full, 2) AS mncs,
               round(PP_top10_full, 2) AS pp_top10
        FROM indicators_overall()
    """).fetchone()
    return (
        f"Overall: {row[0]:,} papers, {row[1]:,} scored, "
        f"MNCS {_num(row[2])}, PPtop10 {_num(row[3], '%')}."
    )


def _by_year(con, snapshot):
    rows = con.execute("""
        SELECT publication_year, P_all, P_scored,
               round(MNCS_full, 2), round(PP_top10_full, 2)
        FROM indicators_by_year()
        ORDER BY publication_year
    """).fetchall()
    last = int(str(snapshot)[:4]) if snapshot else None
    dated = [r for r in rows if r[0] is not None and (last is None or r[0] <= last)]
    odd = sum(r[1] for r in rows if r not in dated)
    # The last 12 years, which is what a report quotes.
    shown = dated[-12:]
    text = _table(
        ("Year", "Papers", "Scored", "MNCS", "PPtop10"),
        [(str(year), f"{papers:,}", f"{scored:,}", _num(mncs), _num(top, "%"))
         for year, papers, scored, mncs, top in shown],
        align="lrrrr",
    )
    notes = []
    if len(dated) > len(shown):
        notes.append(f"Earlier years are in `indicators_by_year()`, {len(dated)} years in total.")
    if odd:
        notes.append(
            f"{odd:,} works have no publication year or one after the snapshot; "
            "they count in `P_all` and are left out of this table."
        )
    return text + ("\n\n" + " ".join(notes) if notes else "")


def _num(value, suffix=""):
    return "—" if value is None else f"{value}{suffix}"


def _pct(n, total):
    share = f" ({100 * n / total:.1f}%)" if total else ""
    return f"{n:,}{share}"


def _table(header, rows, align=None):
    align = align or "l" + "r" * (len(header) - 1)
    rule = "|".join("---:" if a == "r" else "---" for a in align)
    lines = ["| " + " | ".join(header) + " |", f"|{rule}|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def _table_block(con, name, spec):
    found = con.execute("""
        SELECT count(*) FROM information_schema.tables
        WHERE table_schema = 'main' AND table_name = ?
    """, [name]).fetchone()[0]
    if not found:
        return ""
    count = con.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0]
    columns = con.execute("""
        SELECT column_name FROM information_schema.columns
        WHERE table_schema = 'main' AND table_name = ?
        ORDER BY ordinal_position
    """, [name]).fetchall()
    lines = [
        f"### {name}",
        "",
        spec["grain"],
        f"Key: {spec['key']}. Source: {spec['source']}. Rows: {count:,}.",
        "",
        "| Column | Meaning |",
        "|---|---|",
    ]
    for (column,) in columns:
        meaning = spec["columns"].get(column, "No description was written for this column.")
        lines.append(f"| `{column}` | {meaning} |")
    return "\n".join(lines)


def _missing_note(con):
    found = {
        row[0]
        for row in con.execute("""
            SELECT table_name FROM information_schema.tables
            WHERE table_schema = 'main'
        """).fetchall()
    }
    absent = [name for name in ("work_authors_world", "work_doi", "author_orcid")
              if name not in found]
    if not absent:
        return "Author, DOI and ORCID world tables are included, because this database was built with world=all."
    return (
        "Not in this file: " + ", ".join(f"`{name}`" for name in absent) + ". "
        "They are copied only when the database is built with world=all, "
        "which is what an author or ORCID baseline needs."
    )
