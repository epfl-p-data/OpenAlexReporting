"""Build the EPFL database and compare it with ETH Zurich and Switzerland.

Needs an OAM dataset (``oam.download(edges=True)``) and ``OPENALEX_API_KEY``.
The first run fetches EPFL's works. A later run reuses the cache.

    python examples/epfl.py
"""

import duckdb

import oar

path = oar.build(name="epfl", institution="I5124864")
con = duckdb.connect(str(path), read_only=True)
sql = oar.doc.examples()["Compare with a peer, a country and the world"]
frame = con.execute(sql).fetchdf()
recent = frame[frame["year"].between(2021, 2024)]
print(recent.to_string(index=False))
