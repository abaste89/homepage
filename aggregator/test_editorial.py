import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from aggregator.core import paris_six_am, select_edition
from aggregator.editorial import (compose, evidence, genre, iso, pool_for, validate_policy,
                                  verified_issues)
from aggregator.relevance import compile_profile
from aggregator.run import refresh
from aggregator.snapshot import validate_snapshot

ROOT = Path(__file__).parent
PROFILE = json.loads((ROOT / "interest-profile.json").read_text(encoding="utf-8"))
POLICY = json.loads((ROOT / "editorial-policy.json").read_text(encoding="utf-8"))
DAY = dt.date(2026, 12, 31)
NOW = paris_six_am(DAY) + dt.timedelta(minutes=17)


def paper(key, section="culture", age=10, *, source=None, title="Publisher headline", **fields):
    return {"id": key, "section": section, "source_id": source or key, "source": source or key,
            "title": title, "first_seen_at": iso(NOW - dt.timedelta(days=1)), "access": "unknown",
            "published_at": iso(paris_six_am(DAY - dt.timedelta(days=age))) if age is not None else None,
            **fields}


def choose(rows, history=None, issues=None):
    return compose(rows, history or {}, NOW, PROFILE, POLICY, issues or {})[0]


class EditorialTests(unittest.TestCase):
    def test_analysis_beats_broad_overview_and_promotion_without_source_bias(self):
        def rating(title, **kwargs):
            return evidence(paper("x", title=title, **kwargs), PROFILE, compile_profile(PROFILE))
        analysis = rating("Embodied perception, acoustic ecology and algorithmic art")
        survey = rating("A History of Digital Art")
        critical_history = rating("A history of radio: field recording and colonial empire")
        promo = rating("Museum names grant winners for experimental cinema", publisher_categories=["News", "grants"])
        self.assertGreater(analysis.merit, survey.merit + 2)
        self.assertGreater(critical_history.merit, survey.merit + 2)
        self.assertGreater(promo.penalty, 4)
        self.assertEqual(rating("Workers protest after arts venue closure", publisher_categories=["News"]).penalty, 0)
        self.assertLess(rating("Art history culture technology", publisher_categories=["Media archaeology", "Political economy"]).merit, 2)

    def test_snapshot_cutoffs_and_strong_fallback(self):
        rows = [paper("boundary", age=90), paper("current", age=1), paper("future", age=0),
                paper("unobserved", first_seen_at=iso(NOW + dt.timedelta(minutes=1))),
                paper("strong", age=150, title="Embodied perception and acoustic ecology in experimental cinema"),
                paper("weak", age=150), paper("too-old", age=181, title="Embodied perception and acoustic ecology"),
                paper("past-news", "politics", 23),
                paper("past-analysis", "politics", 23, title="Critical theory and political economy of organised labour")]
        eligible, _ = pool_for(rows, DAY, NOW, PROFILE, {}, POLICY)
        self.assertEqual(set(eligible), {"boundary", "current", "strong", "past-analysis"})
        self.assertEqual(eligible["strong"].route, "strong older fallback")
        base = select_edition(rows[:1], {}, NOW, interest_profile=PROFILE)
        broad = select_edition(rows[:1], {}, NOW, interest_profile=PROFILE,
                               replay_windows={"politics": 30, "culture": 90, "literature": 150})
        self.assertFalse(base["selected_ids"])
        self.assertEqual(broad["selected_ids"], ["boundary"])

    def test_recent_and_collective_paths_with_structural_analysis(self):
        rows = [paper("analysis", "politics", 24, title="Critical theory and political economy of organised labour"),
                paper("recent", "politics", 1, title="Court rules on a voting law"),
                paper("grass", "politics", 4, title="Workers strike to stop eviction"),
                paper("support", "politics", 2, title="The art of organizing against austerity"),
                paper("promotion", "politics", 1, title="Annual fundraising campaign: donate")]
        ids = choose(rows)["selected_by_section"]["politics"]
        self.assertEqual(ids[:3], ["analysis", "recent", "grass"])
        self.assertNotIn("promotion", ids)
        self.assertEqual(choose(rows), choose(list(reversed(rows))))

    def test_literature_genres_and_explicit_scarcity_repetition(self):
        rows = [paper("story", "literature", 40, kind="fiction / drama"),
                paper("verse", "literature", 60, kind="poetry"),
                paper("hybrid", "literature", 100, kind="hybrid writing"),
                paper("memoir", "literature", 70, kind="creative non-fiction"),
                paper("too-recent", "literature", 20, kind="fiction")]
        exposures = {"last_featured_items": {"memoir": "2026-12-19", "too-recent": "2026-12-28"}}
        edition = choose(rows, exposures)
        self.assertEqual(edition["selected_by_section"]["literature"][-1], "memoir")
        self.assertEqual(edition["adaptive_literature_repeats"]["memoir"]["days_since"], 12)
        self.assertNotIn("too-recent", edition["selected_ids"])
        self.assertEqual(genre(rows[3]), "creative nonfiction")
        edition = choose([*rows, paper("unfeatured", "literature", 80)], exposures)
        self.assertNotIn("memoir", edition["selected_ids"])
        self.assertFalse(edition["adaptive_literature_repeats"])

    def test_related_families_do_not_crowd_out_distinct_publishers(self):
        rows = [paper(f"repeat-{i}", age=2, title="Funerary practices and ritual mourning") for i in range(4)]
        rows.extend([paper("space", age=2, title="Vernacular architecture and domestic interiors"),
                     paper("media", age=2, title="Media archaeology and analogue technology"),
                     paper("essay", age=2, title="Cultural memory and archival recovery")])
        chosen = choose(rows)["selected_by_section"]["culture"]
        self.assertEqual(len(chosen), 4)
        self.assertLess(sum(key.startswith("repeat-") for key in chosen), 3)

    def test_policy_limits_preferences_and_validates_keys(self):
        sources = set(POLICY["publication_preferences"])
        self.assertIs(validate_policy(POLICY, sources), POLICY)
        with self.assertRaises(ValueError):
            validate_policy({**POLICY, "publication_preferences": {"unknown": 1}}, sources)
        with self.assertRaises(ValueError):
            validate_policy({**POLICY, "publication_preferences": {"grey-room": 1.5}}, sources)
        with self.assertRaises(ValueError):
            validate_policy({**POLICY, "culture_fallback_days": 181}, sources)

    def test_verified_numbered_issue_and_same_day_stability(self):
        source = {"id": "demo", "name": "Demo", "homepage": "https://example.org/", "enabled": True,
                  "adapter": "issue_contents", "issue": {"path_regex": r"/issues/(\d+)/"},
                  "default_section": "culture", "permitted_sections": ["culture"]}
        policy = {**POLICY, "publication_preferences": {}}
        issue = "https://example.org/issues/12/"
        status = {"status": "ok", "followups_checked_at": iso(NOW),
                  "followups": [{"url": issue, "result": "ok", "detail": "issue table of contents"}]}
        state = {"sources": {"demo": status}}
        first = paper("good", age=None, source="demo", issue_url=issue, url="https://example.org/essay")
        archival = paper("old", age=None, source="demo", issue_url="https://example.org/issues/11/", url="https://example.org/old")
        with tempfile.TemporaryDirectory() as temp:
            data = Path(temp)
            (data / "items.json").write_text(json.dumps({"schema_version": 1, "items": [first, archival]}))
            (data / "ingestion-state.json").write_text(json.dumps(state))
            cfg = {"sources": [source]}
            edition = refresh(cfg, data, NOW, offline=True, editorial_policy=policy)["edition"]
            self.assertEqual(edition["selected_ids"], ["good"])
            self.assertEqual(edition["issue_evidence_by_item"]["good"]["label"], "Issue 12")
            self.assertEqual(edition["issue_period_by_item"], {})
            self.assertEqual(validate_snapshot(data, cfg)["selected"]["culture"], 1)
            status.update(status="error", checked_at=iso(NOW + dt.timedelta(minutes=30)))
            (data / "ingestion-state.json").write_text(json.dumps(state))
            self.assertEqual(validate_snapshot(data, cfg)["selected"]["culture"], 1)
            status["status"] = "ok"
            status["followups_checked_at"] = iso(NOW + dt.timedelta(hours=1))
            status["followups"][0]["url"] = "https://example.org/issues/13/"
            (data / "ingestion-state.json").write_text(json.dumps(state))
            self.assertEqual(refresh(cfg, data, NOW + dt.timedelta(hours=1), offline=True, editorial_policy=policy)["edition"], edition)
            self.assertEqual(validate_snapshot(data, cfg)["selected"]["culture"], 1)
            self.assertFalse(verified_issues([source], state, NOW, policy))
            outage = {**status, "followups": [{"url": "https://example.org/issues/14/", "result": "error", "detail": "HTTP 503"},
                                             status["followups"][0]]}
            self.assertFalse(verified_issues([source], {"sources": {"demo": outage}}, NOW + dt.timedelta(hours=1), policy))
            edition["issue_evidence_by_item"]["good"]["label"] = "Issue 11"
            for path in (data / "latest-edition.json", data / "editions/2026-12-31.json"):
                path.write_text(json.dumps(edition))
            with self.assertRaisesRegex(ValueError, "invalid issue proof"):
                validate_snapshot(data, cfg)


if __name__ == "__main__":
    unittest.main()
