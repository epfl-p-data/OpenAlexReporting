"""The OpenAlex works of one selection, cached one gzipped JSON file per work.

A build asks for works by id, in batches of 100, which is the most the filter
accepts. The list endpoint stops at 100 authorships, so a work that comes back
with exactly that many is requested again on its own. The cache is shared by
every build in the data directory: a second institution reuses the papers the
two already share.

Tests pass a ``transport`` with a ``get_json(url, params)`` method. The default
transport is the OpenAlex API.
"""

import gzip
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import requests

from . import config
from .ids import numeric_id

_MISSING = "_oar_missing"
_FULL = "_oar_full"
_FETCHED = "_oar_fetched_at"
_SINGLE = "_oar_single"


class OpenAlexError(RuntimeError):
    pass


class HttpTransport:
    """GET JSON, retrying on a rate limit or a server error. The key stays out of errors."""

    def __init__(self, rps=10, attempts=6):
        self.rps = rps
        self.attempts = attempts
        self._limiter = _Limiter(rps)
        self._local = threading.local()

    def get_json(self, url, params):
        self._limiter.wait()
        session = getattr(self._local, "session", None)
        if session is None:
            session = requests.Session()
            session.headers["User-Agent"] = "oar"
            self._local.session = session
        delay = 1.0
        last = None
        for attempt in range(self.attempts):
            try:
                response = session.get(url, params=params, timeout=120)
            except requests.RequestException as exc:
                last = str(exc)
                time.sleep(delay)
                delay = min(delay * 2, 30)
                continue
            if response.status_code == 429 or response.status_code >= 500:
                last = f"HTTP {response.status_code}"
                retry = response.headers.get("Retry-After")
                time.sleep(float(retry) if retry else delay)
                delay = min(delay * 2, 60)
                continue
            if response.status_code >= 400:
                detail = response.text[:300].replace("\n", " ")
                raise OpenAlexError(
                    f"OpenAlex returned HTTP {response.status_code} for {url}: {detail}"
                )
            return response.json()
        raise OpenAlexError(f"OpenAlex request failed after {self.attempts} tries: {last}")


class _Limiter:
    def __init__(self, rps):
        self.interval = 1.0 / rps if rps else 0
        self._lock = threading.Lock()
        self._next = 0.0

    def wait(self):
        if self.interval <= 0:
            return
        with self._lock:
            now = time.monotonic()
            delay = max(0.0, self._next - now)
            self._next = max(now, self._next) + self.interval
        if delay:
            time.sleep(delay)


def cache_path(work_id):
    return config.cache_dir() / "works" / f"{int(work_id) % 1000:03d}" / f"{int(work_id)}.json.gz"


def lineage_path(institution_id):
    return config.cache_dir() / "lineage" / f"{int(institution_id)}.json"


def read_work(work_id):
    """The cached work, or None when this build has never asked for it."""
    path = cache_path(work_id)
    if not path.is_file():
        return None
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        return json.load(handle)


def write_work(work_id, payload):
    path = cache_path(work_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    with gzip.open(temporary, "wt", encoding="utf-8") as handle:
        json.dump(payload, handle)
    temporary.replace(path)


def _params(extra):
    params = dict(extra)
    key = config.api_key()
    if key:
        params["api_key"] = key
    mailto = config.mailto()
    if mailto:
        params["mailto"] = mailto
    return params


def _stamp(payload):
    payload[_FETCHED] = datetime.now(timezone.utc).isoformat()
    return payload


def _incomplete(payload):
    """A list response with 100 authorships may be truncated. A single response is not."""
    if not payload or payload.get(_MISSING) or payload.get(_FULL):
        return False
    return len(payload.get("authorships") or []) >= config.AUTHORSHIP_CAP


def _select():
    return ",".join((
        "id", "doi", "title", "display_name", "publication_year", "publication_date",
        "type", "language", "primary_location", "locations", "best_oa_location",
        "open_access", "cited_by_count", "counts_by_year", "authorships",
        "primary_topic", "topics", "keywords", "sustainable_development_goals",
        "awards", "apc_list", "apc_paid", "is_retracted", "biblio",
        "abstract_inverted_index", "funders",
    ))


def fetch_works(work_ids, refresh=False, transport=None, workers=None, rps=None):
    """Cache every work. Already cached works are skipped, unless ``refresh``.

    Returns the request counts a build prints.
    """
    transport = transport or HttpTransport(rps=rps or _rps())
    workers = workers if workers is not None else _workers()
    wanted = [int(i) for i in work_ids]
    if refresh:
        missing = wanted
    else:
        missing = [i for i in wanted if read_work(i) is None]

    stats = {"requests": 0, "fetched": 0, "cached": len(wanted) - len(missing),
             "missing": 0, "refetched": 0}
    if missing and config.api_key() is None and transport.__class__ is HttpTransport:
        print("warning: no OPENALEX_API_KEY. OpenAlex's daily limit is too low "
              "for a full institution; set the key and rerun, the cache is kept.")

    batches = [missing[i:i + config.BATCH_SIZE] for i in range(0, len(missing), config.BATCH_SIZE)]
    lock = threading.Lock()
    done = 0

    def one_batch(batch):
        nonlocal done
        found = _fetch_batch(batch, transport)
        with lock:
            stats["requests"] += 1
            for work_id in batch:
                payload = found.get(work_id)
                if payload is None:
                    write_work(work_id, _stamp({_MISSING: True}))
                    stats["missing"] += 1
                else:
                    payload[_FULL] = len(payload.get("authorships") or []) < config.AUTHORSHIP_CAP
                    write_work(work_id, _stamp(payload))
                    stats["fetched"] += 1
            done += len(batch)
            if done == len(missing) or done % 1000 < config.BATCH_SIZE:
                print(f"fetched {done:,} of {len(missing):,} works "
                      f"({stats['requests']:,} requests)")

    if batches:
        if workers <= 1 or len(batches) == 1:
            for batch in batches:
                one_batch(batch)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                list(pool.map(one_batch, batches))

    # A list result comes back under the id OpenAlex kept. A merged work is
    # absent there and answers at /works/W<old> with its new id. Keep the
    # snapshot's id, which is what the scores join on.
    unresolved = [i for i in wanted if _awaiting_single(read_work(i))]

    def one_missing(work_id):
        payload = _fetch_one(work_id, transport)
        with lock:
            stats["requests"] += 1
            if payload is None:
                write_work(work_id, _stamp({_MISSING: True, _SINGLE: True, _FULL: True}))
            else:
                _bind(payload, work_id)
                write_work(work_id, _stamp(payload))
                stats["fetched"] += 1
            done_one = stats["requests"]
        if done_one % 500 == 0:
            print(f"looked up {done_one:,} works the list did not return")

    _map(unresolved, one_missing, workers)
    if unresolved:
        gone = sum(1 for i in unresolved if (read_work(i) or {}).get(_MISSING))
        print(f"list missed {len(unresolved):,} works: "
              f"{len(unresolved) - gone:,} merged, {gone:,} gone")

    truncated = [i for i in wanted if _incomplete(read_work(i))]

    def one_truncated(work_id):
        payload = _fetch_one(work_id, transport)
        with lock:
            stats["requests"] += 1
            stats["refetched"] += 1
            if payload is None:
                current = read_work(work_id) or {}
                current[_FULL] = True
                write_work(work_id, current)
            else:
                _bind(payload, work_id)
                payload[_FULL] = True
                write_work(work_id, _stamp(payload))
            done_one = stats["refetched"]
        if done_one % 200 == 0:
            print(f"refetched {done_one:,} of {len(truncated):,} "
                  f"works that list 100 authorships")

    _map(truncated, one_truncated, workers)
    if truncated:
        print(f"refetched {len(truncated):,} works that list 100 authorships")
    stats["missing"] = sum(
        1 for i in wanted if (read_work(i) or {}).get(_MISSING)
    )
    return stats


def _map(items, function, workers):
    if not items:
        return
    if workers <= 1 or len(items) == 1:
        for item in items:
            function(item)
        return
    with ThreadPoolExecutor(max_workers=workers) as pool:
        list(pool.map(function, items))


def _awaiting_single(payload):
    """A list miss that has not been requested on its own yet."""
    return bool(payload and payload.get(_MISSING) and not payload.get(_SINGLE))


def _bind(payload, work_id):
    """Store the work under the id that was asked for, which the snapshot uses."""
    found = numeric_id(payload.get("id"), letter="W")
    if found is not None and found != work_id:
        payload["_oar_canonical_id"] = payload["id"]
        payload["id"] = f"https://openalex.org/W{work_id}"
    payload[_FULL] = len(payload.get("authorships") or []) < config.AUTHORSHIP_CAP
    return payload


def _fetch_batch(batch, transport):
    filt = "openalex:" + "|".join(f"W{i}" for i in batch)
    payload = transport.get_json(
        f"{config.API_BASE}/works",
        _params({"filter": filt, "per-page": config.BATCH_SIZE, "select": _select()}),
    )
    found = {}
    for work in payload.get("results") or []:
        work_id = numeric_id(work.get("id"), letter="W")
        if work_id is not None:
            found[work_id] = work
    return found


def _fetch_one(work_id, transport):
    try:
        payload = transport.get_json(
            f"{config.API_BASE}/works/W{work_id}",
            _params({"select": _select()}),
        )
    except OpenAlexError as exc:
        if "HTTP 404" in str(exc):
            return None
        raise
    if payload.get("id"):
        return payload
    return None


def fetch_lineage(institutions, transport=None, refresh=False):
    """``(institution_id, root_id)`` for an institution and the units under it.

    OpenAlex's ``lineage`` filter returns the institution and its children. The
    pairs let a collaboration count a lab and its university as one organisation.
    """
    transport = transport or HttpTransport(rps=_rps())
    rows = []
    for raw in institutions:
        root = numeric_id(raw, letter="I")
        if root is None:
            raise ValueError(f"institution: not an OpenAlex id: {raw!r}")
        cached = lineage_path(root)
        if cached.is_file() and not refresh:
            members = json.loads(cached.read_text())
        else:
            members = _lineage_members(root, transport)
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_text(json.dumps(members))
        if root not in members:
            members.append(root)
        rows.extend((member, root) for member in members)
    return rows


def _lineage_members(root, transport):
    members = []
    cursor = "*"
    while cursor:
        payload = transport.get_json(
            f"{config.API_BASE}/institutions",
            _params({
                "filter": f"lineage:I{root}",
                "select": "id",
                "per-page": 200,
                "cursor": cursor,
            }),
        )
        for row in payload.get("results") or []:
            number = numeric_id(row.get("id"), letter="I")
            if number is not None:
                members.append(number)
        cursor = (payload.get("meta") or {}).get("next_cursor")
    return members


def _rps():
    import os
    return float(os.environ.get("OAR_RPS", "10"))


def _workers():
    import os
    return int(os.environ.get("OAR_WORKERS", "8"))
