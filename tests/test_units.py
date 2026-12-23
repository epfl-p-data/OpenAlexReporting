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
    assert _works(con, "L1") == [1, 3]
    assert _works(con, "L2") == [2, 3, 5]
    assert _works(con, "X") == [4]
    # A school is its labs, each work once, although works 1 and 3 come twice.
    assert _works(con, "S1") == [1, 2, 3, 5]
    assert _works(con, "S1", direct=True) == [1]
    assert _works(con, "U") == [1, 2, 3, 5]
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
        ("L1", None, 9, "not_in_selection", 9),
        ("X", None, None, "no_identifier", None),
    ]
    with open(path.with_name(path.stem + "-units-unmatched.csv"), newline="") as handle:
        report = list(csv.DictReader(handle))
    assert [row["title"] for row in report] == ["Theirs", "Nowhere", "No identifier"]
    assert [row["reason"] for row in report] == [
        "not_in_selection", "not_found", "no_identifier"]
    assert report[0]["found_openalex_id"] == "W9"

    school = {row["unit_id"]: row for row in _examples(con, "Units")}["S1"]
    assert school["works"] == 4
    assert school["direct"] == 1
    assert school["scored"] == 3
    assert school["mncs"] == pytest.approx(7 / 3)
    together = _examples(con, "Several units together")[0]
    assert together["works"] == 4
    coverage = {row["year"]: row for row in _examples(con, "Works with a unit, by year")}
    assert coverage[2020]["with_unit"] == 4
    assert coverage[2021]["with_unit"] == 1
    by_unit = {row["unit_id"]: row for row in _examples(con, "Unmatched publications by unit")}
    assert (by_unit["L1"]["matched"], by_unit["L1"]["unmatched"]) == (2, 2)

    from oar.schema import TABLES
    for table in units.TABLES:
        for (column,) in con.execute("""
            SELECT column_name FROM information_schema.columns WHERE table_name = ?
        """, [table]).fetchall():
            assert column in TABLES[table]["columns"], (table, column)
    assert con.execute("""
        SELECT comment FROM duckdb_tables() WHERE table_name = 'work_units'
    """).fetchone()[0].startswith("One row per selected work and unit")

    text = path.with_suffix(".md").read_text()
    assert "## Units" in text
    assert "5 units in `dim_units`" in text
    assert "### work_units_unmatched" in text
    assert "WHERE wu.unit_id = 'S1'" in text
    assert "A breakdown by school or lab" not in text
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
    assert con.execute("SELECT unit_id, work_id, is_direct FROM work_units ORDER BY 1").fetchall() == [
        ("L1", 2, True), ("S1", 2, False), ("U", 2, False)]
    assert con.execute("SELECT count(*) FROM work_units_unmatched").fetchone()[0] == 0
    assert con.execute("SELECT count(*) FROM works").fetchone()[0] == 5
    con.close()

    # The same build again keeps the file and the units it was given later.
    assert oar.build(name="epfl", institution="I100") == path
    assert "## Units" in path.with_suffix(".md").read_text()


def test_the_world_tells_why_a_publication_is_unmatched(tmp_path, monkeypatch):
    path, globs = _build(tmp_path, monkeypatch)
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
    assert con.execute("""
        SELECT doi, reason, work_id FROM work_units_unmatched ORDER BY doi
    """).fetchall() == [
        ("10.0000/w9", "not_in_selection", 9),
        ("10.9999/nowhere", "not_in_openalex", None),
    ]
    assert _works(con, "L1") == [2]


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
