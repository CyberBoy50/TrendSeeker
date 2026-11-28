"""Tests for local JSON/CSV export loading."""

import unittest
from pathlib import Path

from trendseeker.local import load_csv, load_json, load_local, row_to_item

FIXTURES = Path(__file__).parent / "fixtures"


class TestRowToItem(unittest.TestCase):
    def test_aliases_for_points_and_comments(self):
        item = row_to_item({"title": "T", "upvotes": "340", "num_comments": "42",
                            "view_count": "100", "link": "https://x.com/1"})
        self.assertEqual(item.points, 340)
        self.assertEqual(item.comments, 42)
        self.assertEqual(item.views, 100)
        self.assertEqual(item.url, "https://x.com/1")

    def test_title_aliases(self):
        self.assertEqual(row_to_item({"name": "N"}).title, "N")
        self.assertEqual(row_to_item({"text": "X"}).title, "X")

    def test_tags_string_is_split(self):
        item = row_to_item({"title": "T", "tags": "ai, agents; llm"})
        self.assertEqual(item.tags, ["ai", "agents", "llm"])

    def test_missing_fields_default_safely(self):
        item = row_to_item({"title": "T"})
        self.assertEqual(item.source, "local")
        self.assertEqual(item.points, 0)
        self.assertIsNone(item.published)


class TestLoadJson(unittest.TestCase):
    def test_loads_list_and_aliases(self):
        items = load_json(FIXTURES / "local.json")
        self.assertEqual(len(items), 3)
        self.assertEqual(items[0].source, "x")
        self.assertEqual(items[0].points, 1240)   # likes -> points
        self.assertEqual(items[0].comments, 87)
        self.assertEqual(items[0].views, 54000)
        self.assertEqual(items[1].source, "reddit")
        self.assertEqual(items[1].points, 340)    # upvotes -> points
        self.assertEqual(items[2].points, 0)

    def test_loads_wrapped_object(self):
        items = load_json(FIXTURES / "local_wrapped.json")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].source, "tiktok")
        self.assertEqual(items[0].views, 120000)

    def test_rows_without_title_are_skipped(self):
        import json, tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump([{"url": "https://example.com/no-title"},
                       {"title": "Kept"}], fh)
            path = fh.name
        self.assertEqual([i.title for i in load_json(path)], ["Kept"])

    def test_invalid_shape_raises(self):
        import json, tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            json.dump({"foo": "bar"}, fh)
            path = fh.name
        with self.assertRaises(ValueError):
            load_json(path)


class TestLoadCsv(unittest.TestCase):
    def test_loads_rows(self):
        items = load_csv(FIXTURES / "local.csv")
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0].source, "instagram")
        self.assertEqual(items[0].points, 500)
        self.assertEqual(items[0].views, 8000)
        self.assertEqual(items[1].points, 0)

    def test_load_local_dispatches_on_extension(self):
        self.assertEqual(len(load_local(FIXTURES / "local.json")), 3)
        self.assertEqual(len(load_local(FIXTURES / "local.csv")), 2)

    def test_missing_file_raises(self):
        with self.assertRaises(FileNotFoundError):
            load_local(FIXTURES / "does-not-exist.json")

    def test_unsupported_extension_raises(self):
        import tempfile
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
            fh.write("hello")
            path = fh.name
        with self.assertRaises(ValueError):
            load_local(path)


if __name__ == "__main__":
    unittest.main()
