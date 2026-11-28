"""Tests for the transparent scoring formula."""

import math
import unittest
from datetime import datetime, timezone

from trendseeker.models import TrendItem
from trendseeker.scoring import (engagement_score, rank, recency_score,
                                 score_item)

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def _item(**kwargs):
    kwargs.setdefault("published", NOW)
    return TrendItem(title=kwargs.pop("title", "T"), **kwargs)


class TestEngagementScore(unittest.TestCase):
    def test_zero_engagement_is_zero(self):
        self.assertEqual(engagement_score(TrendItem(title="x")), 0.0)

    def test_stars_use_log10_scaling(self):
        item = TrendItem(title="x", stars=99)
        self.assertAlmostEqual(engagement_score(item), 10 * math.log10(100))

    def test_each_signal_adds(self):
        item = TrendItem(title="x", stars=9, points=9, comments=9, views=9)
        expected = 10 * 1 + 10 * 1 + 5 * 1 + 2 * 1
        self.assertAlmostEqual(engagement_score(item), expected)

    def test_log_scaling_beats_linear(self):
        small = engagement_score(TrendItem(title="a", stars=9))
        huge = engagement_score(TrendItem(title="b", stars=9999))
        self.assertLess(huge, small * 5)  # 1000x stars, <5x score

    def test_negative_values_treated_as_zero(self):
        self.assertEqual(engagement_score(TrendItem(title="x", stars=-10)), 0.0)


class TestRecencyScore(unittest.TestCase):
    def test_today_gets_full_marks(self):
        self.assertAlmostEqual(recency_score(_item(), now=NOW), 20.0)

    def test_half_window_gets_half_marks(self):
        old = TrendItem(title="x",
                        published=datetime(2026, 11, 13, 12, tzinfo=timezone.utc))
        self.assertAlmostEqual(recency_score(old, window_days=30, now=NOW), 10.0)

    def test_at_window_edge_is_zero(self):
        old = TrendItem(title="x",
                        published=datetime(2026, 10, 29, 12, tzinfo=timezone.utc))
        self.assertEqual(recency_score(old, window_days=30, now=NOW), 0.0)

    def test_beyond_window_is_zero(self):
        old = TrendItem(title="x",
                        published=datetime(2026, 1, 1, tzinfo=timezone.utc))
        self.assertEqual(recency_score(old, window_days=30, now=NOW), 0.0)

    def test_unknown_date_gets_neutral_five(self):
        self.assertEqual(recency_score(TrendItem(title="x"), now=NOW), 5.0)

    def test_smaller_window_decays_faster(self):
        old = TrendItem(title="x",
                        published=datetime(2026, 11, 23, 12, tzinfo=timezone.utc))
        self.assertLess(recency_score(old, window_days=7, now=NOW),
                        recency_score(old, window_days=30, now=NOW))


class TestScoreAndRank(unittest.TestCase):
    def test_score_item_fills_breakdown(self):
        item = score_item(_item(stars=99), now=NOW)
        self.assertIn("engagement", item.score_breakdown)
        self.assertIn("recency", item.score_breakdown)
        self.assertIn("formula", item.score_breakdown)
        self.assertAlmostEqual(item.score, 20.0 + 10 * math.log10(100))

    def test_rank_orders_best_first(self):
        items = [_item(title="low"), _item(title="high", stars=9999),
                 _item(title="mid", stars=99)]
        ranked = rank(items, now=NOW)
        self.assertEqual([i.title for i in ranked], ["high", "mid", "low"])

    def test_rank_respects_limit(self):
        items = [_item(title=f"item{i}", stars=i) for i in range(10)]
        self.assertEqual(len(rank(items, now=NOW, limit=3)), 3)

    def test_rank_tie_breaks_on_engagement_then_newest(self):
        older = TrendItem(title="older", stars=0,
                          published=datetime(2026, 11, 20, tzinfo=timezone.utc))
        newer = TrendItem(title="newer", stars=0,
                          published=datetime(2026, 11, 28, tzinfo=timezone.utc))
        # Same raw engagement (0) and same window recency is NOT equal:
        # newer wins on recency anyway. Force a true tie via unknown dates.
        tie_a = TrendItem(title="b-title")
        tie_b = TrendItem(title="a-title")
        ranked = rank([tie_a, tie_b], now=NOW)
        self.assertEqual([i.title for i in ranked], ["a-title", "b-title"])
        ranked2 = rank([older, newer], now=NOW)
        self.assertEqual(ranked2[0].title, "newer")

    def test_rank_is_deterministic(self):
        items = [_item(title=f"t{i}", stars=i * 7, points=i) for i in range(20)]
        first = [i.title for i in rank(list(items), now=NOW)]
        second = [i.title for i in rank(list(items), now=NOW)]
        self.assertEqual(first, second)


if __name__ == "__main__":
    unittest.main()
