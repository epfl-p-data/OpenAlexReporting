import pytest

from oar import config


@pytest.fixture(autouse=True)
def restore_data_dir():
    previous = config.DATA_DIR
    yield
    config.DATA_DIR = previous

