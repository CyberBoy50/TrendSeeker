"""Load user-supplied local data (JSON / CSV exports).

This is how TrendSeeker covers platforms that need a login or API key
(X, TikTok, Instagram, Reddit, YouTube): the user exports their own
data from those platforms (or saves search results) and hands the file
to TrendSeeker. The tool never logs in anywhere and never scrapes a
walled garden.

Accepted shapes
---------------
JSON — a list of objects, or an object with an ``items`` / ``results`` /
``posts`` / ``data`` list. Each object maps onto TrendItem fields:

    {"title": ..., "url": ..., "source": "reddit", "author": ...,
     "published": "2026-11-20T10:00:00Z", "stars": 12, "points": 340,
     "comments": 58, "views": 1200, "summary": ..., "tags": [...]}

``title`` may also be given as ``name`` or ``text``; ``points`` as
``upvotes`` / ``likes`` / ``score``; ``comments`` as ``comment_count`` /
``num_comments``; ``views`` as ``view_count``.

CSV — a header row with the same field names (case-insensitive).
Missing columns simply default to zero / empty.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path

from .models import TrendItem

_TITLE_KEYS = ("title", "name", "text", "headline")
_URL_KEYS = ("url", "link", "permalink")
_SOURCE_KEYS = ("source", "platform")
_AUTHOR_KEYS = ("author", "username", "user")
_PUBLISHED_KEYS = ("published", "created", "date", "timestamp", "created_at")
_STARS_KEYS = ("stars", "stargazers")
_POINTS_KEYS = ("points", "upvotes", "likes", "score")
_COMMENTS_KEYS = ("comments", "comment_count", "num_comments", "replies")
_VIEWS_KEYS = ("views", "view_count")
_SUMMARY_KEYS = ("summary", "description", "body", "excerpt")


def _pick(row: dict, keys: tuple[str, ...], default=""):
    lowered = {str(k).lower(): v for k, v in row.items()}
    for key in keys:
        if key in lowered and lowered[key] not in (None, ""):
            return lowered[key]
    return default


def _pick_int(row: dict, keys: tuple[str, ...]) -> int:
    value = _pick(row, keys, 0)
    try:
        return max(0, int(float(value)))
    except (TypeError, ValueError):
        return 0


def row_to_item(row: dict) -> TrendItem:
    """Convert one flexible export row (JSON object / CSV row) to a TrendItem."""
    tags = _pick(row, ("tags", "categories"), "")
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.replace(";", ",").split(",") if t.strip()]
    elif isinstance(tags, list):
        tags = [str(t) for t in tags]
    else:
        tags = []
    item = TrendItem.from_dict({
        "title": str(_pick(row, _TITLE_KEYS)),
        "url": str(_pick(row, _URL_KEYS)),
        "source": str(_pick(row, _SOURCE_KEYS, "local")) or "local",
        "author": str(_pick(row, _AUTHOR_KEYS)),
        "published": _pick(row, _PUBLISHED_KEYS, ""),
        "stars": _pick_int(row, _STARS_KEYS),
        "points": _pick_int(row, _POINTS_KEYS),
        "comments": _pick_int(row, _COMMENTS_KEYS),
        "views": _pick_int(row, _VIEWS_KEYS),
        "summary": str(_pick(row, _SUMMARY_KEYS)),
        "tags": tags,
        "raw": {"imported_from": "local"},
    })
    return item


def load_json(path: str | Path) -> list[TrendItem]:
    """Load a JSON export file into TrendItems."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        for key in ("items", "results", "posts", "data", "entries"):
            if isinstance(data.get(key), list):
                data = data[key]
                break
        else:
            raise ValueError(f"{path}: expected a list or an object with an items list")
    if not isinstance(data, list):
        raise ValueError(f"{path}: expected a JSON list of items")
    items = []
    for row in data:
        if not isinstance(row, dict):
            continue
        item = row_to_item(row)
        if item.title:
            items.append(item)
    return items


def load_csv(path: str | Path) -> list[TrendItem]:
    """Load a CSV export file into TrendItems."""
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path}: CSV file has no header row")
        items = []
        for row in reader:
            item = row_to_item({k: v for k, v in row.items() if k is not None})
            if item.title:
                items.append(item)
    return items


def load_local(path: str | Path) -> list[TrendItem]:
    """Load a local export, dispatching on file extension (.json / .csv)."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Local file not found: {path}")
    suffix = path.suffix.lower()
    if suffix == ".json":
        return load_json(path)
    if suffix == ".csv":
        return load_csv(path)
    raise ValueError(f"{path}: unsupported file type '{suffix}' (use .json or .csv)")
