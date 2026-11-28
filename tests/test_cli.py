"""Tests for the CLI — fetchers and local loading are mocked."""

import io
import json
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from trendseeker.cli import list_sources_text, main
from trendseeker.models import TrendItem

FIXTURES = Path(__file__).parent / "fixtures"


def _run(argv):
    """Run main() capturing stdout; returns (exit_code, output)."""
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = main(argv)
    return code, buf.getvalue()


class TestListSources(unittest.TestCase):
    def test_lists_keyless_and_local(self):
        text = list_sources_text()
        self.assertIn("github", text)
        self.assertIn("hackernews", text)
        self.assertIn("arxiv", text)
        self.assertIn("local", text)

    def test_lists_walled_gardens_as_not_scraped(self):
        text = list_sources_text()
        self.assertIn("NOT scraped", text)
        self.assertIn("TikTok", text)

    def test_list_sources_flag_exits_zero(self):
        code, out = _run(["--list-sources"])
        self.assertEqual(code, 0)
        self.assertIn("github", out)


class TestOfflineMode(unittest.TestCase):
    def test_local_json_only_offline(self):
        code, out = _run(["--local", str(FIXTURES / "local.json"),
                          "--sources", "local", "--offline"])
        self.assertEqual(code, 0)
        self.assertIn("Saved X post about agents", out)
        self.assertIn("Reddit thread on Rust", out)

    def test_local_csv_offline(self):
        code, out = _run(["--local", str(FIXTURES / "local.csv"),
                          "--sources", "local", "--offline", "--format", "json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertEqual(data["item_count"], 2)
        self.assertEqual(data["sources"], ["local"])

    def test_offline_skips_rss_with_warning(self):
        code, out = _run(["--local", str(FIXTURES / "local.json"),
                          "--sources", "local,rss",
                          "--rss-url", "https://example.com/feed.xml",
                          "--offline"])
        self.assertEqual(code, 0)
        self.assertIn("skipped (--offline)", out)

    def test_missing_local_file_is_a_warning_not_a_crash(self):
        code, out = _run(["--local", str(FIXTURES / "nope.json"),
                          "--sources", "local", "--offline"])
        self.assertEqual(code, 0)
        self.assertIn("not found", out.lower())
        self.assertIn("No items found", out)

    def test_limit_is_respected(self):
        code, out = _run(["--local", str(FIXTURES / "local.json"),
                          "--sources", "local", "--offline", "--limit", "1"])
        self.assertEqual(code, 0)
        self.assertIn("Items: 1", out)


class TestOnlineModeMocked(unittest.TestCase):
    @patch("trendseeker.cli.fetch_all")
    def test_live_sources_ranked_and_reported(self, mock_fetch):
        mock_fetch.return_value = (
            [TrendItem(title="Big", url="https://example.com/big",
                       source="github", stars=5000),
             TrendItem(title="Small", url="https://example.com/small",
                       source="hackernews", points=10)],
            [],
        )
        code, out = _run(["--query", "test", "--sources", "github,hackernews"])
        self.assertEqual(code, 0)
        self.assertLess(out.index("Big"), out.index("Small"))

    @patch("trendseeker.cli.fetch_all")
    def test_fetch_errors_shown_as_warnings(self, mock_fetch):
        mock_fetch.return_value = ([], ["hackernews: HN down"])
        code, out = _run(["--sources", "github,hackernews"])
        self.assertEqual(code, 0)
        self.assertIn("HN down", out)

    @patch("trendseeker.cli.fetch_all")
    def test_out_file_written(self, mock_fetch):
        import tempfile
        mock_fetch.return_value = (
            [TrendItem(title="T", url="https://example.com/t", source="github")], [])
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "report.json"
            code, out = _run(["--format", "json", "--out", str(out_path)])
            self.assertEqual(code, 0)
            data = json.loads(out_path.read_text())
            self.assertEqual(data["item_count"], 1)

    def test_unknown_source_exits_with_error(self):
        with self.assertRaises(SystemExit):
            main(["--sources", "twitter"])

    def test_bad_days_exits_with_error(self):
        with self.assertRaises(SystemExit):
            main(["--days", "0"])

    def test_bad_limit_exits_with_error(self):
        with self.assertRaises(SystemExit):
            main(["--limit", "-3"])


if __name__ == "__main__":
    unittest.main()
