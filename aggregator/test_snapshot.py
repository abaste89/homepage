import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aggregator.core import FetchResult, due_for_refresh
from aggregator.run import monday_refresh_due, refresh
from aggregator.snapshot import stage_snapshot, validate_snapshot

UTC = dt.timezone.utc
NOW = dt.datetime(2026, 12, 28, 8, tzinfo=UTC)


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.seed = self.root / "prior"
        self.seed.mkdir()
        self.source = {
            "id": "demo", "name": "Example", "homepage": "https://paper.example/",
            "feed_urls": ["https://paper.example/feed"], "enabled": True,
            "permitted_sections": ["politics"], "default_section": "politics", "poll_hours": 12,
        }
        self.config = {"sources": [self.source]}
        (self.seed / "items.json").write_text(json.dumps({"schema_version": 1, "items": [
            {"id": "cached", "source_id": "demo", "source": "Example", "title": "Keep me",
             "url": "https://paper.example/story", "section": "politics", "publisher_categories": [],
             "published_at": "2026-12-22T09:00:00Z", "access": "unknown"},
        ]}), encoding="utf-8")
        refresh(self.config, self.seed, NOW, offline=True)

    def test_offline_staging_is_valid_and_leaves_seed_unchanged(self):
        before = (self.seed / "items.json").read_bytes()
        with patch("aggregator.core.fetch") as fetch:
            result = stage_snapshot(self.seed, self.root / "candidate", self.config, NOW, offline=True, scheduled=False)
        fetch.assert_not_called()
        self.assertEqual(result["items"], 1)
        self.assertEqual(result["selected"], {"politics": 1, "culture": 0, "literature": 0})
        self.assertEqual((self.seed / "items.json").read_bytes(), before)

    def test_new_article_does_not_reshuffle_saved_week(self):
        before = (self.seed / "latest-edition.json").read_bytes()
        path = self.seed / "items.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        row = dict(doc["items"][0], id="new", url="https://paper.example/new", published_at="2026-12-27T22:00:00Z")
        doc["items"].append(row)
        path.write_text(json.dumps(doc), encoding="utf-8")
        refresh(self.config, self.seed, NOW + dt.timedelta(hours=5), offline=True)
        self.assertEqual((self.seed / "latest-edition.json").read_bytes(), before)
        self.assertEqual(validate_snapshot(self.seed, self.config)["items"], 2)

    def test_total_outage_keeps_seed_and_does_not_publish(self):
        fail = FetchResult("error", self.source["feed_urls"][0], None, None, None, "HTTP 503")
        before = (self.seed / "items.json").read_bytes()
        with patch("aggregator.core.fetch", return_value=fail):
            with self.assertRaisesRegex(ValueError, "every attempted source failed"):
                stage_snapshot(self.seed, self.root / "candidate", self.config, NOW, offline=False, scheduled=True)
        self.assertFalse((self.root / "candidate").exists())
        self.assertEqual((self.seed / "items.json").read_bytes(), before)

    def test_disallowed_assignment_is_rejected(self):
        path = self.seed / "items.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["items"][0]["section"] = "culture"
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "disallowed feed assignment"):
            validate_snapshot(self.seed, self.config)

    def test_monday_cutoff_in_winter_and_summer(self):
        self.assertFalse(monday_refresh_due(dt.datetime(2026, 12, 28, 4, 59, tzinfo=UTC)))
        self.assertTrue(monday_refresh_due(dt.datetime(2026, 12, 28, 5, tzinfo=UTC)))
        self.assertFalse(monday_refresh_due(dt.datetime(2026, 7, 6, 3, 59, tzinfo=UTC)))
        self.assertTrue(monday_refresh_due(dt.datetime(2026, 7, 6, 4, tzinfo=UTC)))
        self.assertTrue(monday_refresh_due(dt.datetime(2026, 7, 7, 0, tzinfo=UTC)))

    def test_source_poll_intervals_and_bounded_failure_retries(self):
        slow = dict(self.source, poll_hours=168)
        checked = {"status": "ok", "checked_at": "2026-12-27T16:00:00Z"}
        self.assertTrue(due_for_refresh(self.source, checked, NOW))
        self.assertFalse(due_for_refresh(slow, checked, NOW))
        self.assertTrue(due_for_refresh(slow, dict(checked, status="error"), NOW))
        self.assertFalse(due_for_refresh(slow, {"status": "error", "checked_at": "2026-12-28T07:00:00Z"}, NOW))


if __name__ == "__main__":
    unittest.main()
