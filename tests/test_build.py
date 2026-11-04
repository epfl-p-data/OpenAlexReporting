import sys

import pytest

import oar
from oar import config

from tests.fixture import ENTITY_IDS, LINEAGE, cache_entity, snapshot, write_oam


def _patch(monkeypatch, tmp_path, globs):
    config.set_data_dir(tmp_path / "oar")
    module = sys.modules["oar.build"]
    monkeypatch.setattr(module, "snapshot_info", snapshot)
    monkeypatch.setattr(module, "resolve_ids", lambda selection: list(ENTITY_IDS))
    monkeypatch.setattr(module, "parquet_glob", lambda table: globs[table])
    monkeypatch.setattr(module, "edges_installed", lambda: None)
    monkeypatch.setattr(module.fetch, "fetch_works", lambda *a, **k: cache_entity())
    monkeypatch.setattr(module.fetch, "fetch_lineage", lambda *a, **k: list(LINEAGE))


def test_build_cohort_rule_and_indicators(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    path = oar.build(name="epfl", institution="I100")

    works = oar.works()
    by_id = works.set_index("work_id")
    assert by_id.loc[1, "publication_year"] == 2020
    assert by_id.loc[1, "api_publication_year"] == 2019
    assert bool(by_id.loc[1, "cohort_changed"]) is True
    assert by_id.loc[2, "cohort_changed"] == False  # noqa: E712
    assert by_id.loc[4, "cohort_changed"] == True  # noqa: E712  null vs false
    assert by_id.loc[5, "api_status"] == "missing"
    assert by_id.loc[5, "oa_status"] == "bronze"
    assert by_id.loc[1, "title"] == "Paper 1"

    overall = oar.indicators(by=None).iloc[0]
    assert overall.P_all == 5
    assert overall.P_scored == 3
    assert overall.TCS_full == 4
    assert overall.MCS_full == pytest.approx(4 / 3)
    assert overall.MNCS_full == pytest.approx(7 / 3)
    assert overall.PP_cited_full == pytest.approx(200 / 3)
    assert overall.P_top10_full == 2
    assert overall.P_top1_full == 1
    assert overall.P_hot_full == 1
    assert overall.h_index == 2
    assert overall.percentile_full == pytest.approx(1.999 / 3)
    assert overall.percentile_incites_full == pytest.approx(1 - 1.999 / 3)
    assert overall.IRW_full == pytest.approx((4 / 3) / 6.8)
    frac = oar.indicators(by=None, counting="frac").iloc[0]
    assert frac.MNCS_frac == pytest.approx(1.75)
    assert frac.TCS_frac == pytest.approx(2)
    assert frac.IRW_frac == pytest.approx(0.125)
    assert frac.PP_international_frac == pytest.approx(12.5)
    assert frac.PP_single_institution_frac == pytest.approx(75)

    assert overall.P_international_full == 1
    assert overall.P_domestic_full == 1
    assert overall.P_industry_full == 1
    assert overall.P_single_institution_full == 3
    assert overall.PP_oa_gold_full == pytest.approx(20)
    assert overall.PP_oa_bronze_full == pytest.approx(20)
    assert overall.P_green_repository_full == 1
    assert overall.P_green_submitted_full == 1

    by_year = oar.indicators(by="publication_year")
    assert list(by_year.publication_year) == [2020, 2021]
    assert list(by_year.P_all) == [4, 1]
    assert list(by_year.P_scored) == [3, 0]

    eth = oar.baseline(institution="I200", by=None).iloc[0]
    assert eth.P_scored == 2
    assert eth.MNCS_full == pytest.approx(1.5)
    assert eth.TCS_full == 22

    swiss = oar.baseline(country="CH", by=None).iloc[0]
    assert swiss.P_all == 6
    world = oar.baseline(world=True, by=None).iloc[0]
    assert world.P_all == 11
    assert world.P_scored == 5
    assert world.IRW_full == pytest.approx(1)
    named = oar.indicators(by="subfield").iloc[0]
    assert named.subfield_name == "Artificial Intelligence"

    partners = oar.partners()
    assert list(partners.partner_id) == [200, 300]
    assert partners.set_index("partner_id").loc[200, "display_name"] == "ETH Zurich"
    assert partners.set_index("partner_id").loc[300, "coauthors"] == 1
    countries = oar.partners(level="country")
    assert list(countries.country_code) == ["CH", "US"]

    con = oar.connect(path)
    macro = con.execute("SELECT P_all, P_scored FROM indicators_overall()").fetchone()
    assert macro == (5, 3)
    assert con.execute("SELECT count(*) FROM baseline_world_by_year()").fetchone()[0] > 0

    again = oar.build(name="epfl", institution="I100")
    assert again == path

    con = oar.connect(path)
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
    from oar.schema import TABLES
    for (table,) in con.execute("""
        SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'
    """).fetchall():
        assert table in TABLES, table
        described = TABLES[table]["columns"]
        for (column,) in con.execute("""
            SELECT column_name FROM information_schema.columns
            WHERE table_schema = 'main' AND table_name = ?
        """, [table]).fetchall():
            assert column in described, (table, column)
    text = path.with_suffix(".md").read_text()
    assert "2026-10-14" in text
    assert "count(ncs)" in text
    assert "## Which papers are here, and which are scored" in text
    assert "oam.download(edges=True)" in text
    assert "{{" not in text


def test_world_none_has_no_baseline(tmp_path, monkeypatch):
    globs = write_oam(tmp_path / "oam")
    _patch(monkeypatch, tmp_path, globs)
    oar.build(name="local", institution="I100", world=None, details=False)
    row = oar.indicators(by=None).iloc[0]
    assert row.P_scored == 3
    assert row.MNCS_full == pytest.approx(7 / 3)
    assert row.IRW_full != row.IRW_full  # null: no world table
    with pytest.raises(RuntimeError, match="world=None"):
        oar.baseline(world=True)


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
