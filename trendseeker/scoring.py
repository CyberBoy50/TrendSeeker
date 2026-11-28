"""Transparent trend scoring.

The formula is deliberately simple and fully documented so anyone can
audit why an item ranked where it did. Every scored item carries its
``score_breakdown`` so the report can show the working.

Formula
-------
score = engagement_score + recency_score

engagement_score =
      10 * log10(1 + stars)
    + 10 * log10(1 + points)
    +  5 * log10(1 + comments)
    +  2 * log10(1 + views)

Log scaling is used so a single viral item cannot drown out everything
else: 10 stars and 10,000 stars differ, but not by a factor of 1,000.

recency_score = 20 * max(0, 1 - age_days / window_days)

An item published today gets the full 20 recency points; an item older
than the window (default 30 days) gets 0. Items with no known date get
a neutral 5 points rather than being punished for missing metadata.

Weights are constants on purpose — no hidden per-source boost. A GitHub
repo and a Hacker News story compete on the same numbers.
"""

from __future__ import annotations

import math
from datetime import datetime

from .models import TrendItem

DEFAULT_WINDOW_DAYS = 30
MAX_RECENCY = 20.0
UNKNOWN_DATE_RECENCY = 5.0

STAR_WEIGHT = 10.0
POINT_WEIGHT = 10.0
COMMENT_WEIGHT = 5.0
VIEW_WEIGHT = 2.0


def engagement_score(item: TrendItem) -> float:
    """Log-scaled engagement component of the score."""
    return (
        STAR_WEIGHT * math.log10(1 + max(0, item.stars))
        + POINT_WEIGHT * math.log10(1 + max(0, item.points))
        + COMMENT_WEIGHT * math.log10(1 + max(0, item.comments))
        + VIEW_WEIGHT * math.log10(1 + max(0, item.views))
    )


def recency_score(item: TrendItem, window_days: int = DEFAULT_WINDOW_DAYS,
                  now: datetime | None = None) -> float:
    """Recency component: 20 for today, decaying linearly to 0 at the window edge."""
    age = item.age_days(now)
    if age is None:
        return UNKNOWN_DATE_RECENCY
    if age >= window_days:
        return 0.0
    return MAX_RECENCY * (1.0 - age / window_days)


def score_item(item: TrendItem, window_days: int = DEFAULT_WINDOW_DAYS,
               now: datetime | None = None) -> TrendItem:
    """Score one item in place and return it (also fills score_breakdown)."""
    eng = engagement_score(item)
    rec = recency_score(item, window_days=window_days, now=now)
    item.score = round(eng + rec, 2)
    item.score_breakdown = {
        "engagement": round(eng, 2),
        "recency": round(rec, 2),
        "window_days": window_days,
        "formula": (
            "10*log10(1+stars) + 10*log10(1+points) + 5*log10(1+comments)"
            " + 2*log10(1+views) + recency"
        ),
    }
    return item


def rank(items: list[TrendItem], window_days: int = DEFAULT_WINDOW_DAYS,
         now: datetime | None = None, limit: int | None = None) -> list[TrendItem]:
    """Score every item and return them ranked best-first.

    Ties break on raw engagement, then on newest first, then on title,
    so the order is fully deterministic.
    """
    scored = [score_item(item, window_days=window_days, now=now) for item in items]
    scored.sort(key=lambda it: (-it.score, -it.engagement(),
                                -(it.published.timestamp() if it.published else 0.0),
                                it.title.lower()))
    return scored if limit is None else scored[:limit]
