# Tests

Run the full suite (offline — all HTTP is mocked, all data comes from
`fixtures/`):

```bash
python3 -m unittest discover -s tests -v
```

## Layout

| File | Covers |
| --- | --- |
| `test_models.py` | `TrendItem` defaults, age, JSON round-trip |
| `test_scoring.py` | Engagement/recency formula, ranking, tie-breaks |
| `test_dedupe.py` | URL/title normalisation, cross-source merge |
| `test_fetchers.py` | GitHub Trending, Hacker News, arXiv, RSS/Atom, `fetch_all` |
| `test_local.py` | JSON/CSV export loading, field aliases |
| `test_report.py` | Text + JSON report rendering |
| `test_cli.py` | CLI flags, offline mode, output files, error paths |

`fixtures/` holds small, hand-written samples: a GitHub Trending HTML
snippet, Hacker News JSON, an arXiv Atom feed, RSS and Atom feeds, and
JSON/CSV local exports. No live network is touched.
