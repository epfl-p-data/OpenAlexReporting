"""The OAM dataset a build reads. Querying a finished database never comes here.

OAM is imported inside the functions, so ``import oar`` works without it installed.
"""

import json


def require_oam():
    try:
        import oam
    except ImportError as exc:
        raise RuntimeError(
            "oar.build needs the OAM data, and the openalex-metrics package that "
            "reads it. Install both with pip install 'openalex-reporting[build]', "
            "then oam.download()."
        ) from exc
    return oam


def snapshot_info():
    """Snapshot date, scope and the citation counting the installed OAM data used."""
    oam = require_oam()
    bundle = oam.installed()
    if bundle:
        analysis = bundle.get("analysis") or {}
        return {
            "snapshot": bundle["snapshot"],
            "oam_version": bundle.get("oam_version"),
            "scope_hash": bundle.get("scope_hash"),
            "citation_window": analysis.get("citation_window"),
            "exclude_self_citations": bool(analysis.get("exclude_self_citations")),
            "data_dir": str(oam.config.DATA_DIR),
        }

    state = oam.config.STORE_STATE_PATH
    if not state.is_file():
        raise RuntimeError(
            f"no OAM data in {oam.config.DATA_DIR}. "
            f"Download it with oam.download(), or build it with oam.build()."
        )
    snapshot = json.loads(state.read_text()).get("date")
    analysis = {}
    recorded = getattr(oam, "_metrics", None)
    if recorded is not None:
        analysis = recorded.recorded_analysis() or {}
    return {
        "snapshot": snapshot,
        "oam_version": getattr(oam, "__version__", None),
        "scope_hash": None,
        "citation_window": analysis.get("citation_window"),
        "exclude_self_citations": bool(analysis.get("exclude_self_citations")),
        "data_dir": str(oam.config.DATA_DIR),
    }


def edges_installed():
    """Whether a downloaded OAM dataset has its citation links in full. None for a local build.

    A download records the links' sizes in bundle.json, so a half-copied file
    is caught here. A local build has no such record.
    """
    oam = require_oam()
    if oam.installed() is None:
        return None
    citation_links = getattr(oam, "citation_links", None)
    return citation_links is not None and citation_links() is not None


def parquet_glob(table):
    """Glob of one OAM parquet table, in the layout ``oam.download()`` installs."""
    oam = require_oam()
    return oam.config.table_glob(table)


def resolve_ids(selection):
    """Work ids for a selection, from OAM. The arguments are ``oam.resolve``'s."""
    if not selection:
        raise ValueError(
            "give a selection, for example oar.build(institution='I5124864')"
        )
    oam = require_oam()
    return list(oam.resolve(**selection))
