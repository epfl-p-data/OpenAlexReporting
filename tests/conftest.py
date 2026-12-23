import pytest

from oar import config


@pytest.fixture(autouse=True)
def restore_data_dir():
    previous = config.DATA_DIR
    yield
    config.DATA_DIR = previous


@pytest.fixture(autouse=True)
def no_installed_oam(monkeypatch):
    """Unit matching looks for an installed OAM dataset. Tests never read a real one."""
    def missing():
        raise RuntimeError("no OAM data")
    monkeypatch.setattr("oar.units.snapshot_info", missing)
