import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from aggregator.core import FetchResult, canonical_url, clean_text, ingest, merge_source, monday_id, monday_start, parse_collection_index, parse_date, parse_feed, parse_issue_index, parse_listing, select_edition, stable_id

UTC = dt.timezone.utc

RSS = b'''<?xml version="1.0"?><rss version="2.0"><channel><item><title><![CDATA[<b>New essay</b> &amp; review]]></title><link>https://paper.example/story?utm_source=x</link><pubDate>Mon, 07 Dec 2026 09:30:00 GMT</pubDate><author>A. Writer</author><category>essay</category><description><script>bad()</script> Short deck</description></item></channel></rss>'''


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.source = {"id": "demo", "name": "Demo", "homepage": "https://paper.example/", "allowed_hosts": [], "default_section": "culture", "default_kind": "essay", "section_rules": {"poetry": "literature"}}

    def test_clean_stable_url_and_date(self):
        self.assertEqual(clean_text('<script>alert(1)</script><b>safe</b>'), "safe")
        self.assertEqual(canonical_url("https://PAPER.example/a?utm_campaign=x&x=1#frag"), "https://paper.example/a?x=1")
        self.assertEqual(parse_date("2026-12-07T12:00:00+02:00"), "2026-12-07T10:00:00Z")
        self.assertIsNone(parse_date("yesterday-ish"))
        self.assertEqual(parse_date("2026-12-24 11:01:16 UTC"), "2026-12-24T11:01:16Z")
        self.assertEqual(stable_id("a", "https://paper.example/a?utm_source=x"), stable_id("a", "https://paper.example/a"))

    def test_rss_atom_metadata_and_classification(self):
        records = parse_feed(RSS, self.source, "2026-12-08T00:00:00Z")
        self.assertEqual(len(records), 1)
        item = records[0]
        self.assertEqual(item["title"], "New essay & review")
        self.assertEqual(item["section"], "culture")
        self.assertEqual(item["published_at"], "2026-12-07T09:30:00Z")
        self.assertEqual(item["access"], "unknown")
        atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Poem</title><link href="https://paper.example/poem"/><published>2026-12-01</published><category term="poetry"/></entry></feed>'
        self.assertEqual(parse_feed(atom, self.source)[0]["section"], "literature")

    def test_cross_host_item_rejected(self):
        payload = RSS.replace(b'https://paper.example/story', b'https://evil.example/story')
        self.assertEqual(parse_feed(payload, self.source), [])

    def test_listing_dedupe_and_order_invariant(self):
        src = {**self.source, "listing": {"path_prefix": "/issue/", "exclude_prefixes": ["/issue/shop"]}}
        markup = b'<a href="/issue/1">One</a><a href="/issue/1?utm_source=x">One duplicate</a><a href="/issue/shop">Shop</a><a href="https://elsewhere.example/x">Away</a>'
        rows = parse_listing(markup, src, "2026-12-08T00:00:00Z")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["url"], "https://paper.example/issue/1")

    def test_reviewed_category_and_title_rules(self):
        src = {**self.source, "default_section": "politics", "section_rules": {"culture": "culture", "politics": "politics"}, "title_rules": [{"pattern": r"^An Interview with\b", "section": "culture"}]}
        feed = b'<rss><channel><item><title>Untyped item</title><link>https://paper.example/a</link><pubDate>2026-12-01</pubDate><category>Culture</category></item><item><title>An Interview with X</title><link>https://paper.example/b</link><pubDate>2026-12-01</pubDate></item></channel></rss>'
        rows = parse_feed(feed, src)
        self.assertEqual([x["section"] for x in rows], ["culture", "culture"])

    def test_issue_and_collection_reorder_are_idempotent(self):
        src = {**self.source, "default_section": None, "listing": {"issue_regex": r"(?<!\d)\d{1,2}[_.]\d{1,2}(?!\d)"}}
        issue_a = b'<a href="26_3/index.html">26.3</a><a href="26_2/index.html">26.2</a>'
        issue_b = b'<a href="26_2/index.html">26.2</a><a href="26_3/index.html">26.3</a>'
        a, b = parse_issue_index(issue_a, src, "2026-12-01T00:00:00Z"), parse_issue_index(issue_b, src, "2026-12-02T00:00:00Z")
        self.assertEqual({x["id"] for x in a}, {x["id"] for x in b})
        self.assertEqual(len(a), 1)
        changed = parse_issue_index(issue_a + b'<a href="27_1/index.html">27.1</a>', src)
        self.assertEqual(len(set(x["id"] for x in changed) - set(x["id"] for x in a)), 1)
        collection_src = {**self.source, "listing": {"collection_regex": r"/\d{4}/\d{2}/doc-\d+"}}
        c1 = b'<a href="/2026/03/doc-167-x/">Doc 167</a><a href="/2026/03/doc-167-x/">Read More</a><a href="/2026/02/doc-166-y/">Doc 166</a>'
        c2 = b'<a href="/2026/02/doc-166-y/">Doc 166</a><a href="/2026/03/doc-167-x/">Doc 167</a>'
        self.assertEqual([x["id"] for x in parse_collection_index(c1, collection_src)], [x["id"] for x in parse_collection_index(c2, collection_src)])

    def test_failed_source_preserves_previous_records(self):
        previous = [{"id": "old", "source_id": "demo", "title": "Keep me", "published_at": "2026-12-01T00:00:00Z"}]
        result = FetchResult("error", "https://paper.example/feed", None, None, None, "HTTP 503")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "items.json").write_text(json.dumps({"items": previous}), encoding="utf-8")
            (path / "ingestion-state.json").write_text('{"sources":{}}', encoding="utf-8")
            with patch("aggregator.core.fetch", return_value=result):
                summary = ingest({"sources": [{**self.source, "enabled": True, "adapter": "rss", "feed_urls": ["https://paper.example/feed"]}]}, path, dt.datetime(2026, 12, 8, tzinfo=UTC))
            saved = json.loads((path / "items.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["items"], previous)
            self.assertEqual(summary["sources"]["demo"]["status"], "error")

    def test_merge_idempotent_and_preserves_first_seen(self):
        old = [{"id": "x", "source_id": "demo", "first_seen_at": "2026-01-01T00:00:00Z", "title": "Old"}]
        newer = [{"id": "x", "source_id": "demo", "first_seen_at": "2026-02-01T00:00:00Z", "title": "New"}]
        merged = merge_source(old, newer, "demo")
        self.assertEqual(merged, merge_source(merged, newer, "demo"))
        self.assertEqual(merged[0]["first_seen_at"], "2026-01-01T00:00:00Z")
        self.assertEqual(merged[0]["title"], "New")

    def test_paris_monday_id_uses_local_date_across_dst(self):
        now = dt.datetime(2026, 12, 28, 1, 16, tzinfo=UTC)
        self.assertEqual(monday_id(now), "2026-12-28")
        self.assertEqual(monday_start(now), dt.datetime(2026, 12, 27, 23, 0, tzinfo=UTC))
        summer = dt.datetime(2026, 7, 6, 1, 0, tzinfo=UTC)
        self.assertEqual(monday_id(summer), "2026-07-06")
        self.assertEqual(monday_start(summer), dt.datetime(2026, 7, 5, 22, 0, tzinfo=UTC))

    def test_edition_is_repeatable_diverse_and_reserve_depletes(self):
        now = dt.datetime(2026, 12, 28, 9, tzinfo=UTC)
        items = []
        for section in ("politics", "culture", "literature"):
            for source in range(6):
                for n in range(2):
                    d = (now - dt.timedelta(days=n + source)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
                    items.append({"id": f"{section}-{source}-{n}", "source_id": f"s{source}", "section": section, "published_at": d})
        edition = select_edition(items, {}, now, slots=4)
        self.assertEqual(edition, select_edition(items, {}, now, slots=4))
        selected = edition["selected_ids"]
        self.assertEqual(len(selected), 12)
        self.assertEqual(len(set(selected)), len(selected))
        for section in ("politics", "culture", "literature"):
            sec = [x for x in selected if x.startswith(section)]
            self.assertEqual(len({x.split("-")[1] for x in sec}), len(sec))
        self.assertTrue(set(edition["reserve_ids"]).isdisjoint(selected))
        self.assertEqual(select_edition([], {}, now)["selected_ids"], [])


if __name__ == "__main__":
    unittest.main()
