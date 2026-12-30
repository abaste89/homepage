import datetime as dt
import json
import unittest
from pathlib import Path

from aggregator.core import parse_feed, select_edition
from aggregator.relevance import compile_profile, editorial_fit, score_item

PROFILE = json.loads((Path(__file__).parent / "interest-profile.json").read_text(encoding="utf-8"))
NOW = dt.datetime(2026, 12, 30, 11, tzinfo=dt.timezone.utc)


class RelevanceTests(unittest.TestCase):
    def test_profile_is_editable_bilingual_and_themes_are_broad(self):
        compiled = compile_profile(PROFILE)
        self.assertGreaterEqual(len(compiled), 15)
        for name, rules in compiled.items():
            self.assertTrue(rules, name)
            self.assertTrue(PROFILE["families"][name].get("phrases_en"))
            self.assertTrue(PROFILE["families"][name].get("phrases_fr"))
        self.assertGreater(score_item({"section": "culture", "title": "Archéologie des médias et traces matérielles"}, PROFILE).value, 12)
        self.assertGreater(score_item({"section": "politics", "title": "Labor history and collective struggles"}, PROFILE).value, 9)

    def test_word_boundaries_generic_terms_and_repeated_occurrences(self):
        empty = score_item({"title": "Artist portraits in Cartesian coordinates"}, PROFILE)
        self.assertEqual(empty.value, 0)
        generic = score_item({"title": "Art history today"}, PROFILE)
        specific = score_item({"title": "Material culture and industrial waste"}, PROFILE)
        self.assertLess(generic.value, 3)
        self.assertGreater(specific.value, generic.value + 8)
        one = score_item({"title": "Material culture"}, PROFILE)
        repeated = score_item({"title": "Material culture, material culture, material culture"}, PROFILE)
        self.assertEqual(one.value, repeated.value)

    def test_literature_metaphor_is_weak_and_missing_description_neutral(self):
        only_title = score_item({"section": "literature", "title": "The archive of dust"}, PROFILE)
        evidence = score_item({"section": "literature", "title": "The archive of dust",
                               "publisher_categories": ["Experimental Literature"],
                               "description": "A prose poem on material culture and ritual mourning."}, PROFILE)
        self.assertLessEqual(only_title.value, 3)
        self.assertGreater(evidence.value, only_title.value + 6)
        self.assertEqual(score_item({"section": "literature", "title": "A room"}, PROFILE).value, 0)

    def test_publisher_labels_alone_cannot_create_a_strong_match(self):
        broad = {"section": "politics", "title": "Nobody expects an unrelated headline",
                 "publisher_categories": ["Political economy"]}
        self.assertLess(score_item(broad, PROFILE).value, 2)
        detailed = dict(broad, title="The political economy of world capitalism")
        self.assertGreater(score_item(detailed, PROFILE).value, 7)
        self.assertLess(score_item({"section": "culture", "title": "Art history technology"}, PROFILE).value, 5)

    def test_routine_announcements_are_penalised_without_banning_reporting(self):
        def fit(**data):
            row = {"section": "culture", **data}
            return editorial_fit(row, score_item(row, PROFILE))
        grant = fit(title="Institute names grant winners", publisher_categories=["News", "grants"])
        self.assertLess(grant.value, 0)
        self.assertIn("routine announcement", grant.reasons)
        donation = fit(title="L'essentiel, c'est d'être prêt", description="Campagne annuelle de dons")
        self.assertLess(donation.value, grant.value)
        commission = fit(title="Artist wins commission", publisher_categories=["News"])
        self.assertLess(commission.value, 0)
        critical = fit(title="What did architecture mean?", publisher_categories=["News"])
        self.assertGreater(critical.value, 3)
        self.assertEqual(critical.announcement_penalty, 0)
        investigation = fit(title="Workers forced from studios amid redevelopment", publisher_categories=["News", "Real Estate"])
        self.assertGreater(investigation.value, 0)
        self.assertEqual(investigation.announcement_penalty, 0)
        french = {"section": "politics", "title": "Au-delà du capitalisme racial", "publisher_categories": ["Théorie"]}
        self.assertGreater(editorial_fit(french, score_item(french, PROFILE)).value, 7)
        literary = {"section": "literature", "title": "Metaphorical grant winners", "kind": "poetry"}
        self.assertEqual(editorial_fit(literary, score_item(literary, PROFILE)).announcement_penalty, 0)

    def test_three_evidenced_culture_choices_plus_adjacent_discovery(self):
        titles = ["What did architecture mean in our city?", "Prison and emancipation",
                  "Artists displaced amid redevelopment", "Experimental microchip installation",
                  "Arts institute names grant winners"]
        rows = [{"id": str(i), "title": title, "source_id": str(i), "section": "culture",
                 "published_at": f"2026-12-29T{12+i:02d}:00:00Z"} for i, title in enumerate(titles)]
        chosen = select_edition(rows, {}, NOW, interest_profile=PROFILE)["selected_by_section"]["culture"]
        self.assertEqual(len(chosen), 4)
        self.assertNotIn("4", chosen, "The newest announcement must not displace substantive work")
        self.assertEqual(len(set(chosen[:3]) & {"0", "1", "2", "3"}), 3)
        self.assertIn(chosen[3], {"0", "1", "2", "3"})

    def test_politics_balances_analysis_new_development_and_collective_action(self):
        rows = [{"id": "analysis", "source_id": "essay", "section": "politics",
                 "title": "A theory of racial capitalism", "published_at": "2026-12-27T12:00:00Z"},
                {"id": "current", "source_id": "news", "section": "politics",
                 "title": "Parliament passes a new measure", "published_at": "2026-12-29T15:00:00Z"},
                {"id": "collective", "source_id": "local", "section": "politics",
                 "title": "Workers and residents protest eviction", "published_at": "2026-12-26T12:00:00Z"},
                {"id": "unrelated", "source_id": "other", "section": "politics",
                 "title": "A year in pictures", "published_at": "2026-12-28T12:00:00Z"}]
        chosen = select_edition(rows, {}, NOW, slots=3, interest_profile=PROFILE)["selected_by_section"]["politics"]
        self.assertEqual(set(chosen), {"analysis", "current", "collective"})

    def test_metadata_only_description_limits_and_article_body_exclusion(self):
        source = {"id": "example", "name": "Example", "enabled": True,
                  "homepage": "https://example.test/", "permitted_sections": ["culture"],
                  "default_section": "culture"}
        feed = b'''<rss><channel><item><title>A new piece</title><link>https://example.test/article</link>
        <description>Material culture and the history of craft.</description>
        <content:encoded xmlns:content="http://purl.org/rss/1.0/modules/content/">An entire article body, never stored.</content:encoded>
        </item><item><title>A long article</title><link>https://example.test/long</link>
        <description>''' + b"An entire article body. " * 80 + b'''</description></item></channel></rss>'''
        rows = parse_feed(feed, source)
        self.assertEqual(len(rows), 2)
        self.assertIn("material culture", rows[0]["description"].lower())
        self.assertNotIn("body", rows[0]["description"])
        self.assertNotIn("description", rows[1])

    def test_edition_has_relevance_freshness_and_discovery(self):
        titles = ["Material culture of industrial waste", "Architecture of enclosure and urban archaeology",
                  "A new local election", "Photographs from the seaside", "Regional trade news", "Another article"]
        rows = [{"id": str(i), "title": title, "source_id": str(i), "section": "culture",
                 "published_at": f"2026-12-{29-i:02d}T12:00:00Z", "access": "free"}
                for i, title in enumerate(titles)]
        edition = select_edition(rows, {}, NOW, interest_profile=PROFILE)
        ids = edition["selected_by_section"]["culture"]
        self.assertEqual(len(ids), 4)
        self.assertTrue({"0", "1"}.issubset(ids))
        self.assertTrue(any(ident in {"2", "3", "4", "5"} for ident in ids))
        later = select_edition(rows, {}, NOW + dt.timedelta(hours=3), interest_profile=PROFILE)
        self.assertEqual(edition["selected_by_section"], later["selected_by_section"])
        self.assertEqual(edition["window_end"], later["window_end"])


if __name__ == "__main__":
    unittest.main()
