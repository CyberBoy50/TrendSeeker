"""Cross-source dedupe.

The same story often appears on several sources (a GitHub repo linked
from Hacker News, an arXiv paper quoted in an RSS feed). Dedupe keeps
the highest-scoring copy and records which sources also carried it,
so the report can show an item's reach without double-counting it.
"""

from __future__ import annotations

import re
from urllib.parse import parse_qsl, urlparse, urlunparse

from .models import TrendItem

_TRACKING_PARAMS = {
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "utm_id", "fbclid", "gclid", "mc_cid", "mc_eid", "ref", "source",
}


def normalize_url(url: str) -> str:
    """Canonical form of a URL for comparison.

    Lowercases scheme/host, drops ``www.``, strips tracking query
    parameters, and removes trailing slashes and fragments.
    """
    url = (url or "").strip()
    if not url:
        return ""
    if "://" not in url:
        url = "https://" + url
    parsed = urlparse(url)
    host = parsed.netloc.lower()
    if host.startswith("www."):
        host = host[4:]
    query = "&".join(
        f"{k}={v}" for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in _TRACKING_PARAMS
    )
    path = parsed.path.rstrip("/") or "/"
    return urlunparse((parsed.scheme.lower(), host, path, "", query, ""))


def normalize_title(title: str) -> str:
    """Lowercased, punctuation-free title used as a fallback dedupe key."""
    text = (title or "").lower()
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def dedupe_key(item: TrendItem) -> str:
    """Primary key: normalised URL when present, else normalised title."""
    url = normalize_url(item.url)
    if url:
        return "url:" + url
    return "title:" + normalize_title(item.title)


def dedupe(items: list[TrendItem]) -> list[TrendItem]:
    """Merge duplicates, keeping the highest-scoring copy of each item.

    The kept item's ``raw`` gains ``duplicate_sources`` (the other
    sources that carried it) and ``duplicate_count``. Items are assumed
    to be already scored; unscored items are treated as score 0.
    """
    best: dict[str, TrendItem] = {}
    for item in items:
        key = dedupe_key(item)
        existing = best.get(key)
        if existing is None:
            best[key] = item
            continue
        if item.score > existing.score:
            winner, loser = item, existing
        else:
            winner, loser = existing, item
        merged = set(winner.raw.get("duplicate_sources") or [])
        merged.update(loser.raw.get("duplicate_sources") or [])
        if loser.source and loser.source != winner.source:
            merged.add(loser.source)
        winner.raw["duplicate_sources"] = sorted(merged)
        winner.raw["duplicate_count"] = len(merged) + 1
        best[key] = winner
    return list(best.values())


def merge_sources(*groups: list[TrendItem]) -> list[TrendItem]:
    """Flatten several source lists and dedupe them in one step."""
    combined: list[TrendItem] = []
    for group in groups:
        combined.extend(group)
    return dedupe(combined)
