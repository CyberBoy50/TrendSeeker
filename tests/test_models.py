"""Tests for TrendItem (models)."""

import unittest
from datetime import datetime, timezone

from trendseeker.models import TrendItem


class TestTrendItemDefaults(unittest.TestCase):
    def test_defaults_are_zero_and_empty(self):
        item = TrendItem(title="Hello")
        self.assertEqual(item.stars, 0)
        self.assertEqual(item.points, 0)
        self.assertEqual(item.comments, 0)
        self.assertEqual(item.views, 0)
        self.assertEqual(item.score, 0.0)
        self.assertEqual(item.tags, [])
        self.assertIsNone(item.published)

    def test_engagement_sums_all_signals(self):
        item = TrendItem(title="x", stars=10, points=20, comments=5, views=100)
        self.assertEqual(item.engagement(), 135)

    def test_age_days_none_without_date(self):
        self.assertIsNone(TrendItem(title="x").age_days())

    def test_age_days_uses_given_now(self):
        now = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)
        published = datetime(2026, 11, 26, 12, tzinfo=timezone.utc)
        self.assertAlmostEqual(TrendItem(title="x", published=published).age_days(now), 2.0)

    def test_age_days_never_negative(self):
        now = datetime(2026, 11, 28, tzinfo=timezone.utc)
        future = datetime(2026, 12, 5, tzinfo=timezone.utc)
        self.assertEqual(TrendItem(title="x", published=future).age_days(now), 0.0)

    def test_age_days_handles_naive_datetime(self):
        now = datetime(2026, 11, 28, 12, tzinfo=timezone.utc)
        item = TrendItem(title="x", published=datetime(2026, 11, 27, 12))
        self.assertAlmostEqual(item.age_days(now), 1.0)


class TestTrendItemSerialisation(unittest.TestCase):
    def test_to_dict_round_trip(self):
        item = TrendItem(title="T", url="https://example.com/t", source="github",
                         author="a", stars=7, points=3, comments=2, views=9,
                         summary="s", tags=["python"],
                         published=datetime(2026, 11, 27, 10, tzinfo=timezone.utc))
        restored = TrendItem.from_dict(item.to_dict())
        self.assertEqual(restored.title, "T")
        self.assertEqual(restored.url, "https://example.com/t")
        self.assertEqual(restored.stars, 7)
        self.assertEqual(restored.tags, ["python"])
        self.assertEqual(restored.published, item.published)

    def test_from_dict_parses_iso_date_with_z(self):
        item = TrendItem.from_dict({"title": "T", "published": "2026-11-27T10:00:00Z"})
        self.assertEqual(item.published,
                         datetime(2026, 11, 27, 10, tzinfo=timezone.utc))

    def test_from_dict_bad_date_becomes_none(self):
        item = TrendItem.from_dict({"title": "T", "published": "not-a-date"})
        self.assertIsNone(item.published)

    def test_from_dict_clamps_negative_numbers(self):
        item = TrendItem.from_dict({"title": "T", "stars": -5, "points": "abc"})
        self.assertEqual(item.stars, 0)
        self.assertEqual(item.points, 0)

    def test_from_dict_defaults_source_to_local(self):
        self.assertEqual(TrendItem.from_dict({"title": "T"}).source, "local")


if __name__ == "__main__":
    unittest.main()
