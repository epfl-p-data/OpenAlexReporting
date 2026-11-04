"""Paths, the API key, and the constants a build and a query share.

Nothing here touches the network or DuckDB. ``set_data_dir`` changes where this
process reads and writes; the default is ``~/oar-data``, or ``./data`` when the
code is a checkout of the repository.
"""

import os
from pathlib import Path

PACKAGE_DIR = Path(__file__).resolve().parent
REPO_DIR = PACKAGE_DIR.parent

SNAPSHOT_MAX_AGE_DAYS = 92
API_BASE = "https://api.openalex.org"
BATCH_SIZE = 100
# The list endpoint returns at most this many authorships. A work that comes back
# with exactly this many is fetched again, one work at a time, which has no cap.
AUTHORSHIP_CAP = 100

# World tables copied into every database built with world="ids".
# The value is the table name inside the database. work_funders and work_authors
# would collide with the entity tables, so the copies get a _world suffix.
WORLD_TABLES = {
    "work_metrics": "work_metrics",
    "works_attrs": "works_attrs",
    "work_institutions": "work_institutions",
    "work_funders": "work_funders_world",
    "dim_topics": "dim_topics",
    "dim_institutions": "dim_institutions",
    "dim_sources": "dim_sources",
    "dim_funders": "dim_funders",
}
# Added by world="all", so a researcher can be a peer without a second API fetch.
WORLD_ALL_TABLES = {
    "work_authors": "work_authors_world",
    "work_doi": "work_doi",
    "author_orcid": "author_orcid",
}

GROUPABLE = ("publication_year", "subfield", "is_proceedings", "oa_status", "work_type")


def _default_data_dir():
    override = os.environ.get("OAR_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if (REPO_DIR / "pyproject.toml").is_file() and (REPO_DIR / "oar").is_dir():
        return REPO_DIR / "data"
    return Path.home() / "oar-data"


def set_data_dir(path):
    """Read and write databases and the API cache here, for the rest of this process."""
    global DATA_DIR
    DATA_DIR = Path(path).expanduser().resolve()
    DATA_DIR.mkdir(parents=True, exist_ok=True)


DATA_DIR = _default_data_dir()


def cache_dir():
    return DATA_DIR / "cache"


def current_pointer():
    return DATA_DIR / "current.txt"


def remember(path):
    """The database ``indicators`` opens when no path is given."""
    pointer = current_pointer()
    pointer.parent.mkdir(parents=True, exist_ok=True)
    pointer.write_text(str(Path(path).resolve()))


def current_db():
    """The database built last in this data directory."""
    pointer = current_pointer()
    if pointer.is_file():
        path = Path(pointer.read_text().strip())
        if path.is_file():
            return path
    found = sorted(DATA_DIR.glob("*.duckdb"), key=lambda p: p.stat().st_mtime)
    if not found:
        raise RuntimeError(
            f"no OAR database in {DATA_DIR}. Build one with oar.build(...)."
        )
    return found[-1]


def api_key():
    """The OpenAlex key, from the environment or from a .env file in the working directory."""
    _load_dotenv()
    return os.environ.get("OPENALEX_API_KEY") or None


def mailto():
    _load_dotenv()
    return os.environ.get("OPENALEX_MAILTO") or None


def _load_dotenv():
    path = Path.cwd() / ".env"
    if not path.is_file():
        return
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name = name.strip()
        if name and name not in os.environ:
            os.environ[name] = value.strip().strip('"').strip("'")
