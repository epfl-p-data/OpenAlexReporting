"""Opening a built database. Queries never write to it."""

from pathlib import Path

import duckdb

from . import config


def connect(path=None, read_only=True):
    """A connection to a built database. The default is the one built last."""
    path = Path(path) if path else config.current_db()
    if not path.is_file():
        raise FileNotFoundError(f"no OAR database at {path}")
    return duckdb.connect(str(path), read_only=read_only)
