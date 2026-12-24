"""The ``AGENTS.md`` that sits next to a database and explains how to query it.

An AI assistant opened in that folder reads a file of that name by itself, in
every session, so the text is kept short. ``oar.build`` writes it, and
``oar.doc(path)`` writes it again. The text is ``agents_template.md``, the same
for every database. This module fills its
``{{placeholders}}`` and runs every SQL example, so the numbers and the result
tables come from the file they describe.
"""

import json
import numbers
import re
from pathlib import Path

import duckdb

from .ids import numeric_id
from .schema import GROUPS, JOINS, TABLES
from .units import summary

TEMPLATE = Path(__file__).with_name("agents_template.md")
# Inserted for a database that has units, and only there.
UNITS_TEMPLATE = Path(__file__).with_name("agents_units.md")
_SQL_BLOCK = re.compile(r"```sql\n(.*?)```", re.DOTALL)
# A result of up to _WHOLE_ROWS is printed whole, a longer one as its first _SHOWN_ROWS.
_WHOLE_ROWS = 12
_SHOWN_ROWS = 4
NAME = "AGENTS.md"
# The first line of a file OAR wrote. Any other AGENTS.md belongs to someone else.
_MARK = re.compile(r"<!-- Written by OAR for (.+?\.duckdb)\. ")


def doc(path):
    """Write the AGENTS.md of a database and return its path."""
    if not path:
        raise TypeError("doc() needs the database path")
    return write_doc(Path(path))


def examples(template=None, units=False):
    """``{title: sql}`` for every example in the template.

    Each example is one statement and starts with a ``-- Title`` line. The
    build runs these, and a statement that fails stops the build.

    units  also return the examples of the Units section, which is
           there only when the database was given unit files.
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
    """Write `AGENTS.md` beside `path`, from the file itself."""
    path = Path(path)
    dest = destination(path)
    con = duckdb.connect(str(path), read_only=True)
    try:
        text = _render(con, path)
    finally:
        con.close()
    mark = (f"<!-- Written by OAR for {path.name}. oar.doc() and the next build "
            "replace this file: keep your own notes elsewhere. -->\n\n")
    dest.write_text(mark + text, encoding="utf-8")
    print(f"documentation: {dest}")
    return dest


def destination(path):
    """Where the AGENTS.md of `path` goes. Stops when the one there is not its own."""
    path = Path(path)
    dest = path.with_name(NAME)
    if not dest.exists():
        return dest
    with open(dest, encoding="utf-8", errors="replace") as handle:
        mark = _MARK.match(handle.readline())
    if mark is None:
        raise FileExistsError(
            f"{dest} was not written by OAR and is left as it is. Move it, or put "
            f"{path.name} in a folder of its own.")
    if mark[1] != path.name and path.with_name(mark[1]).exists():
        raise FileExistsError(
            f"{dest} describes {mark[1]}. Put {path.name} in a folder of its own.")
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
        "speed": _speed(info["world"]),
        "groups": _groups(con, info["world"]),
        "joins": _joins(con),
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
            "units_limit": "- A breakdown by school or lab. OpenAlex knows few units of a university.",
            "selection_rule": (
                "The rows of `entity_works`, or of `works` with `in_selection`. Here that "
                "is every row of `works`. Keep the filter all the same: a database built "
                "with unit files also has works from outside the selection."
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
            f"its files give to each. {n_outside:,} of those are not in the selection: "
            "OpenAlex gives them to another institution, or to none.\n"
        ),
        "units_which": _WHICH + "\n\n",
        "units_assistant": ", and the definition of the organisation's output",
        "units_limit": "- A unit, or a unit's work, that the organisation's files do not list.",
        "selection_rule": (
            "The rows of `entity_works`, or of `works` with `in_selection`. `works` and "
            f"its detail tables also have {n_outside:,} works with `in_selection` false, "
            "from the organisation's files: join `works` and filter. A query about a "
            "unit starts from `work_units`."
        ),
    }


_WHICH = """## Which definition to use

Two definitions of the organisation's output overlap, and neither contains the other. Choose one before any figure, and say which.

| The question is about | Use | In a query |
|---|---|---|
| The organisation as a whole, alone or compared | **The selection**: what OpenAlex attributes to it, the same method for every institution | `works` with `WHERE in_selection`, or `entity_works` |
| A school, an institute or a lab | **The organisation's files**: every work they give to the unit, whoever OpenAlex attributes it to. Not comparable with another institution | `work_units` for that unit, joined to `works` |
| A unit beside the organisation's total, or its share of it | **The files, within the selection** | the same, with `AND in_selection` |

- The files do not list everything the organisation published: all units together are not its total.
- Never count the rows of `works` without one of these filters. That merges both definitions."""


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
        table = _result_table(columns, rows if len(rows) <= _WHOLE_ROWS else rows[:_SHOWN_ROWS])
        if not rows:
            note = "\n\n0 rows"
        elif len(rows) > _WHOLE_ROWS:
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
        f"{info['n_cohort_changed']:,} works, which keep the snapshot's values, and "
        f"dropped {info['n_missing']:,}, which keep only what OAM has."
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
        "institutions and score, but no title or authors, for comparisons."
    )
    if world == "all":
        text += " Their authors, DOIs and ORCIDs are here too, so a researcher can be compared."
    return text


def _links_sentence(info):
    return (
        f"`citations_received` has the {info['n_citations_received']:,} citations of "
        "the selection, and `references_made` its references."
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
    return (f"Of {_pct(total, 0)} works, {_pct(in_scope, total)} are in scope and "
            f"{_pct(scored, total)} are scored.")


def _speed(world):
    if world == "none":
        return "Every table holds the selection only, so any query is quick."
    return ("`works_attrs`, `work_institutions`, `work_metrics` and `work_collab` cover "
            "the world, up to hundreds of millions of rows. Start from `works` or "
            "`entity_works`, or filter the world table first.")


def _groups(con, world):
    scope = "The selection only" if world == "none" else "Every work of OpenAlex, the selection included"
    rows = []
    for name, meaning, tables in GROUPS:
        present = [f"`{table}`" for table in tables if _has_table(con, table)]
        if present:
            rows.append((name, meaning.replace("{world}", scope), ", ".join(present)))
    return _table(("Group", "Rows", "Tables"), rows, align="lll")


def _joins(con):
    lines = []
    for left, columns, right, keys, note in JOINS:
        left = [f"`{table}`" for table in left if table != right or len(left) == 1]
        left = [table for table in left if _has_table(con, table.strip("`"))]
        if not left or not _has_table(con, right):
            continue
        on = ", ".join(columns)
        target = f"`{right}`" if columns == keys else f"`{right}.{', '.join(keys)}`"
        lines.append(f"- {', '.join(left)} → {target} on `{on}`" + (f". {note}" if note else ""))
    return "\n".join(lines)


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
        f"{spec['grain']} Key: {spec['key']}. Source: {spec['source']} Rows: {count:,}.",
        "",
    ]
    plain = []
    for (column,) in columns:
        meaning = spec["columns"].get(column, "No description was written for this column.")
        if meaning:
            lines.append(f"- `{column}`: {meaning}")
        else:
            plain.append(f"`{column}`")
    if plain:
        lines.append("- " + ", ".join(plain))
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
            "The author, DOI and ORCID world tables are here: built with world=all."
        )
    else:
        notes.append(
            "Not in this file: " + ", ".join(f"`{name}`" for name in absent) + ". "
            "A build with world=all copies them, to compare with an outside author or ORCID."
        )
    return "\n\n".join(notes)
