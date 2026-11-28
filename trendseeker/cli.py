"""TrendSeeker command-line interface.

Examples
--------
    trendseeker --query "AI agents" --sources github,hackernews,arxiv
    trendseeker --sources github --limit 10 --format json --out report.json
    trendseeker --local saved-posts.json --local exports.csv --offline
    trendseeker --rss-url https://example.com/feed.xml --query rust
    trendseeker --list-sources
"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .dedupe import dedupe
from .fetchers import FETCHERS, fetch_all
from .local import load_local
from .report import render_json, render_text
from .scoring import rank

ALL_SOURCES = ["github", "hackernews", "arxiv", "rss", "local"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trendseeker",
        description="Multi-source trend research: aggregate keyless public "
                    "sources and local exports, score by real engagement, "
                    "and print a ranked trend report.",
    )
    parser.add_argument("--version", action="version",
                        version=f"TrendSeeker {__version__}")
    parser.add_argument("--query", "-q", default="",
                        help="Topic to research (used by arXiv; "
                             "GitHub Trending and Hacker News are topic-agnostic).")
    parser.add_argument("--sources", default="github,hackernews",
                        help="Comma-separated sources: github,hackernews,arxiv,rss,local "
                             "(default: github,hackernews).")
    parser.add_argument("--rss-url", action="append", default=[],
                        help="Public RSS/Atom feed URL (repeatable).")
    parser.add_argument("--local", action="append", default=[], dest="local_files",
                        help="Local JSON or CSV export file (repeatable).")
    parser.add_argument("--offline", action="store_true",
                        help="Skip all network sources; use --local files only.")
    parser.add_argument("--days", type=int, default=30,
                        help="Recency window in days (default: 30).")
    parser.add_argument("--limit", type=int, default=20,
                        help="Maximum items in the report (default: 20).")
    parser.add_argument("--per-source", type=int, default=25,
                        help="Maximum items fetched per source (default: 25).")
    parser.add_argument("--format", choices=["text", "json"], default="text",
                        help="Report format (default: text).")
    parser.add_argument("--out", "-o", default="",
                        help="Write the report to this file instead of stdout.")
    parser.add_argument("--list-sources", action="store_true",
                        help="List the available sources and exit.")
    return parser


def list_sources_text() -> str:
    lines = ["TrendSeeker sources", ""]
    lines.append("Keyless public sources (fetched live, no API key):")
    lines.append("  github      GitHub Trending — public page, no token")
    lines.append("  hackernews  Hacker News — official Firebase API")
    lines.append("  arxiv       arXiv — official API (needs --query)")
    lines.append("  rss         Any public RSS/Atom feed (--rss-url ...)")
    lines.append("")
    lines.append("Local sources (offline, user-supplied exports):")
    lines.append("  local       JSON / CSV exports (--local file.json)")
    lines.append("")
    lines.append("NOT scraped (need login / API key): X, TikTok, Instagram,")
    lines.append("Reddit API, YouTube API. Use --local exports for those.")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.list_sources:
        print(list_sources_text())
        return 0
    if args.days <= 0:
        parser.error("--days must be a positive number")
    if args.limit <= 0:
        parser.error("--limit must be a positive number")

    sources = [s.strip().lower() for s in args.sources.split(",") if s.strip()]
    unknown = [s for s in sources if s not in ALL_SOURCES]
    if unknown:
        parser.error(f"unknown source(s): {', '.join(unknown)} "
                     f"(choose from {', '.join(ALL_SOURCES)})")

    items: list = []
    errors: list[str] = []
    used_sources: list[str] = []

    local_files = list(args.local_files)
    if "local" in sources and not local_files:
        errors.append("local: no --local file given")
    for path in local_files:
        try:
            items.extend(load_local(path))
            if "local" not in used_sources:
                used_sources.append("local")
        except (FileNotFoundError, ValueError, OSError) as exc:
            errors.append(f"local {path}: {exc}")

    if not args.offline:
        remote = [s for s in sources if s in FETCHERS]
        if "rss" in sources and args.rss_url:
            remote.append("rss")
        if remote:
            fetched, fetch_errors = fetch_all(
                query=args.query,
                sources=tuple(s for s in remote if s in FETCHERS),
                rss_urls=tuple(args.rss_url),
                limit_per_source=args.per_source,
            )
            items.extend(fetched)
            errors.extend(fetch_errors)
            used_sources.extend(s for s in remote if s not in used_sources)
            if args.rss_url and "rss" not in used_sources:
                used_sources.append("rss")
    elif "rss" in sources and args.rss_url:
        errors.append("rss: skipped (--offline)")

    ranked = rank(dedupe(items), window_days=args.days, limit=args.limit)

    if args.format == "json":
        output = render_json(ranked, query=args.query, sources=used_sources,
                             errors=errors, window_days=args.days)
    else:
        output = render_text(ranked, query=args.query, sources=used_sources,
                             errors=errors, window_days=args.days)

    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(output + "\n")
        print(f"Report written to {args.out} ({len(ranked)} items)")
    else:
        print(output)
    return 0


if __name__ == "__main__":
    sys.exit(main())
