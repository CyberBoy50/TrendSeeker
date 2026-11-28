"""Ranked trend report rendering (human-readable text + JSON)."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from .models import TrendItem


def _engagement_line(item: TrendItem) -> str:
    parts = []
    if item.stars:
        parts.append(f"{item.stars:,} stars")
    if item.points:
        parts.append(f"{item.points:,} points")
    if item.comments:
        parts.append(f"{item.comments:,} comments")
    if item.views:
        parts.append(f"{item.views:,} views")
    return ", ".join(parts)


def render_text(items: list[TrendItem], query: str = "",
                sources: list[str] | None = None,
                errors: list[str] | None = None,
                window_days: int = 30) -> str:
    """Human-readable ranked report."""
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "TrendSeeker — ranked trend report",
        f"Generated: {now}",
    ]
    if query:
        lines.append(f"Query: {query}")
    if sources:
        lines.append(f"Sources: {', '.join(sources)}")
    lines.append(f"Scoring window: last {window_days} days")
    lines.append(f"Items: {len(items)}")
    lines.append("")
    lines.append("Score = 10*log10(1+stars) + 10*log10(1+points)"
                 " + 5*log10(1+comments) + 2*log10(1+views) + recency")
    lines.append("Recency: 20 points today, decaying linearly to 0 at the window edge.")
    lines.append("")
    if errors:
        lines.append("Source warnings:")
        for error in errors:
            lines.append(f"  ! {error}")
        lines.append("")
    if not items:
        lines.append("No items found. Try a different query or check the sources.")
        return "\n".join(lines)
    for rank, item in enumerate(items, start=1):
        lines.append(f"{rank}. [{item.score:.2f}] {item.title}")
        lines.append(f"   source: {item.source}"
                     + (f"  |  {item.author}" if item.author else ""))
        if item.url:
            lines.append(f"   {item.url}")
        engagement = _engagement_line(item)
        if engagement:
            lines.append(f"   engagement: {engagement}")
        if item.published:
            lines.append(f"   published: {item.published.strftime('%Y-%m-%d %H:%M UTC')}")
        breakdown = item.score_breakdown
        if breakdown:
            lines.append(f"   score: engagement {breakdown.get('engagement')}"
                         f" + recency {breakdown.get('recency')}")
        dupes = item.raw.get("duplicate_sources")
        if dupes:
            lines.append(f"   also seen on: {', '.join(dupes)}")
        if item.summary:
            summary = item.summary.strip().replace("\n", " ")
            if len(summary) > 200:
                summary = summary[:197] + "..."
            lines.append(f"   {summary}")
        lines.append("")
    return "\n".join(lines)


def render_json(items: list[TrendItem], query: str = "",
                sources: list[str] | None = None,
                errors: list[str] | None = None,
                window_days: int = 30) -> str:
    """Machine-readable ranked report (JSON)."""
    report = {
        "tool": "TrendSeeker",
        "version": "1.0.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "query": query,
        "sources": sources or [],
        "window_days": window_days,
        "item_count": len(items),
        "errors": errors or [],
        "scoring_formula": (
            "10*log10(1+stars) + 10*log10(1+points) + 5*log10(1+comments)"
            " + 2*log10(1+views) + recency(20 today -> 0 at window edge)"
        ),
        "items": [item.to_dict() for item in items],
    }
    return json.dumps(report, indent=2, ensure_ascii=False)
