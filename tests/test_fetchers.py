"""Tests for the keyless fetchers — all HTTP is mocked (offline)."""

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from trendseeker import fetchers
from trendseeker.fetchers import (FetchError, fetch_arxiv, fetch_github_trending,
                                  fetch_hackernews, fetch_rss, parse_feed_xml)

FIXTURES = Path(__file__).parent / "fixtures"


def _read(name):
    return (FIXTURES / name).read_bytes()


class _FakeResponse:
    """Minimal urlopen stand-in returning fixture bytes."""

    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _fake_urlopen_factory(mapping):
    def _fake(request, timeout=None):
        url = request.full_url if hasattr(request, "full_url") else request
        for key, payload in mapping.items():
            if key in url:
                return _FakeResponse(payload)
        raise AssertionError(f"unexpected URL in test: {url}")
    return _fake


class TestGithubTrending(unittest.TestCase):
    @patch("trendseeker.fetchers.http_get")
    def test_parses_two_repos(self, mock_get):
        mock_get.return_value = _read("github_trending.html")
        items = fetch_github_trending()
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].title, "openai/codex")
        self.assertEqual(items[0].url, "https://github.com/openai/codex")
        self.assertEqual(items[0].stars, 42318)
        self.assertEqual(items[0].summary, "AI coding agent")
        self.assertEqual(items[0].source, "github")
        self.assertEqual(items[0].raw["stars_today"], 1204)
        self.assertEqual(items[1].title, "torvalds/linux")
        self.assertEqual(items[1].stars, 180000)

    @patch("trendseeker.fetchers.http_get")
    def test_limit_is_respected(self, mock_get):
        mock_get.return_value = _read("github_trending.html")
        self.assertEqual(len(fetch_github_trending(limit=1)), 1)

    @patch("trendseeker.fetchers.http_get")
    def test_language_and_since_in_url(self, mock_get):
        mock_get.return_value = b"<html></html>"
        fetch_github_trending(language="python", since="weekly")
        called_url = mock_get.call_args[0][0]
        self.assertIn("/trending/python", called_url)
        self.assertIn("since=weekly", called_url)

    def test_bad_since_rejected(self):
        with self.assertRaises(ValueError):
            fetch_github_trending(since="yearly")

    @patch("trendseeker.fetchers.http_get")
    def test_empty_page_returns_no_items(self, mock_get):
        mock_get.return_value = b"<html><body></body></html>"
        self.assertEqual(fetch_github_trending(), [])

    @patch("trendseeker.fetchers.http_get")
    def test_live_structure_forks_and_built_by_do_not_overwrite_stars(self, mock_get):
        # Regression test: on the real page the forks link and the
        # "Built by" avatar list follow the stargazers link inside the
        # same article. Stars must stay 26,610, not become the fork
        # count (2,733) or 0 ("Built by" has no digits).
        mock_get.return_value = _read("github_trending_live.html")
        items = fetch_github_trending()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].stars, 26610)
        self.assertEqual(items[0].raw["stars_today"], 1608)
        self.assertEqual(items[0].title, "elementalsouls/Claude-BugHunter")


class TestHackerNews(unittest.TestCase):
    def _mapping(self):
        return {
            "topstories": _read("hn_top.json"),
            "item/111": _read("hn_item_111.json"),
            "item/222": _read("hn_item_222.json"),
            "item/333": json.dumps({"id": 333, "type": "story", "title": "No URL story",
                                    "by": "carol", "score": 12, "descendants": 3,
                                    "time": 1795766400}).encode(),
        }

    @patch("urllib.request.urlopen")
    def test_fetches_top_stories(self, mock_urlopen):
        mock_urlopen.side_effect = _fake_urlopen_factory(self._mapping())
        items = fetch_hackernews(limit=3)
        self.assertEqual(len(items), 2)  # item 222 is a comment, skipped
        story = items[0]
        self.assertEqual(story.title, "Show HN: A tiny trend CLI")
        self.assertEqual(story.points, 245)
        self.assertEqual(story.comments, 61)
        self.assertEqual(story.author, "alice")
        self.assertEqual(story.source, "hackernews")
        self.assertIsNotNone(story.published)

    @patch("urllib.request.urlopen")
    def test_story_without_url_links_to_hn(self, mock_urlopen):
        mock_urlopen.side_effect = _fake_urlopen_factory(self._mapping())
        items = fetch_hackernews(limit=3)
        self.assertIn("news.ycombinator.com/item?id=333", items[1].url)

    def test_bad_kind_rejected(self):
        with self.assertRaises(ValueError):
            fetch_hackernews(kind="weird")

    @patch("trendseeker.fetchers.http_get")
    def test_invalid_json_raises_fetch_error(self, mock_get):
        mock_get.return_value = b"not json"
        with self.assertRaises(FetchError):
            fetch_hackernews()


class TestArxiv(unittest.TestCase):
    @patch("trendseeker.fetchers.http_get")
    def test_parses_two_papers(self, mock_get):
        mock_get.return_value = _read("arxiv.xml")
        items = fetch_arxiv("transformers")
        self.assertEqual(len(items), 2)
        first = items[0]
        self.assertEqual(first.title, "Attention Is All You Need, Revisited")
        self.assertEqual(first.url, "http://arxiv.org/abs/2611.00001v1")
        self.assertEqual(first.author, "Jane Doe, John Smith")
        self.assertEqual(first.tags, ["cs.LG"])
        self.assertEqual(first.source, "arxiv")
        self.assertIsNotNone(first.published)
        self.assertIn("transformer", first.summary)

    @patch("trendseeker.fetchers.http_get")
    def test_query_appears_in_request_url(self, mock_get):
        mock_get.return_value = _read("arxiv.xml")
        fetch_arxiv("quantum computing")
        called_url = mock_get.call_args[0][0]
        self.assertIn("export.arxiv.org", called_url)
        self.assertIn("quantum", called_url)

    @patch("trendseeker.fetchers.http_get")
    def test_invalid_xml_raises_fetch_error(self, mock_get):
        mock_get.return_value = b"<not xml"
        with self.assertRaises(FetchError):
            fetch_arxiv("x")


class TestFeeds(unittest.TestCase):
    def test_rss_parses_two_items(self):
        items = parse_feed_xml(_read("feed_rss.xml"))
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].title, "Rust 1.90 released")
        self.assertEqual(items[0].url, "https://example.com/rust-190")
        self.assertEqual(items[0].source, "rss")
        self.assertIsNotNone(items[0].published)

    def test_atom_parses_entry(self):
        items = parse_feed_xml(_read("feed_atom.xml"), source_name="blog")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].title, "Atom post one")
        self.assertEqual(items[0].author, "Carol")
        self.assertEqual(items[0].source, "blog")

    def test_unknown_root_raises_fetch_error(self):
        with self.assertRaises(FetchError):
            parse_feed_xml(b"<html><body>nope</body></html>")

    def test_invalid_xml_raises_fetch_error(self):
        with self.assertRaises(FetchError):
            parse_feed_xml(b"\x00\x01 not xml")

    @patch("trendseeker.fetchers.http_get")
    def test_fetch_rss_uses_url_and_limit(self, mock_get):
        mock_get.return_value = _read("feed_rss.xml")
        items = fetch_rss("https://example.com/feed.xml", limit=1)
        self.assertEqual(len(items), 1)
        self.assertEqual(mock_get.call_args[0][0], "https://example.com/feed.xml")


class TestFetchAll(unittest.TestCase):
    @patch("trendseeker.fetchers.fetch_github_trending",
           return_value=[])
    @patch("trendseeker.fetchers.fetch_hackernews",
           side_effect=FetchError("HN down"))
    def test_failed_source_reported_not_fatal(self, _hn, _gh):
        items, errors = fetchers.fetch_all(sources=("github", "hackernews"),
                                           polite_delay=0)
        self.assertEqual(items, [])
        self.assertTrue(any("hackernews" in e for e in errors))

    def test_arxiv_without_query_is_skipped(self):
        items, errors = fetchers.fetch_all(query="", sources=("arxiv",),
                                           polite_delay=0)
        self.assertEqual(items, [])
        self.assertTrue(any("arxiv" in e for e in errors))

    def test_unknown_source_reported(self):
        items, errors = fetchers.fetch_all(sources=("nope",), polite_delay=0)
        self.assertTrue(any("unknown source" in e for e in errors))


if __name__ == "__main__":
    unittest.main()
