"""Keyless public-source fetchers (stdlib HTTP only, no API keys).

Sources
-------
* GitHub Trending — public HTML pages (``https://github.com/trending``).
  Parsed with :mod:`html.parser`; no login, no token.
* Hacker News — the official Firebase API
  (``https://hacker-news.firebaseio.com/v0/``), keyless and public.
* arXiv — the official arXiv API (``http://export.arxiv.org/api/query``),
  keyless Atom feed.
* RSS / Atom — any public feed URL the user supplies (``--rss-url``).

Deliberately NOT included: X/Twitter, TikTok, Instagram and the Reddit
API, which need logins or API keys. Those platforms are only usable
here through user-supplied local exports — see :mod:`trendseeker.local`.

Every fetcher returns a list of :class:`TrendItem` and raises
:class:`FetchError` on transport or parse failure, so the CLI can
report one dead source and keep the others.
"""

from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from html.parser import HTMLParser

from .models import TrendItem

USER_AGENT = "TrendSeeker/1.0 (+https://github.com/CyberBoy50/TrendSeeker)"
DEFAULT_TIMEOUT = 15
HN_API = "https://hacker-news.firebaseio.com/v0"
ARXIV_API = "http://export.arxiv.org/api/query"
GITHUB_TRENDING = "https://github.com/trending"


class FetchError(Exception):
    """A source could not be fetched or parsed."""


def http_get(url: str, timeout: int = DEFAULT_TIMEOUT) -> bytes:
    """GET a URL with a polite User-Agent. Raises FetchError on failure."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        raise FetchError(f"GET {url} failed: {exc}") from exc


def _parse_int(text: str | None) -> int:
    if not text:
        return 0
    digits = re.sub(r"[^0-9]", "", text)
    return int(digits) if digits else 0


# ---------------------------------------------------------------------------
# GitHub Trending (public HTML)
# ---------------------------------------------------------------------------

class _TrendingParser(HTMLParser):
    """Minimal parser for github.com/trending article cards."""

    def __init__(self) -> None:
        super().__init__()
        self.repos: list[dict] = []
        self._current: dict | None = None
        self._in_article = False
        self._capture: str | None = None
        self._capture_tag: str | None = None
        self._depth = 0

    def handle_starttag(self, tag: str, attrs: list) -> None:
        attrs_d = dict(attrs)
        classes = attrs_d.get("class", "")
        if tag == "article" and "Box-row" in classes:
            self._in_article = True
            self._depth = 0
            self._current = {"name": "", "description": "", "stars": 0,
                             "stars_today": 0, "language": ""}
            return
        if not self._in_article:
            return
        self._depth += 1
        if tag == "h2":
            self._capture = "name"
            self._capture_tag = "h2"
        elif tag == "p":
            self._capture = "description"
            self._capture_tag = "p"
        elif tag == "span" and "d-inline-block" in classes and "float-sm-right" in classes:
            self._capture = "stars_today"
            self._capture_tag = "span"
        elif tag == "a" and attrs_d.get("href", "").endswith("/stargazers"):
            self._capture = "stars"
            self._capture_tag = "a"

    def handle_data(self, data: str) -> None:
        if not self._in_article or self._current is None or not self._capture:
            return
        text = data.strip()
        if not text:
            return
        if self._capture == "name":
            self._current["name"] += text.replace(" ", "").replace("\n", "")
        elif self._capture == "description":
            self._current["description"] += (" " + text).strip()
        elif self._capture == "stars":
            if any(ch.isdigit() for ch in text):
                self._current["stars"] = _parse_int(text)
        elif self._capture == "stars_today":
            if any(ch.isdigit() for ch in text):
                self._current["stars_today"] = _parse_int(text)

    def handle_endtag(self, tag: str) -> None:
        if not self._in_article:
            return
        if tag == "article":
            if self._current and self._current.get("name"):
                self.repos.append(self._current)
            self._current = None
            self._in_article = False
            self._capture = None
            self._capture_tag = None
            return
        # Only the element that opened the capture may close it: the
        # repo name lives in an <h2> whose inner <span> ("owner /")
        # must NOT end the capture, while the stargazers <a> MUST end
        # it so the forks link and "Built by" list cannot overwrite it.
        if tag == self._capture_tag:
            self._capture = None
            self._capture_tag = None
        self._depth -= 1
        if self._depth <= 0:
            self._capture = None
            self._capture_tag = None


def fetch_github_trending(language: str = "", since: str = "daily",
                          limit: int = 25) -> list[TrendItem]:
    """Fetch GitHub Trending (public page, no token)."""
    if since not in ("daily", "weekly", "monthly"):
        raise ValueError("since must be daily, weekly or monthly")
    url = GITHUB_TRENDING
    if language:
        url += "/" + urllib.parse.quote(language)
    url += "?since=" + since
    html = http_get(url).decode("utf-8", errors="replace")
    parser = _TrendingParser()
    parser.feed(html)
    items = []
    for repo in parser.repos[:limit]:
        name = repo["name"].strip()
        items.append(TrendItem(
            title=name,
            url=f"https://github.com/{name}",
            source="github",
            stars=repo["stars"],
            summary=repo["description"],
            tags=[language] if language else [],
            raw={"stars_today": repo["stars_today"], "trending_since": since},
        ))
    return items


# ---------------------------------------------------------------------------
# Hacker News (official Firebase API)
# ---------------------------------------------------------------------------

def _hn_get_json(path: str) -> object:
    payload = http_get(f"{HN_API}/{path}")
    try:
        return json.loads(payload.decode("utf-8"))
    except json.JSONDecodeError as exc:
        raise FetchError(f"Hacker News returned invalid JSON for {path}") from exc


def fetch_hackernews(kind: str = "top", limit: int = 25) -> list[TrendItem]:
    """Fetch Hacker News stories via the official keyless Firebase API."""
    endpoints = {"top": "topstories", "best": "beststories", "new": "newstories"}
    if kind not in endpoints:
        raise ValueError(f"kind must be one of {sorted(endpoints)}")
    ids = _hn_get_json(f"{endpoints[kind]}.json")
    if not isinstance(ids, list):
        raise FetchError("Hacker News returned an unexpected story list")
    items = []
    for story_id in ids[:limit]:
        story = _hn_get_json(f"item/{story_id}.json")
        if not isinstance(story, dict) or story.get("type") != "story":
            continue
        published = None
        if story.get("time"):
            published = datetime.fromtimestamp(story["time"], tz=timezone.utc)
        items.append(TrendItem(
            title=story.get("title", ""),
            url=story.get("url") or f"https://news.ycombinator.com/item?id={story_id}",
            source="hackernews",
            author=story.get("by", ""),
            published=published,
            points=int(story.get("score") or 0),
            comments=int(story.get("descendants") or 0),
            raw={"hn_id": story_id},
        ))
    return items


# ---------------------------------------------------------------------------
# arXiv (official API, Atom)
# ---------------------------------------------------------------------------

_ARXIV_NS = {"atom": "http://www.w3.org/2005/Atom",
             "arxiv": "http://arxiv.org/schemas/atom"}


def fetch_arxiv(query: str, limit: int = 25, sort_by: str = "submittedDate",
                sort_order: str = "descending") -> list[TrendItem]:
    """Search arXiv via the official keyless API."""
    params = urllib.parse.urlencode({
        "search_query": f"all:{query}",
        "start": 0,
        "max_results": limit,
        "sortBy": sort_by,
        "sortOrder": sort_order,
    })
    payload = http_get(f"{ARXIV_API}?{params}")
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise FetchError(f"arXiv returned invalid Atom XML: {exc}") from exc
    items = []
    for entry in root.findall("atom:entry", _ARXIV_NS):
        title = (entry.findtext("atom:title", "", _ARXIV_NS) or "").strip()
        title = re.sub(r"\s+", " ", title)
        summary = (entry.findtext("atom:summary", "", _ARXIV_NS) or "").strip()
        summary = re.sub(r"\s+", " ", summary)
        published_raw = entry.findtext("atom:published", "", _ARXIV_NS)
        published = None
        if published_raw:
            try:
                published = datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
            except ValueError:
                published = None
        link = ""
        for link_el in entry.findall("atom:link", _ARXIV_NS):
            if link_el.get("type") == "text/html":
                link = link_el.get("href", "")
                break
        authors = [a.findtext("atom:name", "", _ARXIV_NS)
                   for a in entry.findall("atom:author", _ARXIV_NS)]
        items.append(TrendItem(
            title=title,
            url=link,
            source="arxiv",
            author=", ".join(a for a in authors if a),
            published=published,
            summary=summary,
            tags=[c.get("term", "") for c in entry.findall("atom:category", _ARXIV_NS)],
            raw={"query": query},
        ))
    return items


# ---------------------------------------------------------------------------
# Generic RSS / Atom feeds
# ---------------------------------------------------------------------------

def _feed_text(element: ET.Element | None) -> str:
    return (element.text or "").strip() if element is not None else ""


def _parse_feed_date(text: str) -> datetime | None:
    text = (text or "").strip()
    if not text:
        return None
    for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S GMT",
                "%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%SZ",
                "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(text, fmt)
            return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
        except ValueError:
            continue
    return None


def parse_feed_xml(payload: bytes, source_name: str = "rss") -> list[TrendItem]:
    """Parse an RSS 2.0 or Atom document into TrendItems."""
    try:
        root = ET.fromstring(payload)
    except ET.ParseError as exc:
        raise FetchError(f"Feed returned invalid XML: {exc}") from exc
    items: list[TrendItem] = []
    tag = root.tag.split("}")[-1]
    if tag == "rss":
        entries = root.findall(".//item")
        for entry in entries:
            items.append(TrendItem(
                title=_feed_text(entry.find("title")),
                url=_feed_text(entry.find("link")),
                source=source_name,
                author=_feed_text(entry.find("author")) or _feed_text(entry.find("dc:creator")),
                published=_parse_feed_date(_feed_text(entry.find("pubDate"))),
                summary=_feed_text(entry.find("description")),
            ))
    elif tag == "feed":  # Atom
        ns = {"atom": "http://www.w3.org/2005/Atom"}
        for entry in root.findall("atom:entry", ns):
            link = ""
            for link_el in entry.findall("atom:link", ns):
                if link_el.get("rel") in (None, "alternate"):
                    link = link_el.get("href", "")
                    break
            items.append(TrendItem(
                title=_feed_text(entry.find("atom:title", ns)),
                url=link,
                source=source_name,
                author=_feed_text(entry.find("atom:author/atom:name", ns)),
                published=_parse_feed_date(_feed_text(entry.find("atom:published", ns))
                                           or _feed_text(entry.find("atom:updated", ns))),
                summary=_feed_text(entry.find("atom:summary", ns)),
            ))
    else:
        raise FetchError(f"Unrecognised feed format (root element <{tag}>)")
    return items


def fetch_rss(url: str, limit: int = 25, source_name: str = "rss") -> list[TrendItem]:
    """Fetch and parse a public RSS/Atom feed URL."""
    payload = http_get(url)
    return parse_feed_xml(payload, source_name=source_name)[:limit]


# ---------------------------------------------------------------------------
# Multi-source orchestration
# ---------------------------------------------------------------------------

FETCHERS = {
    "github": fetch_github_trending,
    "hackernews": fetch_hackernews,
    "arxiv": fetch_arxiv,
}


def fetch_all(query: str = "", sources: tuple[str, ...] = ("github", "hackernews"),
              rss_urls: tuple[str, ...] = (), limit_per_source: int = 25,
              polite_delay: float = 0.2) -> tuple[list[TrendItem], list[str]]:
    """Fetch every requested source; returns (items, errors).

    A failed source never aborts the run — its error is collected and
    reported so the user knows that source is missing from the report.
    """
    items: list[TrendItem] = []
    errors: list[str] = []
    for name in sources:
        try:
            if name == "github":
                items.extend(fetch_github_trending(limit=limit_per_source))
            elif name == "hackernews":
                items.extend(fetch_hackernews(limit=limit_per_source))
            elif name == "arxiv":
                if query:
                    items.extend(fetch_arxiv(query, limit=limit_per_source))
                else:
                    errors.append("arxiv: skipped (needs --query)")
            else:
                errors.append(f"{name}: unknown source")
        except (FetchError, ValueError) as exc:
            errors.append(f"{name}: {exc}")
        time.sleep(polite_delay)
    for url in rss_urls:
        try:
            items.extend(fetch_rss(url, limit=limit_per_source))
        except FetchError as exc:
            errors.append(f"rss {url}: {exc}")
        time.sleep(polite_delay)
    return items, errors
