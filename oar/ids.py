"""OpenAlex identifier shapes.

The warehouse stores ids as numbers, and DOIs and ORCIDs bare and lowercased.
The same rules as OAM, so a row joins either way.
"""

import re

_DIGITS = re.compile(r"(\d+)\s*$")
_PREFIXED = re.compile(r"(?:https?://openalex\.org/)?([A-Za-z])(\d+)\s*$")
_DOI = re.compile(r"^(https?://(dx\.)?doi\.org/|doi:)", re.IGNORECASE)
_ORCID = re.compile(r"^https?://orcid\.org/", re.IGNORECASE)


def numeric_id(value, letter=None):
    """``https://openalex.org/W2741809807`` -> ``2741809807``.

    letter  when set, a prefixed id must carry that letter. A bare number is
            still accepted. Without letter, the trailing digits are kept, which
            is what a subfield URL (``.../subfields/1702``) needs.
    """
    if value is None or value is False:
        return None
    text = str(value).strip()
    if not text:
        return None
    if letter is None:
        match = _DIGITS.search(text)
        return int(match.group(1)) if match else None
    if text.isdigit():
        return int(text)
    match = _PREFIXED.fullmatch(text)
    if match is None or match.group(1).upper() != letter.upper():
        return None
    return int(match.group(2))


def work_id(value):
    """A work id in any shape, or an error naming the value."""
    number = numeric_id(value, letter="W")
    if number is None:
        raise ValueError(f"not an OpenAlex work id: {value!r}")
    return number


def clean_doi(doi):
    if not doi:
        return None
    bare = _DOI.sub("", str(doi).strip()).lower()
    return bare or None


def clean_orcid(orcid):
    if not orcid:
        return None
    bare = _ORCID.sub("", str(orcid).strip()).lower()
    return bare or None


def abstract_text(index):
    """Rebuild the abstract OpenAlex stores as an inverted index."""
    if not isinstance(index, dict) or not index:
        return None
    slots = []
    for word, positions in index.items():
        for position in positions or []:
            slots.append((position, word))
    if not slots:
        return None
    slots.sort()
    return " ".join(word for _, word in slots)
