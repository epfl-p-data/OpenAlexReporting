"""OAR builds a bibliometric database for any set of OpenAlex works.

    import oar

    oar.build(name="epfl", institution="I5124864")

The result is one DuckDB file and a markdown guide beside it. The guide
holds the queries, each with its result. After the build, nothing here needs
OAM or the network.
"""

import re
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from .build import build
from .config import set_data_dir
from .doc import doc
from .units import add_units


def _package_version():
    try:
        return version("openalex-reporting")
    except PackageNotFoundError:
        text = (Path(__file__).resolve().parents[1] / "pyproject.toml").read_text()
        match = re.search(r'(?m)^version = "([^"]+)"', text)
        if match is None:
            raise RuntimeError("pyproject.toml has no version")
        return match.group(1)


__version__ = _package_version()

__all__ = ["add_units", "build", "doc", "set_data_dir"]


def __dir__():
    return sorted(__all__ + ["__version__"])
