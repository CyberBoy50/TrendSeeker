"""TrendSeeker — multi-source trend-research CLI.

Aggregates trend signals from public, keyless sources (GitHub Trending,
Hacker News, arXiv, RSS/Atom feeds) and from user-supplied local
JSON/CSV exports, scores every item with a transparent formula, dedupes
across sources, and emits a ranked trend report.

Inspired by the concept of mvanhorn/last30days-skill
(https://github.com/mvanhorn/last30days-skill, MIT) — an AI agent-led
research skill that scores topics by what real people engage with.
TrendSeeker is an original, independent implementation written from
that concept; no code was copied from the original project.
"""

__version__ = "1.0.0"
__author__ = "Jahanzaib Yousaf (CyberBoy50)"
__license__ = "MIT"
