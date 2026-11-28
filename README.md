# TrendSeeker

A multi-source trend-research CLI. It aggregates trend signals from public,
keyless sources and from your own saved exports, scores every item by what
real people actually engage with, dedupes across sources, and prints a
ranked trend report — as readable text or JSON.

Python 3.9+, standard library only. No paid APIs, no API keys, no accounts.

## Credit

TrendSeeker is inspired by the **concept** of
[`mvanhorn/last30days-skill`](https://github.com/mvanhorn/last30days-skill)
(MIT License, Copyright © 2026 Matt Van Horn) — an AI agent-led research
skill that searches Reddit, X, YouTube, Hacker News, TikTok, Instagram,
Polymarket, GitHub, arXiv, LinkedIn and more in parallel and scores
everything by what real people actually engage with. TrendSeeker is an
original, independent implementation written from that concept; **no code
was copied from the original project**.

## What it does

1. **Fetches** keyless public sources — GitHub Trending pages, Hacker News
   (official Firebase API), arXiv (official API), and any public RSS/Atom
   feed you point it at.
2. **Loads local data** — JSON/CSV exports you supply (saved posts, search
   results), so it works fully offline and covers platforms that need a
   login (see below).
3. **Scores** each item with a transparent formula (see Scoring).
4. **Dedupes** across sources — the same repo linked from Hacker News
   counts once, and the report notes it was also seen elsewhere.
5. **Reports** a ranked list, human-readable or JSON.

## Honest limits

TrendSeeker does **not** scrape X/Twitter, TikTok, Instagram, or the
Reddit/YouTube APIs. Those platforms need a login or an API key, and
scraping them would violate their terms. To include them, export your own
data from the platform (saved posts, search results, bookmarks) and pass
the file with `--local`. GitHub Trending is read from its public page
with a polite User-Agent; Hacker News and arXiv use their official
keyless public APIs; RSS feeds are fetched as published.

## Install

```bash
git clone https://github.com/CyberBoy50/TrendSeeker.git
cd TrendSeeker
pip install -e .
# or run without installing:
python3 -m trendseeker --help
```

Requires Python 3.9 or newer. No third-party dependencies.

## Usage

```bash
# Trending GitHub repos + top Hacker News stories, ranked
trendseeker

# Research a topic on arXiv + Hacker News + GitHub Trending
trendseeker --query "AI agents" --sources github,hackernews,arxiv

# Add a public RSS feed
trendseeker --query rust --rss-url https://blog.rust-lang.org/feed.xml

# Work offline on your own exports (e.g. saved X / Reddit / TikTok posts)
trendseeker --local saved-posts.json --local exports.csv --offline

# JSON report to a file, top 10 only
trendseeker --query "LLM" --format json --limit 10 --out report.json

# See every source and what it needs
trendseeker --list-sources
```

### Options

| Flag | Default | Meaning |
| --- | --- | --- |
| `--query`, `-q` | — | Topic (used by arXiv; GitHub Trending & HN are topic-agnostic) |
| `--sources` | `github,hackernews` | `github,hackernews,arxiv,rss,local` |
| `--rss-url` | — | Public RSS/Atom feed URL (repeatable) |
| `--local` | — | Local JSON/CSV export file (repeatable) |
| `--offline` | off | Skip all network sources |
| `--days` | `30` | Recency window in days |
| `--limit` | `20` | Max items in the report |
| `--per-source` | `25` | Max items fetched per source |
| `--format` | `text` | `text` or `json` |
| `--out`, `-o` | — | Write report to file instead of stdout |
| `--list-sources` | — | List sources and exit |

## Local export format

**JSON** — a list of objects (or an object with an `items`/`results`/
`posts`/`data` list). **CSV** — a header row with the same field names.

```json
[
  {
    "title": "Why agents fail at long tasks",
    "url": "https://x.com/example/status/123",
    "source": "x",
    "author": "example",
    "published": "2026-11-27T10:00:00Z",
    "points": 1240,
    "comments": 87,
    "views": 54000,
    "summary": "Short note about the post."
  }
]
```

Accepted field aliases: `title`/`name`/`text`, `url`/`link`,
`points`/`upvotes`/`likes`/`score`, `comments`/`num_comments`,
`views`/`view_count`, `stars`/`stargazers`, `published`/`created`/
`date`. Missing fields default to zero/empty — an item with no
engagement data still scores on recency alone.

## Scoring

Fully transparent — every item in the JSON report carries its
`score_breakdown`, and the text report shows the two components.

```
score = engagement + recency

engagement = 10*log10(1+stars) + 10*log10(1+points)
           +  5*log10(1+comments) + 2*log10(1+views)
recency    = 20 * (1 - age_days / window_days)   # 20 today, 0 at window edge
```

Log scaling keeps one viral item from drowning out the rest. Items with
no known date get a neutral 5 recency points. There is no hidden
per-source boost — a GitHub repo and a Hacker News story compete on the
same numbers.

## Dedupe

Items are matched by normalised URL (scheme/host lowercased, `www.`
dropped, tracking parameters stripped, trailing slash removed) or, when
there is no URL, by normalised title. The highest-scoring copy wins;
the report lists the other sources that carried it
(`duplicate_sources`).

## Example output

```
TrendSeeker — ranked trend report
Generated: 2026-11-28 10:45 UTC
Query: AI agents
Sources: github, hackernews, arxiv
Scoring window: last 30 days
Items: 3

1. [58.42] openai/codex — AI coding agent
   source: github
   https://github.com/openai/codex
   engagement: 42,318 stars
   score: engagement 46.27 + recency 12.15
   also seen on: hackernews
```

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The suite uses local fixtures and mocked HTTP only — it runs fully
offline. See `tests/README.md` for the layout.

## License

MIT — see [LICENSE](LICENSE). Copyright © 2026 Jahanzaib Yousaf
(CyberBoy50).
