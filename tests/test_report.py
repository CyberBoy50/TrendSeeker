"""Tests for report rendering (text + JSON)."""

import json
import unittest
from datetime import datetime, timezone

from trendseeker.models import TrendItem
from trendseeker.report import render_json, render_text
from trendseeker.scoring import score_item

NOW = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)


def _item(title, **kwargs):
    item = TrendItem(title=title, url="https://example.com/" + title.lower().replace(" ", "-"),
                     source="github", stars=kwargs.pop("stars", 0), **kwargs)
    item.published = NOW
    return score_item(item, now=NOW)


class TestRenderText(unittest.TestCase):
    def test_contains_rank_score_title_and_url(self):
        out = render_text([_item("Cool Repo", stars=100)], query="test")
        self.assertIn("1. [", out)
        self.assertIn("Cool Repo", out)
        self.assertIn("https://example.com/cool-repo", out)
        self.assertIn("Query: test", out)

    def test_shows_engagement_and_breakdown(self):
        out = render_text([_item("Repo", stars=100)])
        self.assertIn("100 stars", out)
        self.assertIn("engagement", out)
        self.assertIn("recency", out)

    def test_shows_duplicate_sources(self):
        item = _item("Repo", stars=10)
        item.raw["duplicate_sources"] = ["hackernews"]
        self.assertIn("also seen on: hackernews", render_text([item]))

    def test_truncates_long_summary(self):
        item = _item("Repo", stars=1, summary="x" * 500)
        out = render_text([item])
        self.assertIn("...", out)
        self.assertLess(len(out), 5000)

    def test_empty_report_is_honest(self):
        out = render_text([], query="nothing")
        self.assertIn("No items found", out)

    def test_warnings_are_shown(self):
        out = render_text([], errors=["hackernews: HN down"])
        self.assertIn("hackernews: HN down", out)

    def test_shows_formula(self):
        self.assertIn("log10", render_text([_item("Repo")]))


class TestRenderJson(unittest.TestCase):
    def test_valid_json_with_metadata(self):
        out = render_json([_item("Repo", stars=10)], query="q",
                          sources=["github"], window_days=30)
        data = json.loads(out)
        self.assertEqual(data["tool"], "TrendSeeker")
        self.assertEqual(data["query"], "q")
        self.assertEqual(data["sources"], ["github"])
        self.assertEqual(data["item_count"], 1)
        self.assertEqual(data["items"][0]["title"], "Repo")
        self.assertIn("scoring_formula", data)

    def test_items_include_score_breakdown(self):
        out = render_json([_item("Repo", stars=10)])
        item = json.loads(out)["items"][0]
        self.assertIn("score", item)
        self.assertIn("score_breakdown", item)
        self.assertGreater(item["score"], 0)

    def test_empty_items_list(self):
        data = json.loads(render_json([]))
        self.assertEqual(data["item_count"], 0)
        self.assertEqual(data["items"], [])


if __name__ == "__main__":
    unittest.main()
