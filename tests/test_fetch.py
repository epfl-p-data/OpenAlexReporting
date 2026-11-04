from oar import config, fetch


class FakeAPI:
    def __init__(self):
        self.calls = []

    def get_json(self, url, params):
        self.calls.append((url, dict(params)))
        if "/works/W" in url:
            number = int(url.rstrip("/").rsplit("/", 1)[-1][1:])
            if number == 999:
                raise fetch.OpenAlexError("OpenAlex returned HTTP 404 for /works/W999")
            if number == 3:
                payload = _work(3, authors=2)
                payload["id"] = "https://openalex.org/W3000"
                return payload
            return _work(number, authors=4)
        ids = params["filter"].split(":", 1)[1].split("|")
        results = []
        for raw in ids:
            number = int(raw[1:])
            if number in (3, 999):
                continue
            authors = 100 if number == 1 else 2
            results.append(_work(number, authors=authors))
        return {"results": results, "meta": {"next_cursor": None}}


def _work(work_id, authors):
    return {
        "id": f"https://openalex.org/W{work_id}",
        "title": f"Paper {work_id}",
        "authorships": [{"author": {"id": f"A{i}"}} for i in range(authors)],
    }


def test_batches_cache_and_refetch_truncated_authorships(tmp_path):
    config.set_data_dir(tmp_path)
    api = FakeAPI()
    stats = fetch.fetch_works([1, 2, 3, 999], transport=api, workers=1)
    assert stats["requests"] == 4
    assert stats["missing"] == 1
    assert stats["refetched"] == 1
    cached = fetch.read_work(1)
    assert len(cached["authorships"]) == 4
    assert cached["_oar_full"] is True
    merged = fetch.read_work(3)
    assert merged["id"] == "https://openalex.org/W3"
    assert merged["_oar_canonical_id"] == "https://openalex.org/W3000"
    assert fetch.read_work(999)["_oar_single"] is True

    again = fetch.fetch_works([1, 2, 3, 999], transport=api, workers=1)
    assert again["requests"] == 0
    assert again["cached"] == 4


def test_lineage_pages_are_cached(tmp_path):
    config.set_data_dir(tmp_path)

    class Institutions:
        def __init__(self):
            self.calls = 0

        def get_json(self, url, params):
            self.calls += 1
            return {
                "results": [{"id": "https://openalex.org/I100"},
                            {"id": "https://openalex.org/I101"}],
                "meta": {"next_cursor": None},
            }

    api = Institutions()
    rows = fetch.fetch_lineage(["I100"], transport=api)
    assert rows == [(100, 100), (101, 100)]
    fetch.fetch_lineage(["I100"], transport=api)
    assert api.calls == 1
