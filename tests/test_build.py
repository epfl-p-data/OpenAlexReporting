import re
import sys

import duckdb
import pytest

import oar
from oar import config

from tests.fixture import ENTITY_IDS, cache_entity, snapshot, write_oam


def _patch(monkeypatch, tmp_path, globs):
    config.set_data_dir(tmp_path / "oar")
    module = sys.modules["oar.build"]
    monkeypatch.setattr(module, "snapshot_info", snapshot)
    monkeypatch.setattr(module, "resolve_ids", lambda selection: list(ENTITY_IDS))
    monkeypatch.setattr(module, "parquet_glob", lambda table: globs[table])
    monkeypatch.setattr(module, "edges_installed", lambda: None)
    monkeypatch.setattr(module.fetch, "fetch_works", lambda *a, **k: cache_entity())


def _rows(con, title, old=None, new=None):
    sql = oar.doc.examples()[title]
    if old is not None:
        sql = sql.replace(old, new)
    relation = con.execute(sql)
    columns = [item[0] for item in relation.description]
    return [dict(zip(columns, row)) for row in relation.fetchall()]


def test_build_cohort_rule_and_examples(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    path = oar.build(name="epfl", institution="I100")
    con = duckdb.connect(str(path), read_only=True)

    by_id = {row["work_id"]: row for row in con.execute("""
        SELECT work_id, publication_year, api_publication_year, cohort_changed,
               api_status, oa_status, title
        FROM works ORDER BY work_id
    """).fetchdf().to_dict("records")}
    assert by_id[1]["publication_year"] == 2020
    assert by_id[1]["api_publication_year"] == 2019
    assert bool(by_id[1]["cohort_changed"]) is True
    assert by_id[2]["cohort_changed"] == False  # noqa: E712
    assert by_id[4]["cohort_changed"] == True  # noqa: E712  null vs false
    assert by_id[5]["api_status"] == "missing"
    assert by_id[5]["oa_status"] == "bronze"
    assert by_id[1]["title"] == "Paper 1"

    impact = {row["year"]: row for row in _rows(con, "Impact by year")}
    assert sorted(impact) == [2020, 2021]
    counts = {row["year"]: row for row in _rows(con, "Publications by year")}
    # The API no longer has work 5, so it has no type and is not a publication.
    assert (counts[2020]["works"], counts[2020]["publications"], counts[2020]["scored"]) == (4, 3, 3)
    peers = {row["name"]: row for row in _rows(
        con, "Compare universities over several years", "35440088", "200")}
    assert (peers["ETH Zurich"]["papers"], peers["ETH Zurich"]["scored"]) == (2, 2)
    assert (peers["selection"]["papers"], peers["selection"]["scored"]) == (5, 3)
    ada = _rows(con, "Find an author", "Smith", "Ada")
    assert [(row["author_id"], row["main_institution"], row["works"]) for row in ada] == [(9, "EPFL", 4)]
    funder = _rows(con, "Find a funder", "European Research Council", "snsf")
    assert [(row["funder_id"], row["works"]) for row in funder] == [(1, 4)]
    assert _rows(con, "Works of a funder", "European Research Council", "snsf") == [
        {"works": 4, "scored": 3}]
    assert impact[2020]["papers"] == 4
    assert impact[2021]["papers"] == 1
    assert impact[2020]["scored"] == 3
    assert impact[2021]["scored"] == 0
    assert impact[2020]["citations"] == 4
    assert impact[2020]["citations_per_paper"] == pytest.approx(4 / 3)
    assert impact[2020]["mncs"] == pytest.approx(7 / 3)
    assert impact[2020]["pct_cited"] == pytest.approx(200 / 3)
    assert impact[2020]["p_top10"] == 2
    assert impact[2020]["p_top1"] == 1
    assert impact[2020]["hot"] == 1
    assert impact[2020]["percentile"] == pytest.approx(1.999 / 3)
    assert 1 - impact[2020]["percentile"] == pytest.approx(1 - 1.999 / 3)

    frac = _rows(con, "Fractional counting")[0]
    assert frac["mncs_frac"] == pytest.approx(1.75)
    assert frac["citations_frac"] == pytest.approx(2)
    assert frac["pp_international_frac"] == pytest.approx(12.5)
    assert frac["pp_single_institution_frac"] == pytest.approx(75)

    collab = _rows(con, "Collaboration by year")
    assert sum(row["international"] for row in collab) == 1
    assert sum(row["domestic"] for row in collab) == 1
    assert sum(row["industry"] for row in collab) == 1
    assert sum(row["single_institution"] for row in collab) == 3

    access = _rows(con, "Open access by year")
    papers = sum(row["papers"] for row in access)
    assert 100 * sum(row["gold"] for row in access) / papers == pytest.approx(20)
    assert 100 * sum(row["bronze"] for row in access) / papers == pytest.approx(20)
    assert sum(row["repository"] for row in access) == 1
    assert sum(row["repository_submitted"] for row in access) == 1

    assert _rows(con, "h-index")[0]["h_index"] == 2
    relative = _rows(con, "Impact relative to the world")
    assert [row["year"] for row in relative] == [2020]
    assert relative[0]["irw"] == pytest.approx((4 / 3) / 6.8)
    assert relative[0]["irw_frac"] == pytest.approx(0.125)

    compared = _rows(con, "Compare with a peer, a country and the world", "35440088", "200")
    eth = [row for row in compared if row["name"] == "ETH Zurich"]
    assert sum(row["scored"] for row in eth) == 2
    assert eth[0]["mncs"] == pytest.approx(1.5)
    assert sum(row["citations"] for row in eth) == 22
    swiss = [row for row in compared if row["name"] == "Switzerland"]
    assert sum(row["papers"] for row in swiss) == 6
    world = [row for row in compared if row["name"] == "world"]
    assert sum(row["papers"] for row in world) == 11
    assert sum(row["scored"] for row in world) == 5

    assert con.execute("""
        SELECT subfield_name FROM dim_topics WHERE subfield_id = 1702
    """).fetchone()[0] == "Artificial Intelligence"

    partners = {row["display_name"]: row for row in _rows(con, "Partners")}
    assert set(partners) == {"EPFL", "EPFL lab", "ETH Zurich", "Acme"}
    assert partners["EPFL"]["works"] == 4
    assert partners["EPFL lab"]["works"] == 1
    assert partners["ETH Zurich"]["display_name"] == "ETH Zurich"
    assert partners["Acme"]["coauthors"] == 1
    assert sorted({row["country_code"] for row in partners.values()}) == ["CH", "US"]

    again = oar.build(name="epfl", institution="I100")
    assert again == path

    con = duckdb.connect(str(path), read_only=True)
    assert con.execute("SELECT ncs FROM work_metrics WHERE work_id = 4").fetchone()[0] is None
    assert con.execute("SELECT citations FROM work_metrics WHERE work_id = 4").fetchone()[0] == 4
    assert con.execute("SELECT ncs FROM work_metrics WHERE work_id = 1").fetchone()[0] == 2
    reasons = con.execute(
        "SELECT excluded_because FROM works WHERE work_id = 5"
    ).fetchone()[0]
    assert list(reasons) == ["not_english"]
    assert con.execute("SELECT in_scope FROM works WHERE work_id = 1").fetchone()[0] is True
    mismatch = con.execute("""
        SELECT count(*) FROM work_metrics m
        SEMI JOIN entity_works e ON e.work_id = m.work_id
        WHERE m.cohort_is_reliable
          AND m.citations <> (
              SELECT count(*) FROM citations_received c WHERE c.cited_id = m.work_id
          )
    """).fetchone()[0]
    assert mismatch == 0
    flags = con.execute("""
        SELECT citing_id, is_author_self_citation, citing_in_entity
        FROM citations_received WHERE cited_id = 1 ORDER BY citing_id
    """).fetchall()
    assert flags == [(11, True, False), (13, False, False)]
    assert con.execute("""
        SELECT count(*) FROM citations_received WHERE citing_id = 12
    """).fetchone()[0] == 0
    assert con.execute("""
        SELECT citing_id, cited_id FROM references_made ORDER BY cited_id
    """).fetchall() == [(1, 3), (1, 9)]
    stats = con.execute("""
        SELECT n_works, is_reliable FROM cohort_stats
        WHERE publication_year = 2020 AND subfield = 1702 AND NOT is_proceedings
    """).fetchone()
    assert stats == (5, False)
    assert con.execute("""
        SELECT count(*) FROM information_schema.tables
        WHERE table_schema = 'main' AND table_name LIKE 'api_%'
    """).fetchone()[0] == 0
    assert con.execute("""
        SELECT count(*) FROM information_schema.columns
        WHERE table_schema = 'main' AND column_name = 'updated_date'
    """).fetchone()[0] == 0
    tables = {
        row[0] for row in con.execute("""
            SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'
        """).fetchall()
    }
    assert "work_collab" in tables
    assert "world_year" not in tables
    assert "entity_direct" not in tables
    assert "entity_institutions" not in tables
    assert con.execute("SELECT oar_version FROM build_info").fetchone()[0] == oar.__version__
    assert con.execute("""
        SELECT count(*) FROM duckdb_functions()
        WHERE function_name IN ('indicators_overall', 'indicators_by_year',
                                'baseline_world_by_year', 'baseline_country_by_year')
    """).fetchone()[0] == 0
    from oar.schema import TABLES
    for table in tables:
        assert table in TABLES, table
        described = TABLES[table]["columns"]
        for (column,) in con.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = ?
        """, [table]).fetchall():
            assert column in described, (table, column)
    text = path.with_name("AGENTS.md").read_text()
    assert path == tmp_path / "oar" / "epfl-2026-10-14" / "epfl-2026-10-14.duckdb"
    assert text.startswith("<!-- Written by OAR for epfl-2026-10-14.duckdb.")
    assert not path.with_suffix(".md").exists()
    assert "2026-10-14" in text
    assert "count(ncs)" in text
    assert "Of 5 works, 4 (80.0%) are in scope and 3 (60.0%) are scored." in text
    assert text.index("## Rules") < text.index("## Examples") < text.index("## Tables")
    assert "EPFL (I100), OpenAlex snapshot 2026-10-14: 5 works, 3 of them scored." in text
    assert "Impact covers scored papers only, 60% of the selection." in text
    assert "Every other work in OpenAlex, 11 of them" in text
    assert '{"institution"' not in text
    assert "built with world=None" not in text
    assert "{{" not in text
    _assert_examples_have_results(text)


def test_world_none_sees_only_the_selection(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    path = oar.build(name="local", institution="I100", world=None, details=False)
    con = duckdb.connect(str(path), read_only=True)
    impact = {row["year"]: row for row in _rows(con, "Impact by year")}
    assert impact[2020]["scored"] == 3
    assert impact[2020]["mncs"] == pytest.approx(7 / 3)
    copied = con.execute("SELECT count(*) FROM work_metrics").fetchone()[0]
    inside = con.execute("""
        SELECT count(*) FROM work_metrics m
        SEMI JOIN entity_works e USING (work_id)
    """).fetchone()[0]
    assert copied == inside
    text = path.with_name("AGENTS.md").read_text()
    assert "built with world=None" in text
    assert "only the selection" in text
    _assert_examples_have_results(text)


def test_every_table_and_column_is_in_the_text(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    path = oar.build(name="epfl", institution="I100")
    con = duckdb.connect(str(path), read_only=True)
    text = path.with_name("AGENTS.md").read_text()
    tables = text[text.index("## Tables"):]
    for table, columns in con.execute("""
        SELECT table_name, list(column_name) FROM duckdb_columns()
        WHERE NOT internal GROUP BY ALL
    """).fetchall():
        block = re.search(rf"### {table}\n(.*?)(?=\n### |\nNot in this file|\Z)", tables, re.S)[1]
        assert all(f"`{column}`" in block for column in columns), table
        assert f"`{table}`" in text[:text.index("## Examples")], table
    assert "`dim_units`" not in text and "`author_orcid`" not in text[:text.index("## Tables")]


def test_groups_and_joins_name_what_exists(tmp_path, monkeypatch):
    from oar.schema import GROUPS, JOINS, TABLES
    assert sorted(table for _, _, tables in GROUPS for table in tables) == sorted(TABLES)
    for left, columns, right, keys, _note in JOINS:
        assert set(keys) <= set(TABLES[right]["columns"]), right
        for table in left:
            assert set(columns) <= set(TABLES[table]["columns"]), table
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    con = duckdb.connect(str(oar.build(name="epfl", institution="I100")), read_only=True)
    present = {row[0] for row in con.execute("SELECT table_name FROM duckdb_tables()").fetchall()}
    for _left, _columns, right, keys, _note in JOINS:
        if right in present:  # unique on the right, as the text says
            total, distinct = con.execute(f"""
                SELECT count(*), count(DISTINCT ({", ".join(keys)}, 0)) FROM {right}
            """).fetchone()
            assert total == distinct, right


def test_an_agents_file_of_someone_else_is_left_alone(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    folder = tmp_path / "oar" / "epfl-2026-10-14"
    folder.mkdir(parents=True)
    mine = folder / "AGENTS.md"
    mine.write_text("# My own rules\n")
    with pytest.raises(FileExistsError, match="not written by OAR"):
        oar.build(name="epfl", institution="I100")
    assert mine.read_text() == "# My own rules\n"
    assert not list(folder.glob("*.duckdb"))

    mine.unlink()
    path = oar.build(name="epfl", institution="I100")
    first = mine.read_text()
    oar.doc(path)
    assert mine.read_text() == first

    # A second database in the same folder does not take the file over.
    second = folder / "other.duckdb"
    second.write_bytes(path.read_bytes())
    with pytest.raises(FileExistsError, match="describes epfl-2026-10-14.duckdb"):
        oar.doc(second)
    assert mine.read_text() == first
    # A renamed database does.
    path.unlink()
    oar.doc(second)
    assert "for other.duckdb" in mine.read_text()


def test_missing_edges_stop_the_build(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam", with_edges=False)
    _patch(monkeypatch, tmp_path, globs)
    with pytest.raises(RuntimeError, match="oam.download\\(edges=True\\)"):
        oar.build(name="epfl", institution="I100")


def test_incomplete_downloaded_edges_stop_the_build(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    monkeypatch.setattr(sys.modules["oar.build"], "edges_installed", lambda: False)
    with pytest.raises(RuntimeError, match="oam.download\\(edges=True\\)"):
        oar.build(name="epfl", institution="I100")


def _assert_examples_have_results(text):
    parts = re.split(r"```sql\n.*?```\n\n", text, flags=re.S)
    assert len(parts) == len(oar.doc.examples()) + 1
    for part in parts[1:]:
        assert part.startswith("| "), part[:80]
