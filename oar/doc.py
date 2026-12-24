"""The markdown file that sits next to a database and explains how to query it.

``oar.build`` writes it. ``oar.doc(path)`` writes it again. The text is
``doc_template.md``, the same for every database. This module fills its
``{{placeholders}}`` and runs every SQL example, so the numbers and the result
tables come from the file they describe.
"""

import json
import numbers
import re
from pathlib import Path

import duckdb

from .ids import numeric_id
from .schema import TABLES
from .units import summary

TEMPLATE = Path(__file__).with_name("doc_template.md")
# Inserted in the guide of a database that has units, and only there.
UNITS_TEMPLATE = Path(__file__).with_name("doc_units.md")
_SQL_BLOCK = re.compile(r"```sql\n(.*?)```", re.DOTALL)
_SHOWN_ROWS = 12


def doc(path):
    """Write the markdown for a database and return its path."""
    if not path:
        raise TypeError("doc() needs the database path")
    return write_doc(Path(path))


def examples(template=None, units=False):
    """``{title: sql}`` for every example in the guide template.

    Each example is one statement and starts with a ``-- Title`` line. The
    build runs these, and a statement that fails stops the build.

    units  also return the examples of the Units section, which a guide has
           only when its database was given unit files.
           Some of them name one unit, written ``{{unit_id}}``.
    """
    text = TEMPLATE.read_text() if template is None else template
    if units:
        text += UNITS_TEMPLATE.read_text()
    found = {}
    for match in _SQL_BLOCK.finditer(text):
        raw = match.group(1).strip("\n")
        title, _statement = _split(raw)
        if title in found:
            raise RuntimeError(f"two examples are titled {title!r}")
        found[title] = raw
    return found


doc.examples = examples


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
    n_works = info["n_resolved"]
    n_scored = _scored(con)
    values = {
        "title": path.name,
        "duckdb_version": ".".join(duckdb.__version__.split(".")[:2]),
        "selection": _selection_label(con, info["selection"]),
        "works_summary": f"{n_works:,} works, {n_scored:,} of them scored.",
        "scored_share": f"{100 * n_scored / n_works:.0f}%" if n_works else "none",
        "world_summary": _world_summary(con, info["world"]),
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
        "tables": "\n\n".join(
            block for name, spec in TABLES.items() if (block := _table_block(con, name, spec))
        ),
        "world_note": _missing_note(con),
        **_units(con),
    }
    return _run_examples(_fill(TEMPLATE, values), con)


def _units(con):
    """The parts of the guide about units. Without units it reads as if they did not exist."""
    if not _has_table(con, "dim_units"):
        return {
            "units": "",
            "units_inside": "",
            "units_which": "",
            "units_assistant": "",
            "units_limit": "- A breakdown by school or lab. OpenAlex knows few sub-units of a university.",
            "selection_rule": (
                "The selection is the rows of `entity_works`, and the rows of `works` "
                "with `in_selection`. In this file that is every row of `works`. The "
                "examples filter on it all the same, so that they stay right in a "
                "database built with unit files, which adds works from outside the "
                "selection."
            ),
        }
    n_units = con.execute("SELECT count(*) FROM dim_units").fetchone()[0]
    n_outside = con.execute("SELECT count(*) FROM works WHERE NOT in_selection").fetchone()[0]
    return {
        "units": _fill(UNITS_TEMPLATE, {
            "n_units": f"{n_units:,}",
            "n_outside": f"{n_outside:,}",
            "match_counts": _unit_matches(con),
            "coverage": _unit_coverage(con),
            "unit_id": _example_unit(con).replace("'", "''"),
        }),
        "units_inside": (
            "- The organisation's own units, such as schools and labs, and the works "
            f"its files give to each. {n_outside:,} of those works are not in the "
            "selection: OpenAlex attributes them to another institution, or to none. "
            "They have their full record too, flagged `in_selection = false`.\n"
        ),
        "units_which": _WHICH + "\n\n",
        "units_assistant": (
            " Before a figure about the organisation or one of its units, choose the "
            "definition from \"Which definition to use\", and name it in the answer."
        ),
        "units_limit": (
            "- A unit beyond what the organisation's files list. A work they leave "
            "out belongs to no unit here. See [Units](#units)."
        ),
        "selection_rule": (
            "The selection is the rows of `entity_works`, and the rows of `works` "
            f"with `in_selection`. `works` also has {n_outside:,} rows with "
            "`in_selection` false, the works the organisation's files list outside "
            "the selection. A query about the selection filters on `in_selection`, "
            "as the examples do. A query about a unit starts from `work_units`. The "
            "tables of authors, affiliations, locations, funders, topics, keywords, "
            "goals and awards cover every row of `works`: join `works` to filter them."
        ),
    }


_WHICH = """### Which definition to use

This database holds two definitions of the organisation's output. They overlap, neither contains the other, and they give different totals. Choose one before any figure, and say which.

| The question is about | Use | In a query |
|---|---|---|
| The organisation as a whole, alone or beside another university, a country or the world | **The selection**: the works OpenAlex attributes to the organisation. It is the same method for every institution, so only this one can be compared | `works` with `WHERE in_selection`, or `entity_works` |
| A school, an institute or a lab | **The organisation's files**: every work they give to the unit, whether OpenAlex attributes it to the organisation or not | `work_units` for that unit, joined to `works` |
| A unit set beside the organisation's total, or a share of that total | **The files, within the selection**: the unit's works that OpenAlex also attributes to the organisation | `work_units` for that unit, with `AND in_selection` |

- The files are not a list of everything the organisation published. They cover part of the selection, so the works of all units together are not the organisation's total under either definition.
- Never count the rows of `works` without one of these filters. That is both definitions merged, which nobody uses.
- [Units](#units) has the counts under each definition and the queries."""


def _unit_matches(con):
    (inside, outside), reasons = summary(con)
    total = inside[0] + outside[0] + sum(rows for _reason, rows, _publications in reasons)
    rows = [
        ("Matched to a work of the selection", _pct(inside[0], total), f"{inside[1]:,}"),
        ("Matched to a work OpenAlex does not attribute to the selection",
         _pct(outside[0], total), f"{outside[1]:,}"),
    ]
    rows += [(f"`{reason}`", _pct(n, total), f"{publications:,}" if publications else "—")
             for reason, n, publications in reasons]
    return _table(("Rows of the file", "Count", "Distinct publications"), rows)


def _unit_coverage(con):
    """The year the files really start. A repository often holds a few stray older works."""
    rows = con.execute("""
        SELECT w.publication_year, count(DISTINCT w.work_id)
        FROM work_units wu
        JOIN works w USING (work_id)
        WHERE w.publication_year IS NOT NULL
        GROUP BY 1
        ORDER BY 1
    """).fetchall()
    if not rows:
        return "The files give no work with a year."
    enough = max(n for _year, n in rows) / 4
    start = next(year for year, n in rows if n >= enough)
    before = sum(n for year, n in rows if year < start)
    text = f"The files start in {start}"
    if before:
        text += f": they hold only {before:,} works from all the years before"
    return text + ". A figure about a unit starts there."


def _example_unit(con):
    """The unit with the most works, for the example that looks at one unit."""
    row = con.execute("""
        SELECT unit_id FROM work_units
        WHERE NOT contains(unit_id, ';')
        GROUP BY unit_id
        ORDER BY count(*) DESC, unit_id
        LIMIT 1
    """).fetchone()
    return row[0] if row else ""


def _run_examples(text, con):
    def replace(match):
        raw = match.group(1).strip("\n")
        title, statement = _split(raw)
        try:
            relation = con.execute(statement)
        except duckdb.Error as exc:
            raise RuntimeError(f"example {title!r} failed: {exc}") from exc
        columns = [item[0] for item in relation.description]
        rows = relation.fetchall()
        table = _result_table(columns, rows[:_SHOWN_ROWS])
        if not rows:
            note = "\n\n0 rows"
        elif len(rows) > _SHOWN_ROWS:
            note = f"\n\nfirst {_SHOWN_ROWS} of {len(rows):,} rows"
        else:
            note = ""
        return f"```sql\n{raw}\n```\n\n{table}{note}"

    return _SQL_BLOCK.sub(replace, text)


def _split(raw):
    """The title and the single statement of an example."""
    lines = raw.strip("\n").splitlines()
    if not lines:
        raise RuntimeError("an example is empty")
    first = lines[0].strip()
    if not first.startswith("-- ") or not first[3:].strip():
        raise RuntimeError("each example starts with a title, as `-- Title` on its first line")
    title = first[3:].strip()
    body = "\n".join(lines[1:]).strip()
    if body.endswith(";"):
        body = body[:-1].rstrip()
    if not body:
        raise RuntimeError(f"example {title!r} has no query")
    if ";" in body:
        raise RuntimeError(f"example {title!r} holds more than one statement")
    return title, body


def _result_table(columns, rows):
    align = []
    for index, _name in enumerate(columns):
        values = [row[index] for row in rows if row[index] is not None]
        numeric = bool(values) and all(_is_number(value) for value in values)
        align.append("r" if numeric else "l")
    rule = "|".join("---:" if side == "r" else "---" for side in align)
    lines = ["| " + " | ".join(columns) + " |", f"|{rule}|"]
    for row in rows:
        cells = [_cell(value, column) for value, column in zip(row, columns)]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _is_number(value):
    return isinstance(value, numbers.Real) and not isinstance(value, bool)


def _cell(value, column):
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, numbers.Integral):
        if _plain_integer(column):
            return str(int(value))
        return f"{int(value):,}"
    if isinstance(value, numbers.Real):
        if value != value:
            return "—"
        return f"{float(value):,.2f}"
    return str(value).replace("|", "\\|").replace("\n", " ")


def _plain_integer(column):
    """Years and ids are labels. A thousands separator makes 2020 read as 2,020."""
    return column == "year" or column.endswith("_year") or column.endswith("_id")


def _fill(path, values):
    template = path.read_text()
    names = set(re.findall(r"\{\{(\w+)\}\}", template))
    if names != set(values):
        raise RuntimeError(
            f"{path.name} and doc.py disagree on placeholders: "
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
        f"Since the snapshot, OpenAlex changed the year, subfield or venue kind of "
        f"{info['n_cohort_changed']:,} works; they keep the snapshot's values. "
        f"{info['n_missing']:,} works are gone from the API and keep only what OAM has."
    )


_NAMED = {
    "institution": ("I", "dim_institutions", "institution_id"),
    "funder": ("F", "dim_funders", "funder_id"),
    "source": ("S", "dim_sources", "source_id"),
}


def _selection_label(con, selection):
    """`École Polytechnique Fédérale de Lausanne (I5124864)` rather than the JSON."""
    try:
        parsed = json.loads(selection)
    except (TypeError, ValueError):
        return str(selection)
    parts = []
    for key, value in parsed.items():
        items = value if isinstance(value, list) else [value]
        if key in _NAMED:
            letter, table, column = _NAMED[key]
            for item in items:
                number = numeric_id(item, letter=letter)
                name = None
                if number is not None:
                    row = con.execute(
                        f"SELECT display_name FROM {table} WHERE {column} = ?", [number]
                    ).fetchone()
                    name = row[0] if row else None
                code = f"{letter}{number}" if number is not None else str(item)
                parts.append(f"{name} ({code})" if name else f"{key} {code}")
        elif key == "doi":
            parts.append(f"{len(items):,} DOIs")
        else:
            shown = ", ".join(str(item) for item in items)
            parts.append(f"{key} {shown}")
    return "; ".join(parts) or "every work"


def _world_summary(con, world):
    if world == "none":
        return (
            "Nothing else. This file was built with world=None, so it cannot compare "
            "the selection with another university, a country or the world."
        )
    n = con.execute("SELECT count(*) FROM works_attrs").fetchone()[0]
    text = (
        f"Every other work in OpenAlex, {n:,} of them, with its year, field, "
        "institutions and citation score, but no title or authors. That is what a "
        "comparison with another university, a country or the world reads."
    )
    if world == "all":
        text += " Their authors, DOIs and ORCIDs are here too, so a researcher can be compared."
    return text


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
        WHERE w.in_selection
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
        WHERE in_selection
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
        WHERE in_selection AND NOT coalesce(in_scope, false)
        GROUP BY 1
        ORDER BY 2 DESC
    """).fetchall()
    if not rows:
        return "None."
    return _table(("Type", "Works"), [(f"`{kind}`", f"{n:,}") for kind, n in rows])


def _pct(n, total):
    share = f" ({100 * n / total:.1f}%)" if total else ""
    return f"{n:,}{share}"


def _table(header, rows, align=None):
    align = align or "l" + "r" * (len(header) - 1)
    rule = "|".join("---:" if side == "r" else "---" for side in align)
    lines = ["| " + " | ".join(header) + " |", f"|{rule}|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "\n".join(lines)


def _has_table(con, name):
    return bool(con.execute("""
        SELECT count(*) FROM information_schema.tables
        WHERE table_schema = 'main' AND table_name = ?
    """, [name]).fetchone()[0])


def _table_block(con, name, spec):
    if not _has_table(con, name):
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
    notes = []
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
        notes.append(
            "Author, DOI and ORCID world tables are included, because this database "
            "was built with world=all."
        )
    else:
        notes.append(
            "Not in this file: " + ", ".join(f"`{name}`" for name in absent) + ". "
            "They are copied only when the database is built with world=all, "
            "which is what a query about an author or an ORCID needs."
        )
    return "\n\n".join(notes)
