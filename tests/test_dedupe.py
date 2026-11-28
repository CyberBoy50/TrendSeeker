"""Tests for cross-source dedupe."""

import unittest

from trendseeker.dedupe import (dedupe, dedupe_key, merge_sources,
                                normalize_title, normalize_url)
from trendseeker.models import TrendItem


class TestNormalizeUrl(unittest.TestCase):
    def test_strips_www_and_trailing_slash(self):
        self.assertEqual(normalize_url("https://www.example.com/path/"),
                         "https://example.com/path")

    def test_lowercases_scheme_and_host(self):
        self.assertEqual(normalize_url("HTTPS://EXAMPLE.COM/Path"),
                         "https://example.com/Path")

    def test_strips_tracking_params_but_keeps_real_ones(self):
        url = "https://example.com/p?utm_source=x&id=42&fbclid=zzz"
        self.assertEqual(normalize_url(url), "https://example.com/p?id=42")

    def test_strips_fragment(self):
        self.assertEqual(normalize_url("https://example.com/p#section"),
                         "https://example.com/p")

    def test_empty_stays_empty(self):
        self.assertEqual(normalize_url(""), "")

    def test_adds_scheme_when_missing(self):
        self.assertEqual(normalize_url("example.com/a"), "https://example.com/a")


class TestNormalizeTitle(unittest.TestCase):
    def test_lowercases_and_removes_punctuation(self):
        self.assertEqual(normalize_title("Hello, World!  The Best."),
                         "hello world the best")

    def test_collapses_whitespace(self):
        self.assertEqual(normalize_title("  too   much   space "),
                         "too much space")


class TestDedupe(unittest.TestCase):
    def _item(self, title, url="", source="github", score=0.0):
        item = TrendItem(title=title, url=url, source=source)
        item.score = score
        return item

    def test_same_url_dedupes(self):
        items = [self._item("Repo A", "https://github.com/a/b", "github", 10),
                 self._item("Repo A on HN", "https://github.com/a/b?utm_source=x",
                            "hackernews", 20)]
        result = dedupe(items)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].source, "hackernews")  # higher score wins

    def test_winner_records_duplicate_sources(self):
        items = [self._item("A", "https://example.com/a", "github", 10),
                 self._item("A", "https://example.com/a", "hackernews", 20),
                 self._item("A", "https://example.com/a", "rss", 5)]
        result = dedupe(items)
        self.assertEqual(result[0].raw["duplicate_sources"], ["github", "rss"])
        self.assertEqual(result[0].raw["duplicate_count"], 3)

    def test_same_title_without_url_dedupes(self):
        items = [self._item("Same Title!", source="rss", score=5),
                 self._item("same title", source="local", score=9)]
        self.assertEqual(len(dedupe(items)), 1)

    def test_different_urls_do_not_dedupe(self):
        items = [self._item("A", "https://example.com/a", score=5),
                 self._item("B", "https://example.com/b", score=5)]
        self.assertEqual(len(dedupe(items)), 2)

    def test_same_url_same_source_still_dedupes(self):
        items = [self._item("A", "https://example.com/a", "github", 5),
                 self._item("A copy", "https://example.com/a", "github", 6)]
        self.assertEqual(len(dedupe(items)), 1)

    def test_empty_input_returns_empty(self):
        self.assertEqual(dedupe([]), [])

    def test_dedupe_key_prefers_url_over_title(self):
        item = TrendItem(title="Whatever", url="https://example.com/x")
        self.assertTrue(dedupe_key(item).startswith("url:"))
        self.assertTrue(dedupe_key(TrendItem(title="Whatever")).startswith("title:"))

    def test_merge_sources_flattens_and_dedupes(self):
        group_a = [self._item("A", "https://example.com/a", "github", 5)]
        group_b = [self._item("A", "https://example.com/a", "hackernews", 8),
                   self._item("B", "https://example.com/b", "hackernews", 3)]
        result = merge_sources(group_a, group_b)
        self.assertEqual(len(result), 2)


if __name__ == "__main__":
    unittest.main()
