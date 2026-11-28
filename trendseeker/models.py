"""Data model for TrendSeeker.

A TrendItem is one signal from one source: a repo, a Hacker News story,
an arXiv paper, an RSS entry, or a row from a user-supplied export.
All engagement numbers are optional — an item with no engagement data
still scores on recency alone.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class TrendItem:
    """One trend signal from one source."""

    title: str
    url: str = ""
    source: str = ""          # e.g. "github", "hackernews", "arxiv", "rss", "local"
    author: str = ""
    published: datetime | None = None
    stars: int = 0            # GitHub stars (or equivalent "favourite" count)
    points: int = 0           # Hacker News points / upvotes
    comments: int = 0         # comment count
    views: int = 0            # view count, when a source reports it
    summary: str = ""
    tags: list[str] = field(default_factory=list)
    raw: dict = field(default_factory=dict)  # source payload, for traceability
    score: float = 0.0        # filled in by scoring.score_item()
    score_breakdown: dict = field(default_factory=dict)

    def engagement(self) -> int:
        """Total raw engagement across every signal this item carries."""
        return self.stars + self.points + self.comments + self.views

    def age_days(self, now: datetime | None = None) -> float | None:
        """Age in days, or None when no publication date is known."""
        if self.published is None:
            return None
        now = now or datetime.now(timezone.utc)
        published = self.published
        if published.tzinfo is None:
            published = published.replace(tzinfo=timezone.utc)
        return max(0.0, (now - published).total_seconds() / 86400.0)

    def to_dict(self) -> dict:
        """JSON-serialisable representation, including the score breakdown."""
        return {
            "title": self.title,
            "url": self.url,
            "source": self.source,
            "author": self.author,
            "published": self.published.isoformat() if self.published else None,
            "stars": self.stars,
            "points": self.points,
            "comments": self.comments,
            "views": self.views,
            "summary": self.summary,
            "tags": list(self.tags),
            "score": round(self.score, 2),
            "score_breakdown": self.score_breakdown,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TrendItem":
        """Rebuild an item from :meth:`to_dict` output (or a user export)."""
        published = data.get("published")
        if isinstance(published, str) and published:
            try:
                published = datetime.fromisoformat(published.replace("Z", "+00:00"))
            except ValueError:
                published = None
        elif not isinstance(published, datetime):
            published = None
        return cls(
            title=str(data.get("title", "")),
            url=str(data.get("url", "")),
            source=str(data.get("source", "local")),
            author=str(data.get("author", "")),
            published=published,
            stars=_as_int(data.get("stars")),
            points=_as_int(data.get("points")),
            comments=_as_int(data.get("comments")),
            views=_as_int(data.get("views")),
            summary=str(data.get("summary", "")),
            tags=list(data.get("tags") or []),
            raw=dict(data.get("raw") or {}),
            score=float(data.get("score") or 0.0),
            score_breakdown=dict(data.get("score_breakdown") or {}),
        )


def _as_int(value) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return 0
