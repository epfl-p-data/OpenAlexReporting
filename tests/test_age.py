from datetime import date

from oar.build import _warn_if_stale


def test_stale_snapshot_names_its_age(capsys):
    _warn_if_stale("2020-01-01", today=date(2026, 10, 30))
    out = capsys.readouterr().out
    assert "2020-01-01" in out
    assert "days old" in out


def test_fresh_snapshot_is_quiet(capsys):
    _warn_if_stale("2026-10-14", today=date(2026, 10, 30))
    assert capsys.readouterr().out == ""
