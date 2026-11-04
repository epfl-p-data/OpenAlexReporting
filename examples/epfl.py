"""EPFL next to ETH Zurich and next to Switzerland.

Needs an OAM dataset (``oam.download(edges=True)``) and ``OPENALEX_API_KEY``.
The first run fetches EPFL's works. A later run reuses the cache.

    python examples/epfl.py
"""

import oar

oar.build(name="epfl", institution="I5124864")

print("\nEPFL")
print(oar.indicators(by=None).round(2).T)

print("\nETH Zurich")
print(oar.baseline(institution="I35440088", by=None).round(2).T)

print("\nSwitzerland")
print(oar.baseline(country="CH", by=None).round(2).T)

print("\nPartners")
print(oar.partners().head(15).to_string(index=False))
