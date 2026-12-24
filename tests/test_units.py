"""Units are optional. The files here are made up."""

import csv
import re
import sys

import duckdb
import pytest

import oar
from oar import fetch, units
from oar.doc import _unit_coverage

from tests.fixture import api_work, cache_entity, write_oam
from tests.test_build import _patch

UNITS = """unit_id,name,level,parent_id
U,"University, the whole",university,
S1,School one,school,U
L1,Lab one,lab,S1
L2,Lab two,lab,S1
X,Somewhere else,,
"""

# Works 1 to 5 are the selection, and work 5 has no DOI. Works 9 and 10 are
# other institutions' in OpenAlex. Work 10 also carries the DOI of work 3.
WORK_UNITS = """doi,openalex_id,unit_id,title
10.0000/W1,,L1,
https://doi.org/10.0000/w1,,S1,
10.0000/w2,,L2,
10.0000/w3,,L1,
10.0000/w3,,L2,
,https://openalex.org/W5,L2,
10.9999/nowhere,W4,X,
,W9,L1,Theirs
10.0000/w10,,L2,Also theirs
10.9999/nowhere,,L1,Nowhere
,,X,No identifier
,W999,X,Unknown id
"""


def _files(tmp_path, units_text=UNITS, work_units_text=WORK_UNITS):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "units.csv").write_text(units_text)
    (tmp_path / "work_units.csv").write_text(work_units_text)
    return {"units": tmp_path / "units.csv", "work_units": tmp_path / "work_units.csv"}


def _fetch(ids, **options):
    """The API also describes the two works outside the selection, when asked for them."""
    stats = cache_entity()
    if 9 in ids:
        fetch.write_work(9, dict(api_work(9, 2020, institutions=[(40, 400, "Dee")]), _oar_full=True))
        fetch.write_work(10, dict(api_work(10, 2020, institutions=[(50, 200, "Eve")]), _oar_full=True))
    return stats


def _build(tmp_path, monkeypatch, **options):
    if not (tmp_path / "oam").exists():
        globs = write_oam(tmp_path / "oam")
        _patch(monkeypatch, tmp_path, globs)
        monkeypatch.setattr(sys.modules["oar.build"].fetch, "fetch_works", _fetch)
    return oar.build(name="epfl", institution="I100", **options)


def _works(con, unit, direct=False):
    where = " AND is_direct" if direct else ""
    return [row[0] for row in con.execute(
        f"SELECT work_id FROM work_units WHERE unit_id = ?{where} ORDER BY work_id", [unit]
    ).fetchall()]


def _csv(path, kind):
    with open(path.with_name(f"{path.stem}-units-{kind}.csv"), newline="") as handle:
        return list(csv.DictReader(handle))


def _example(con, title):
    sql = oar.doc.examples(units=True)[title].replace("{{unit_id}}", "S1")
    relation = con.execute(sql)
    columns = [item[0] for item in relation.description]
    return [dict(zip(columns, row)) for row in relation.fetchall()]


def test_build_with_units(tmp_path, monkeypatch):
    path = _build(tmp_path, monkeypatch, **_files(tmp_path / "in"))
    con = duckdb.connect(str(path), read_only=True)

    # The selection is what it was. The two works of the files outside it are
    # built in full, and flagged.
    assert con.execute("SELECT count(*) FROM entity_works").fetchone()[0] == 5
    assert con.execute("""
        SELECT work_id, title, publication_year, api_status FROM works
        WHERE NOT in_selection ORDER BY work_id
    """).fetchall() == [(9, "Paper 9", 2020, "ok"), (10, "Paper 10", 2020, "ok")]
    assert con.execute("SELECT count(*) FROM works WHERE in_selection").fetchone()[0] == 5
    assert con.execute(
        "SELECT author_name FROM work_authors WHERE work_id = 9"
    ).fetchall() == [("Dee",)]
    assert con.execute(
        "SELECT count(*) FROM citations_received WHERE cited_id IN (9, 10)"
    ).fetchone()[0] == 0
    assert con.execute("SELECT n_resolved, units_hash IS NOT NULL FROM build_info").fetchone() == (5, True)

    assert con.execute("SELECT count(*) FROM dim_units").fetchone()[0] == 5
    assert con.execute(
        "SELECT name, level, parent_id FROM dim_units WHERE unit_id = 'X'"
    ).fetchone() == ("Somewhere else", None, None)
    # The DOI of work 3 is also on work 10. The work of the selection is taken.
    assert _works(con, "L1") == [1, 3, 9]
    assert _works(con, "L2") == [2, 3, 5, 10]
    assert _works(con, "X") == [4]
    # A school is its labs, each work once, although works 1 and 3 come twice.
    assert _works(con, "S1") == [1, 2, 3, 5, 9, 10]
    assert _works(con, "S1", direct=True) == [1]
    assert _works(con, "U") == [1, 2, 3, 5, 9, 10]
    assert _works(con, "U", direct=True) == []
    assert con.execute("""
        SELECT unit_id, work_id, is_direct FROM work_units
        WHERE NOT in_selection ORDER BY work_id, unit_id
    """).fetchall() == [("L1", 9, True), ("S1", 9, False), ("U", 9, False),
                        ("L2", 10, True), ("S1", 10, False), ("U", 10, False)]
    assert con.execute("""
        SELECT count(*) FROM work_units wu JOIN works w USING (work_id)
        WHERE wu.in_selection IS DISTINCT FROM w.in_selection
    """).fetchone()[0] == 0

    assert con.execute("""
        SELECT unit_id, doi, openalex_id, reason
        FROM work_units_unmatched ORDER BY unit_id, reason, doi
    """).fetchall() == [
        ("L1", "10.9999/nowhere", None, "not_in_openalex"),
        ("X", None, None, "no_identifier"),
        ("X", None, 999, "not_in_openalex"),
    ]
    assert [(row["title"], row["reason"]) for row in _csv(path, "unmatched")] == [
        ("Nowhere", "not_in_openalex"), ("No identifier", "no_identifier"),
        ("Unknown id", "not_in_openalex")]
    assert [(row["title"], row["found_openalex_id"]) for row in _csv(path, "outside")] == [
        ("Theirs", "W9"), ("Also theirs", "W10")]

    school = {row["unit_id"]: row for row in _example(con, "Units")}["S1"]
    assert school["works"] == 6
    assert school["outside_selection"] == 2
    assert school["scored"] == 5
    assert school["mncs"] == pytest.approx(9 / 5)
    both = _example(con, "One unit, both definitions")
    assert [(row["works"], row["scored"]) for row in both] == [(6, 5), (4, 3)]
    assert both[1]["mncs"] == pytest.approx(7 / 3)
    definitions = {(row["in_selection"], row["in_files"]): row["works"]
                   for row in _example(con, "The two definitions")}
    assert definitions == {(True, True): 5, (False, True): 2}
    years = {row["year"]: row for row in _example(con, "One unit by year")}
    assert (years[2020]["works"], years[2020]["outside_selection"]) == (6, 2)
    assert _example(con, "Most cited papers of a unit")[0]["title"] == "Paper 10"
    together = _example(con, "Several units together")[0]
    assert (together["works"], together["outside_selection"]) == (6, 2)
    theirs = _example(con, "Works of the files outside the selection")
    assert [(row["openalex_institution"], row["works"]) for row in theirs] == [
        ("CNRS", 1), ("ETH Zurich", 1)]
    coverage = {row["year"]: row for row in _example(con, "Works with a unit, by year")}
    assert (coverage[2020]["works"], coverage[2020]["with_unit"]) == (4, 4)
    assert coverage[2021]["with_unit"] == 1
    levels = {row["level"]: row for row in _example(con, "Levels of units")}
    assert (levels["lab"]["units"], levels["lab"]["without_parent"], levels["lab"]["works"]) == (2, 0, 6)
    assert levels["lab"]["pct_of_files"] == pytest.approx(600 / 7)
    assert (levels[None]["without_parent"], levels[None]["works"]) == (1, 1)
    by_unit = {row["unit_id"]: row for row in _example(con, "Unmatched publications by unit")}
    assert (by_unit["L1"]["matched"], by_unit["L1"]["outside_selection"],
            by_unit["L1"]["unmatched"]) == (3, 1, 1)

    from oar.schema import TABLES
    for table in units.TABLES:
        for (column,) in con.execute("""
            SELECT column_name FROM information_schema.columns WHERE table_name = ?
        """, [table]).fetchall():
            assert column in TABLES[table]["columns"], (table, column)
    assert con.execute("""
        SELECT comment FROM duckdb_tables() WHERE table_name = 'work_units'
    """).fetchone()[0].startswith("One row per work and unit")

    text = path.with_name("AGENTS.md").read_text()
    assert text.index("## Which definition to use") < text.index("## How to answer")
    assert "## Units" in text
    assert "5 units in `dim_units`" in text
    assert "- `work_units`, `work_units_unmatched` → `dim_units` on `unit_id`" in text
    assert "EPFL (I100), OpenAlex snapshot 2026-10-14: 5 works, 3 of them scored." in text
    assert "`works` and its detail tables also have 2 works with `in_selection` false" in text
    assert "WHERE wu.unit_id = 'S1'" in text
    assert "- The files start in 2020. A figure about a unit starts there." in text
    assert "A breakdown by school or lab" not in text
    assert "| Matched to a work OpenAlex does not attribute to the selection | 2 (" in text
    assert "{{" not in text
    blocks = re.split(r"```sql\n.*?```\n\n", text, flags=re.S)
    assert len(blocks) == len(oar.doc.examples(units=True)) + 1
    assert all(block.startswith("| ") for block in blocks[1:])


def test_units_do_not_change_a_figure_about_the_selection(tmp_path, monkeypatch):
    plain = _build(tmp_path, monkeypatch)
    text = plain.with_name("AGENTS.md").read_text()
    assert "unit files" in text and "## Units" not in text
    assert "Which definition to use" not in text
    assert "A breakdown by school or lab. OpenAlex knows few units" in text
    assert "not those between other works.\n\nOpen it read-only" in text
    con = duckdb.connect(str(plain), read_only=True)
    assert con.execute("""
        SELECT count(*) FROM information_schema.tables WHERE table_name LIKE '%unit%'
    """).fetchone()[0] == 0
    assert con.execute("SELECT bool_and(in_selection), count(*) FROM works").fetchone() == (True, 5)
    assert con.execute("SELECT units_hash FROM build_info").fetchone()[0] is None
    before = {title: con.execute(sql).fetchall() for title, sql in oar.doc.examples().items()}
    con.close()
    assert not list(plain.parent.glob("*-units-*.csv"))

    # The same selection with unit files is built again, and every example
    # about the selection returns what it returned.
    files = _files(tmp_path / "in")
    path = _build(tmp_path, monkeypatch, **files)
    assert path == plain
    con = duckdb.connect(str(path), read_only=True)
    assert con.execute("SELECT count(*) FROM works").fetchone()[0] == 7
    for title, sql in oar.doc.examples().items():
        assert con.execute(sql).fetchall() == before[title], title
    built_at = con.execute("SELECT built_at FROM build_info").fetchone()[0]
    con.close()

    # The same files again keep the database. Other files rebuild it.
    _build(tmp_path, monkeypatch, **files)
    con = duckdb.connect(str(path), read_only=True)
    assert con.execute("SELECT built_at FROM build_info").fetchone()[0] == built_at
    con.close()
    _build(tmp_path, monkeypatch, **_files(
        tmp_path / "in2", work_units_text="unit_id;doi\nL1;10.0000/w2\n"))
    con = duckdb.connect(str(path), read_only=True)
    assert con.execute("SELECT built_at FROM build_info").fetchone()[0] != built_at
    assert con.execute("""
        SELECT unit_id, work_id, is_direct, in_selection FROM work_units ORDER BY 1
    """).fetchall() == [("L1", 2, True, True), ("S1", 2, False, True), ("U", 2, False, True)]
    assert con.execute("SELECT count(*) FROM works").fetchone()[0] == 5


def test_world_none_keeps_the_works_outside_the_selection(tmp_path, monkeypatch):
    path = _build(tmp_path, monkeypatch, world=None, **_files(tmp_path / "in"))
    con = duckdb.connect(str(path), read_only=True)
    assert _works(con, "L1") == [1, 3, 9]
    assert con.execute("SELECT ncs FROM work_metrics WHERE work_id = 9").fetchone()[0] == 1
    assert con.execute(
        "SELECT publication_year FROM works WHERE work_id = 10"
    ).fetchone()[0] == 2020


@pytest.mark.parametrize("units_text, work_units_text, message", [
    ("unit_id,name,parent_id\nA,a,B\nB,b,A\n", "doi,unit_id\n", "its own ancestor: A > B > A"),
    ("unit_id,name,parent_id\nA,a,Z\n", "doi,unit_id\n", "parent_id values are not units: Z"),
    ("unit_id,name\nA,a\nA,b\n", "doi,unit_id\n", "unit_id values are repeated: A"),
    ("unit_id,name\nA,\n", "doi,unit_id\n", "units have no name: A"),
    ("unit_id\nA\n", "doi,unit_id\n", "has no column name"),
    ("unit_id,name\nA,a\n", "doi,unit_id\n10.1/x,B\n", "unit_id values are not in"),
    ("unit_id,name\nA,a\n", "doi,unit_id\n10.1/x,\n", "rows have no unit_id: line 2"),
    ("unit_id,name\nA,a\n", "title,unit_id\nx,A\n", "needs a doi column"),
    ("unit_id,name\nA,a\n", "openalex_id,unit_id\nA12,A\n", "A12 (line 2)"),
])
def test_a_wrong_file_stops_before_the_build(tmp_path, units_text, work_units_text, message):
    files = _files(tmp_path, units_text, work_units_text)
    with pytest.raises(ValueError, match=re.escape(message)):
        oar.build(name="epfl", institution="I100", **files)


def test_one_file_alone_is_refused(tmp_path):
    files = _files(tmp_path)
    with pytest.raises(ValueError, match="go together"):
        oar.build(name="epfl", institution="I100", units=files["units"])


def test_the_guide_says_in_which_year_the_files_start():
    con = duckdb.connect()
    con.execute("CREATE TABLE works (work_id BIGINT, publication_year INTEGER)")
    con.execute("CREATE TABLE work_units (unit_id VARCHAR, work_id BIGINT)")
    assert _unit_coverage(con) == "The files give no work with a year."
    con.execute("INSERT INTO works SELECT i, CASE WHEN i < 3 THEN 1998 ELSE 2016 + i % 2 END FROM range(100) t(i)")
    # A work of two units counts once.
    con.execute("INSERT INTO work_units SELECT u, work_id FROM works, (VALUES ('A'), ('B')) t(u)")
    assert _unit_coverage(con).startswith(
        "The files start in 2016: they hold only 3 works from all the years before.")
