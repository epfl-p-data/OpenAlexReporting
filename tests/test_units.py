"""Units are optional. The files here are made up."""

import csv
import re
import sys

import duckdb
import pytest

import oar
from oar import units

from tests.fixture import cache_entity, write_oam
from tests.test_build import _patch

UNITS = """unit_id,name,level,parent_id
U,"University, the whole",university,
S1,School one,school,U
L1,Lab one,lab,S1
L2,Lab two,lab,S1
X,Somewhere else,,
"""

# Works 1 to 4 have the DOI 10.0000/w<n>. Work 5 has none. Work 9 is another
# institution's, and 10.9999/nowhere is nobody's.
WORK_UNITS = """doi,openalex_id,unit_id,title
10.0000/W1,,L1,
https://doi.org/10.0000/w1,,S1,
10.0000/w2,,L2,
10.0000/w3,,L1,
10.0000/w3,,L2,
,https://openalex.org/W5,L2,
10.9999/nowhere,W4,X,
,W9,L1,Theirs
10.9999/nowhere,,L1,Nowhere
,,X,No identifier
"""


def _files(tmp_path, units_text=UNITS, work_units_text=WORK_UNITS):
    tmp_path.mkdir(parents=True, exist_ok=True)
    (tmp_path / "units.csv").write_text(units_text)
    (tmp_path / "work_units.csv").write_text(work_units_text)
    return {"units": tmp_path / "units.csv", "work_units": tmp_path / "work_units.csv"}


def _build(tmp_path, monkeypatch, **options):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    return oar.build(name="epfl", institution="I100", **options), globs


def _works(con, unit, direct=False):
    where = " AND is_direct" if direct else ""
    return [row[0] for row in con.execute(
        f"SELECT work_id FROM work_units WHERE unit_id = ?{where} ORDER BY work_id", [unit]
    ).fetchall()]


def _csv(path, kind):
    with open(path.with_name(f"{path.stem}-units-{kind}.csv"), newline="") as handle:
        return list(csv.DictReader(handle))


def _examples(con, title):
    relation = con.execute(oar.doc.examples(units=True)[title].replace("{{unit_id}}", "S1"))
    columns = [item[0] for item in relation.description]
    return [dict(zip(columns, row)) for row in relation.fetchall()]


def test_build_with_units(tmp_path, monkeypatch):
    path, _ = _build(tmp_path, monkeypatch, **_files(tmp_path / "in"))
    con = duckdb.connect(str(path), read_only=True)

    assert con.execute("SELECT count(*) FROM dim_units").fetchone()[0] == 5
    assert con.execute(
        "SELECT name, level, parent_id FROM dim_units WHERE unit_id = 'X'"
    ).fetchone() == ("Somewhere else", None, None)
    # Work 9 is another institution's. The file gives it to lab one, so it counts.
    assert _works(con, "L1") == [1, 3, 9]
    assert con.execute(
        "SELECT unit_id, is_direct FROM work_units WHERE NOT in_selection ORDER BY 1"
    ).fetchall() == [("L1", True), ("S1", False), ("U", False)]
    assert _works(con, "L2") == [2, 3, 5]
    assert _works(con, "X") == [4]
    # A school is its labs, each work once, although works 1 and 3 come twice.
    assert _works(con, "S1") == [1, 2, 3, 5, 9]
    assert _works(con, "S1", direct=True) == [1]
    assert _works(con, "U") == [1, 2, 3, 5, 9]
    assert _works(con, "U", direct=True) == []
    assert con.execute("""
        SELECT count(*) FROM (
            SELECT unit_id, work_id FROM work_units GROUP BY ALL HAVING count(*) > 1
        )
    """).fetchone()[0] == 0

    unmatched = con.execute("""
        SELECT unit_id, doi, openalex_id, reason, work_id
        FROM work_units_unmatched ORDER BY unit_id, reason
    """).fetchall()
    assert unmatched == [
        ("L1", "10.9999/nowhere", None, "not_found", None),
        ("X", None, None, "no_identifier", None),
    ]
    report = _csv(path, "unmatched")
    assert [row["title"] for row in report] == ["Nowhere", "No identifier"]
    assert [row["reason"] for row in report] == ["not_found", "no_identifier"]
    outside = _csv(path, "outside")
    assert [(row["title"], row["found_openalex_id"]) for row in outside] == [("Theirs", "W9")]

    school = {row["unit_id"]: row for row in _examples(con, "Units")}["S1"]
    assert school["works"] == 5
    assert school["outside_selection"] == 1
    assert school["scored"] == 4
    assert school["mncs"] == pytest.approx(8 / 4)
    both = _examples(con, "One unit, both definitions")
    assert [(row["works"], row["scored"]) for row in both] == [(5, 4), (4, 3)]
    assert both[1]["mncs"] == pytest.approx(7 / 3)
    definitions = {(row["in_selection"], row["in_files"]): row["works"]
                   for row in _examples(con, "The two definitions")}
    assert definitions == {(True, True): 5, (False, True): 1}
    years = {row["year"]: row for row in _examples(con, "One unit by year")}
    assert (years[2020]["works"], years[2020]["outside_selection"]) == (5, 1)
    together = _examples(con, "Several units together")[0]
    assert (together["works"], together["outside_selection"]) == (5, 1)
    theirs = _examples(con, "Works of the files outside the selection")
    assert [(row["openalex_institution"], row["works"]) for row in theirs] == [("CNRS", 1)]
    coverage = {row["year"]: row for row in _examples(con, "Works with a unit, by year")}
    assert coverage[2020]["with_unit"] == 4
    assert coverage[2021]["with_unit"] == 1
    by_unit = {row["unit_id"]: row for row in _examples(con, "Unmatched publications by unit")}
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

    text = path.with_suffix(".md").read_text()
    assert "## Units" in text
    assert "5 units in `dim_units`" in text
    assert "### work_units_unmatched" in text
    assert "WHERE wu.unit_id = 'S1'" in text
    assert "A breakdown by school or lab" not in text
    assert "### Two definitions of the organisation's output" in text
    assert "- Which definition of the organisation's output a figure uses" in text
    assert "| Matched to a work OpenAlex does not attribute to the selection | 1 (" in text
    assert "{{" not in text
    blocks = re.split(r"```sql\n.*?```\n\n", text, flags=re.S)
    assert len(blocks) == len(oar.doc.examples(units=True)) + 1
    assert all(block.startswith("| ") for block in blocks[1:])


def test_without_units_nothing_changes(tmp_path, monkeypatch):
    path, _ = _build(tmp_path, monkeypatch)
    plain = path.with_suffix(".md").read_text()
    assert "Units" not in plain and "unit" not in plain.replace("sub-units", "")
    assert "A breakdown by school or lab. OpenAlex knows few sub-units" in plain
    assert "Citations between other works are not stored.\n\nHow to use it:" in plain
    con = duckdb.connect(str(path), read_only=True)
    assert con.execute("""
        SELECT count(*) FROM information_schema.tables WHERE table_name LIKE '%unit%'
    """).fetchone()[0] == 0
    con.close()
    assert not path.with_name(path.stem + "-units-unmatched.csv").exists()

    # Units are added to the finished file, and adding them again replaces them.
    files = _files(tmp_path / "in")
    assert oar.add_units(path, **files) == path
    assert "## Units" in path.with_suffix(".md").read_text()
    smaller = _files(tmp_path / "in2", work_units_text="doi,unit_id\n10.0000/w2,L1\n")
    oar.add_units(path, **smaller)
    con = duckdb.connect(str(path), read_only=True)
    assert con.execute("""
        SELECT unit_id, work_id, is_direct, in_selection FROM work_units ORDER BY 1
    """).fetchall() == [("L1", 2, True, True), ("S1", 2, False, True), ("U", 2, False, True)]
    assert con.execute("SELECT count(*) FROM work_units_unmatched").fetchone()[0] == 0
    assert con.execute("SELECT count(*) FROM works").fetchone()[0] == 5
    con.close()

    # The same build again keeps the file and the units it was given later.
    assert oar.build(name="epfl", institution="I100") == path
    assert "## Units" in path.with_suffix(".md").read_text()


@pytest.mark.parametrize("world", ["ids", None])
def test_a_doi_outside_the_selection(tmp_path, monkeypatch, world):
    path, globs = _build(tmp_path, monkeypatch, world=world, details=world is not None)
    folder = tmp_path / "oam" / "work_doi"
    folder.mkdir()
    duckdb.connect().execute(f"""
        COPY (SELECT * FROM (VALUES ('10.0000/w9', 9), ('10.0000/w2', 2)) t(doi, work_id))
        TO '{(folder / "part.parquet").as_posix()}' (FORMAT PARQUET)
    """)
    globs["work_doi"] = (folder / "*.parquet").as_posix()
    monkeypatch.setattr(units, "snapshot_info", lambda: {"snapshot": "2026-10-14"})
    monkeypatch.setattr(units, "parquet_glob", lambda table: globs[table])
    files = _files(tmp_path / "in", work_units_text=(
        "unit_id;doi\nL1;10.0000/w9\nL1;10.9999/nowhere\nL1;10.0000/w2\n"))
    oar.add_units(path, **files)
    con = duckdb.connect(str(path), read_only=True)
    unmatched = con.execute("""
        SELECT doi, reason, work_id FROM work_units_unmatched ORDER BY doi
    """).fetchall()
    if world is None:
        # Nothing is known of work 9 in this file, so it is reported, not counted.
        assert unmatched == [("10.0000/w9", "not_in_selection", 9),
                             ("10.9999/nowhere", "not_in_openalex", None)]
        assert _works(con, "L1") == [2]
        return
    assert unmatched == [("10.9999/nowhere", "not_in_openalex", None)]
    assert _works(con, "L1") == [2, 9]
    assert con.execute(
        "SELECT in_selection FROM work_units WHERE unit_id = 'L1' ORDER BY work_id"
    ).fetchall() == [(True,), (False,)]


def test_one_doi_on_two_works_is_one_paper(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)

    def fetch(*args, **kwargs):
        stats = cache_entity()
        from oar import fetch as cache
        copy = cache.read_work(4)
        copy["doi"] = "https://doi.org/10.0000/w3"
        cache.write_work(4, copy)
        return stats

    monkeypatch.setattr(sys.modules["oar.build"].fetch, "fetch_works", fetch)
    files = _files(tmp_path / "in", work_units_text="doi,unit_id\n10.0000/w3,L1\n")
    path = oar.build(name="epfl", institution="I100", **files)
    con = duckdb.connect(str(path), read_only=True)
    assert _works(con, "L1") == [3]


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
