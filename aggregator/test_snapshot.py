import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aggregator.core import FetchResult, due_for_refresh
from aggregator.run import daily_refresh_due, refresh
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

    def test_delayed_due_only_run_reuses_snapshot_without_any_writes_or_poll(self):
        before = {p.relative_to(self.seed): p.read_bytes() for p in self.seed.rglob('*.json')}
        with patch('aggregator.run.ingest') as ingest:
            with patch('aggregator.run.select_edition') as selector:
                result = refresh(self.config, self.seed, NOW + dt.timedelta(hours=6), scheduled=True)
        ingest.assert_not_called()
        selector.assert_not_called()
        self.assertTrue(result['ingest']['reused_daily_snapshot'])
        self.assertEqual(before, {p.relative_to(self.seed): p.read_bytes() for p in self.seed.rglob('*.json')})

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

    def test_new_paris_day_rotates_and_early_poll_keeps_prior_edition(self):
        path = self.seed / "items.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        for number in range(1, 4):
            doc["items"].append(dict(doc["items"][0], id=f"other-{number}",
                                     source_id="demo", url=f"https://paper.example/other-{number}"))
        path.write_text(json.dumps(doc), encoding="utf-8")
        yesterday = json.loads((self.seed / "latest-edition.json").read_text(encoding="utf-8"))
        refresh(self.config, self.seed, dt.datetime(2026, 12, 29, 4, 59, tzinfo=UTC), offline=True, scheduled=True)
        self.assertEqual(json.loads((self.seed / "latest-edition.json").read_text(encoding="utf-8")), yesterday)
        refresh(self.config, self.seed, dt.datetime(2026, 12, 29, 5, 1, tzinfo=UTC), offline=True)
        today = json.loads((self.seed / "latest-edition.json").read_text(encoding="utf-8"))
        self.assertEqual(today["edition_id"], "2026-12-29")
        self.assertNotIn("cached", today["selected_ids"])
        refresh(self.config, self.seed, dt.datetime(2026, 12, 29, 15, tzinfo=UTC), offline=True)
        self.assertEqual(json.loads((self.seed / "latest-edition.json").read_text(encoding="utf-8")), today)

    def test_verified_issue_week_is_stable_and_rejects_forged_period(self):
        issue_url = "https://poet.example/issue/may-2026"
        source = {"id": "poet", "name": "Poetry", "homepage": "https://poet.example/", "enabled": True,
                  "adapter": "issue_contents", "permitted_sections": ["literature"],
                  "issue": {"period_regex": r"^/issue/(?P<month>[a-z]+)-(?P<year>\d{4})$"}}
        config = {"sources": [self.source, source]}
        state = {"sources": {"poet": {"status": "ok", "followups_checked_at": "2026-12-28T07:00:00Z",
                              "followups": [{"url": issue_url, "result": "ok", "detail": "issue table of contents"}]}}}
        (self.seed / "ingestion-state.json").write_text(json.dumps(state), encoding="utf-8")
        path = self.seed / "items.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        for n in range(6):
            doc["items"].append({"id": f"poem-{n}", "source_id": "poet", "source": "Poetry",
                                 "title": f"Poem {n}", "url": f"https://poet.example/poem-{n}",
                                 "section": "literature", "kind": "poetry", "access": "unknown",
                                 "issue_url": issue_url, "published_at": None})
        path.write_text(json.dumps(doc), encoding="utf-8")
        refresh(config, self.seed, NOW, offline=True)
        initial = (self.seed / "latest-edition.json").read_bytes()
        edition = json.loads(initial)
        self.assertEqual(len(edition["selected_by_section"]["literature"]), 1)
        self.assertEqual(set(edition["issue_period_by_item"].values()), {"2026-05"})
        self.assertEqual(validate_snapshot(self.seed, config)["selected"]["literature"], 1)
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["items"].append(dict(doc["items"][-1], id="poem-new", url="https://poet.example/new"))
        path.write_text(json.dumps(doc), encoding="utf-8")
        refresh(config, self.seed, NOW + dt.timedelta(hours=1), offline=True)
        self.assertEqual((self.seed / "latest-edition.json").read_bytes(), initial)
        # A successful later source check may update the TOC verification time
        # without reshuffling the same week's unchanged edition.
        state["sources"]["poet"]["followups_checked_at"] = "2026-12-28T09:00:00Z"
        (self.seed / "ingestion-state.json").write_text(json.dumps(state), encoding="utf-8")
        self.assertEqual(validate_snapshot(self.seed, config)["selected"]["literature"], 1)
        state["sources"]["poet"]["followups_checked_at"] = "2027-01-04T07:00:00Z"
        (self.seed / "ingestion-state.json").write_text(json.dumps(state), encoding="utf-8")
        refresh(config, self.seed, NOW + dt.timedelta(days=7), offline=True)
        next_edition = json.loads((self.seed / "latest-edition.json").read_text(encoding="utf-8"))
        self.assertTrue(set(edition["selected_by_section"]["literature"]).isdisjoint(
            next_edition["selected_by_section"]["literature"]))
        self.assertEqual(validate_snapshot(self.seed, config)["selected"]["literature"], 1)
        edition = next_edition
        edition["issue_period_by_item"][edition["selected_by_section"]["literature"][0]] = "2026-12"
        (self.seed / "latest-edition.json").write_text(json.dumps(edition), encoding="utf-8")
        (self.seed / "editions" / f"{next_edition['edition_id']}.json").write_text(json.dumps(edition), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "stale or future edition reference"):
            validate_snapshot(self.seed, config)

    def test_same_monday_legacy_migration_preserves_weekly_archive_and_history(self):
        saved = json.loads((self.seed / "latest-edition.json").read_text(encoding="utf-8"))
        saved["selection_version"] = "section-week-v4"
        (self.seed / "latest-edition.json").write_text(json.dumps(saved), encoding="utf-8")
        (self.seed / "editions" / f"{saved['edition_id']}.json").write_text(json.dumps(saved), encoding="utf-8")
        refresh(self.config, self.seed, NOW + dt.timedelta(hours=1), offline=True)
        historic = json.loads((self.seed / "legacy-weekly" / f"{saved['edition_id']}.json").read_text(encoding="utf-8"))
        current = json.loads((self.seed / "latest-edition.json").read_text(encoding="utf-8"))
        self.assertEqual(historic, saved)
        self.assertEqual(current["selection_version"], "section-day-v3")
        self.assertTrue(set(historic["selected_ids"]).isdisjoint(current["selected_ids"]))
        self.assertEqual(validate_snapshot(self.seed, self.config)["items"], 1)

    def test_total_outage_keeps_seed_and_does_not_publish(self):
        fail = FetchResult("error", self.source["feed_urls"][0], None, None, None, "HTTP 503")
        before = (self.seed / "items.json").read_bytes()
        with patch("aggregator.core.fetch", return_value=fail):
            with self.assertRaisesRegex(ValueError, "every attempted source failed"):
                stage_snapshot(self.seed, self.root / "candidate", self.config, NOW + dt.timedelta(days=1), offline=False, scheduled=True)
        self.assertFalse((self.root / "candidate").exists())
        self.assertEqual((self.seed / "items.json").read_bytes(), before)

    def test_disallowed_assignment_is_rejected(self):
        path = self.seed / "items.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["items"][0]["section"] = "culture"
        path.write_text(json.dumps(doc), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "disallowed feed assignment"):
            validate_snapshot(self.seed, self.config)

    def test_daily_cutoff_in_winter_and_summer(self):
        self.assertFalse(daily_refresh_due(dt.datetime(2026, 12, 28, 4, 59, tzinfo=UTC)))
        self.assertTrue(daily_refresh_due(dt.datetime(2026, 12, 28, 5, tzinfo=UTC)))
        self.assertFalse(daily_refresh_due(dt.datetime(2026, 7, 6, 3, 59, tzinfo=UTC)))
        self.assertTrue(daily_refresh_due(dt.datetime(2026, 7, 6, 4, tzinfo=UTC)))
        self.assertFalse(daily_refresh_due(dt.datetime(2026, 7, 7, 3, 59, tzinfo=UTC)))
        self.assertTrue(daily_refresh_due(dt.datetime(2026, 7, 7, 4, tzinfo=UTC)))

    def test_source_poll_intervals_and_bounded_failure_retries(self):
        slow = dict(self.source, poll_hours=168)
        checked = {"status": "ok", "checked_at": "2026-12-27T16:00:00Z"}
        self.assertTrue(due_for_refresh(self.source, checked, NOW))
        self.assertFalse(due_for_refresh(slow, checked, NOW))
        self.assertTrue(due_for_refresh(slow, dict(checked, status="error"), NOW))
        self.assertFalse(due_for_refresh(slow, {"status": "error", "checked_at": "2026-12-28T07:00:00Z"}, NOW))


if __name__ == "__main__":
    unittest.main()
