"""Stable de-duplication using source ID, URL, then a composite fingerprint."""

import re
import unicodedata
from urllib.parse import urlsplit, urlunsplit


def _norm(value: str) -> str:
    text = unicodedata.normalize("NFKC", value or "").casefold()
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def _url(value: str) -> str:
    if not value:
        return ""
    parts = urlsplit(value)
    return urlunsplit((parts.scheme.casefold(), parts.netloc.casefold(), parts.path.rstrip("/"), "", ""))


def deduplicate(postings: list[dict]) -> list[dict]:
    seen_ids: set[str] = set()
    seen_urls: set[str] = set()
    seen_fingerprints: set[str] = set()
    unique = []
    for item in postings:
        source_id = str(item.get("source_id") or "")
        url = _url(item.get("url", ""))
        fingerprint = "|".join(_norm(item.get(k, "")) for k in ("company", "title", "location"))
        if ((source_id and source_id in seen_ids)
                or (url and url in seen_urls)
                or (fingerprint != "||" and fingerprint in seen_fingerprints)):
            continue
        if source_id:
            seen_ids.add(source_id)
        if url:
            seen_urls.add(url)
        if fingerprint != "||":
            seen_fingerprints.add(fingerprint)
        unique.append(item)
    return unique
