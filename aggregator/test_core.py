import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from aggregator.core import FetchResult, apply_publication_policy, canonical_url, clean_text, ingest, merge_source, current_literary_issues, edition_day, monday_id, monday_start, paris_six_am, parse_article_metadata, parse_collection_index, parse_date, parse_feed, parse_issue_index, parse_listing, retrieve_items, select_edition, source_scope_signature, stable_id

UTC = dt.timezone.utc

RSS = b'''<?xml version="1.0"?><rss version="2.0"><channel><item><title><![CDATA[<b>New essay</b> &amp; review]]></title><link>https://paper.example/story?utm_source=x</link><pubDate>Mon, 07 Dec 2026 09:30:00 GMT</pubDate><author>A. Writer</author><category>essay</category><description><script>bad()</script> Short deck</description></item></channel></rss>'''


class CoreTests(unittest.TestCase):
    def setUp(self):
        self.source = {"id": "demo", "name": "Demo", "homepage": "https://paper.example/", "allowed_hosts": [], "permitted_sections": ["politics", "culture", "literature"], "default_section": "culture", "default_kind": "essay", "section_rules": {"poetry": "literature"}}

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
        self.assertEqual(item["publisher_categories"], ["essay"])
        atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Poem</title><link href="https://paper.example/poem"/><published>2026-12-01</published><category term="poetry"/></entry></feed>'
        self.assertEqual(parse_feed(atom, self.source)[0]["section"], "literature")
        updated_only = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Changed, not published</title><link href="https://paper.example/updated"/><updated>2026-12-21T12:00:00Z</updated></entry></feed>'
        self.assertIsNone(parse_feed(updated_only, self.source)[0]["published_at"])

    def test_transient_fetch_has_one_bounded_retry_but_permanent_error_does_not(self):
        from aggregator.core import fetch
        transient = HTTPError(self.source["homepage"], 503, "unavailable", {}, None)
        unchanged = HTTPError(self.source["homepage"], 304, "unchanged", {}, None)
        opener = Mock()
        opener.open.side_effect = [transient, unchanged]
        with patch("aggregator.core._robots_permits", return_value=(True, None)), \
                patch("aggregator.core.urllib.request.build_opener", return_value=opener), \
                patch("aggregator.core.time.sleep") as sleep:
            self.assertEqual(fetch(self.source["homepage"], self.source, {"etag": "old"}).status, "not_modified")
            self.assertEqual(opener.open.call_count, 2)
            sleep.assert_called_once_with(2)
            opener.open.reset_mock()
            opener.open.side_effect = [HTTPError(self.source["homepage"], 403, "forbidden", {}, None)]
            self.assertEqual(fetch(self.source["homepage"], self.source, {}).error, "HTTP 403")
            self.assertEqual(opener.open.call_count, 1)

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

    def test_conflicting_publisher_sections_stay_unclassified_and_exclusions_apply(self):
        src = {**self.source, "default_section": None, "section_rules": {"culture": "culture", "politics": "politics"}, "exclude_categories": ["Video"]}
        feed = (
            b'<rss><channel>'
            b'<item><title>Mixed labels</title><link>https://paper.example/mixed</link><pubDate>2026-12-01</pubDate><category>Politics</category><category>Culture</category></item>'
            b'<item><title>Culture only</title><link>https://paper.example/culture</link><pubDate>2026-12-01</pubDate><category>Culture</category></item>'
            b'<item><title>Video-only item</title><link>https://paper.example/video</link><pubDate>2026-12-01</pubDate><category>Video</category></item>'
            b'</channel></rss>'
        )
        rows = parse_feed(feed, src)
        self.assertEqual([row["title"] for row in rows], ["Mixed labels", "Culture only"])
        self.assertEqual([row["section"] for row in rows], [None, "culture"])

    def test_music_reclassification_uses_only_reviewed_publisher_provenance(self):
        catalog = {src["id"]: src for src in json.loads((Path(__file__).parent / "sources.json").read_text(encoding="utf-8"))["sources"]}
        rows = [
            {"id": "wire-1", "source_id": "wire", "section": "culture", "title": "An essay on recording",
             "url": "https://www.thewire.co.uk/in-writing/essays/example", "publisher_categories": []},
            {"id": "baffler-1", "source_id": "baffler", "section": "culture", "title": "The listening public",
             "url": "https://thebaffler.com/example", "publisher_categories": ["Culture", "Music"]},
            {"id": "nplus-1", "source_id": "nplusone", "section": "culture", "title": "Notes from a concert",
             "url": "https://nplusonemag.com/issue-1/essays/example/", "publisher_categories": ["Essays", "Music"]},
            {"id": "dissent-1", "source_id": "dissent", "section": "politics", "title": "The music industry",
             "url": "https://www.dissentmagazine.org/article/example", "publisher_categories": ["Music"]},
        ]
        result = apply_publication_policy(rows, catalog.values())
        self.assertEqual([row["id"] for row in result], [row["id"] for row in rows])
        self.assertEqual([row["section"] for row in result], ["music", "music", "music", "politics"])
        self.assertEqual(catalog["wire"]["permitted_sections"], ["culture", "music"])

    def test_political_publication_cannot_be_sent_to_culture_or_literature(self):
        source = {**self.source, "permitted_sections": ["politics"], "default_section": "politics",
                  "section_rules": {"essay": "culture", "poetry": "literature"},
                  "title_rules": [{"pattern": ".", "section": "culture"}], "enabled": True}
        self.assertEqual(parse_feed(RSS, source)[0]["section"], "politics")
        self.assertIsNone(parse_listing(b'<a href="/one">One</a>', dict(source, default_section="literature"))[0]["section"])
        old = parse_feed(RSS, self.source)
        self.assertEqual(old[0]["section"], "culture")
        self.assertEqual(apply_publication_policy(old, [source])[0]["section"], "politics")
        self.assertIsNone(apply_publication_policy(old, [dict(source, enabled=False)])[0]["section"])

    def test_shared_publisher_genre_is_distinct_and_duplicate_url_gets_one_section(self):
        shared = {**self.source, "section_rules": {"poetry": "literature"},
                  "kind_rules": {"poetry": "poetry"}, "enabled": True}
        poem = parse_feed(RSS.replace(b'<category>essay', b'<category>poetry'), shared)[0]
        self.assertEqual((poem["section"], poem["kind"]), ("literature", "poetry"))
        essay = dict(parse_feed(RSS, shared)[0], id="alternate-id", source_id="other")
        rows = apply_publication_policy([poem, essay], [shared, dict(shared, id="other")])
        self.assertEqual(sum(bool(row["section"]) for row in rows), 1)

    def test_runtime_catalog_permissions_match_recorded_provenance(self):
        root = Path(__file__).parent
        catalog = json.loads((root / "sources.json").read_text(encoding="utf-8"))["sources"]
        register = {x["id"]: x for x in json.loads((root / "source-register.json").read_text(encoding="utf-8"))["sources"]}
        for source in catalog:
            allowed = set(source["permitted_sections"])
            self.assertEqual("politics" in allowed, "politics" in register[source["id"]]["sections"])
            if allowed & {"culture", "literature"}:
                self.assertTrue(source["provenance"]["original_homepage_id"] or source["id"] == "tolka")
            self.assertTrue(set(source.get("section_rules", {}).values()) <= allowed)
            self.assertTrue({r["section"] for r in source.get("title_rules", [])} <= allowed)
        by_id = {source["id"]: source for source in catalog}
        self.assertEqual(by_id["aiac"]["permitted_sections"], ["politics"])
        self.assertEqual(set(by_id["baffler"]["permitted_sections"]), {"politics", "culture", "literature", "music"})
        self.assertEqual(register["baffler"]["sections"], ["politics", "culture"])  # original homepage provenance

    def test_feed_path_filters_and_reviewed_editorial_override(self):
        payload = RSS.replace(b'<category>essay', b'<category>poetry').replace(
            b'<![CDATA[<b>New essay</b> &amp; review]]>', b'Top Reads | Poetry')
        source = {**self.source, "title_rules": [{"pattern": r"^Top Reads \|", "section": "culture", "kind": "roundup"}],
                  "entry_url_include": r"^/story$"}
        item = parse_feed(payload, source)[0]
        self.assertEqual((item["section"], item["kind"]), ("culture", "roundup"))
        self.assertEqual(parse_feed(payload, dict(source, entry_url_exclude=r"^/story$")), [])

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

    def test_listing_title_selector_strips_decks_and_uses_final_page(self):
        src = {**self.source, "listing": {"scope_selector": "main", "title_selector": "span.head", "path_prefix": "/archive/"}}
        payload = b'<a href="/archive/other"><span class="head">Navigation</span></a><main><a href="work"><span class="head">A <em>real</em> title</span><p>Do not copy this deck</p></a></main>'
        rows = parse_listing(payload, src, page_url="https://paper.example/archive/page")
        self.assertEqual([(r["title"], r["url"]) for r in rows], [("A real title", "https://paper.example/archive/work")])

    def test_metadata_uses_publication_date_and_explicit_access_only(self):
        no_date = b'<script type="application/ld+json">{"@type":"Article","dateModified":"2026-12-03"}</script>'
        self.assertIsNone(parse_article_metadata(no_date)["published_at"])
        structured = b'<script type="application/ld+json">{"@graph":[{"@type":"WebPage","datePublished":"2021-01-01"},{"@type":"Article","datePublished":"2026-12-18","isAccessibleForFree":false,"author":{"name":"A Writer"}}]}</script>'
        fields = parse_article_metadata(structured)
        self.assertEqual((fields["published_at"], fields["access"], fields["author"]), ("2026-12-18T00:00:00Z", "restricted", "A Writer"))

    def test_issue_toc_uses_latest_issue_and_classified_individual_works(self):
        src = {**self.source, "adapter": "issue_contents", "issue": {"path_regex": r"/issue/(\d+)/?"},
               "listing": {"include_regex": r"^/poem/", "path_rules": [{"pattern": r"^/poem/", "section": "literature", "kind": "poetry"}]}}
        site = FetchResult("ok", "https://paper.example/archive", b'<a href="/issue/9">9</a><a href="/issue/10">10</a><a href="https://different.example/issue/11">11</a>', None, None)
        issue = FetchResult("ok", "https://paper.example/issue/10", b'<a href="/poem/one">One</a><a href="/news/two">Two</a>', None, None)
        with patch("aggregator.core.fetch", return_value=issue) as get:
            rows, secondary = retrieve_items(site, src)
        get.assert_called_once_with("https://paper.example/issue/10", src, {})
        self.assertEqual(len(secondary), 1)
        self.assertEqual([(r["title"], r["kind"], r["published_at"]) for r in rows], [("One", "poetry", None)])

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
            for source in range(7):
                for n in range(2):
                    d = (now - dt.timedelta(days=n + source)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
                    items.append({"id": f"{section}-{source}-{n}", "source_id": f"s{source}", "section": section, "published_at": d})
        edition = select_edition(items, {}, now, slots=5)
        self.assertEqual(edition, select_edition(items, {}, now, slots=5))
        self.assertEqual(edition["selection_version"], "section-day-v3")
        self.assertEqual(edition["window_start"], "2026-12-21T05:00:00Z")
        self.assertEqual(edition["window_end"], "2026-12-28T05:00:00Z")
        selected = edition["selected_ids"]
        self.assertEqual(len(selected), 15)
        self.assertEqual(len(set(selected)), len(selected))
        for section in ("politics", "culture", "literature"):
            sec = edition["selected_by_section"][section]
            self.assertEqual(len(sec), 5)
            self.assertEqual(len({x.split("-")[1] for x in sec}), len(sec))
            self.assertTrue(set(edition["reserves_by_section"][section]).isdisjoint(selected))
        self.assertEqual(select_edition([], {}, now)["selected_ids"], [])

    def test_edition_uses_fixed_six_am_window_and_excludes_undated_items(self):
        now = dt.datetime(2026, 12, 28, 9, tzinfo=UTC)
        items = [
            {"id": "boundary-in", "source_id": "a", "section": "politics", "published_at": "2026-12-21T05:00:00Z"},
            {"id": "boundary-out", "source_id": "b", "section": "politics", "published_at": "2026-12-21T04:59:59Z"},
            {"id": "new-day", "source_id": "c", "section": "politics", "published_at": "2026-12-27T23:00:00Z"},
            {"id": "after-cutoff", "source_id": "e", "section": "politics", "published_at": "2026-12-28T05:00:00Z"},
            {"id": "unknown-date", "source_id": "d", "section": "politics", "published_at": None},
        ]
        edition = select_edition(items, {}, now, slots=3)
        self.assertEqual(edition["selected_by_section"]["politics"], ["new-day", "boundary-in"])
        self.assertNotIn("boundary-out", edition["selected_ids"])
        self.assertNotIn("after-cutoff", edition["selected_ids"])
        self.assertNotIn("unknown-date", edition["selected_ids"])

    def test_literature_uses_recent_primary_then_older_rotation_fallback(self):
        now = dt.datetime(2026, 12, 28, 9, tzinfo=UTC)
        week_start = monday_start(now)
        ago = lambda days: (week_start - dt.timedelta(days=days)).isoformat().replace("+00:00", "Z")
        items = [
            {"id": "recent", "source_id": "a", "section": "literature", "published_at": ago(2)},
            {"id": "older-b", "source_id": "b", "section": "literature", "published_at": ago(10)},
            {"id": "older-c", "source_id": "c", "section": "literature", "published_at": ago(20)},
            {"id": "too-old", "source_id": "d", "section": "literature", "published_at": ago(29)},
        ]
        edition = select_edition(items, {}, now, slots=3)
        self.assertEqual(edition["selected_by_section"]["literature"], ["recent", "older-b", "older-c"])
        self.assertEqual(edition["reserves_by_section"]["literature"], [])

    def test_spam_editorial_whitelist_rejects_announcement_and_ambiguous_posts(self):
        config = json.loads((Path(__file__).parent / "sources.json").read_text(encoding="utf-8"))
        source = next(row for row in config["sources"] if row["id"] == "spam")
        rss = b'''<rss><channel>
          <item><title>Original review</title><link>https://www.spamzine.co.uk/post/review</link><category>Reviews</category><pubDate>Mon, 21 Dec 2026 20:00:00 GMT</pubDate></item>
          <item><title>(ANNOUNCEMENT) A review reading</title><link>https://www.spamzine.co.uk/post/launch</link><category>Reviews</category></item>
          <item><title>Grouped pieces</title><link>https://www.spamzine.co.uk/post/group</link><category>Digital Dreamland</category></item>
          <item><title>Poetry event</title><link>https://www.spamzine.co.uk/post/event</link><category>Announcements</category></item>
        </channel></rss>'''
        rows = parse_feed(rss, source)
        self.assertEqual([(row["title"], row["section"]) for row in rows],
                         [("Original review", "culture"), ("(ANNOUNCEMENT) A review reading", None),
                          ("Grouped pieces", None)])
        self.assertTrue(all(row["section"] != "literature" for row in rows))

    def test_latest_verified_issue_allows_undated_poetry_without_fabricated_date(self):
        now = dt.datetime(2026, 12, 28, 9, tzinfo=UTC)
        source = {"id": "poet", "homepage": "https://paper.example/", "enabled": True,
                  "permitted_sections": ["literature"], "adapter": "issue_contents",
                  "issue": {"period_regex": r"^/issue/(?P<month>[a-z]+)-(?P<year>\d{4})$"}}
        issue_url = "https://paper.example/issue/december-2026"
        state = {"sources": {"poet": {"status": "ok", "followups_checked_at": "2026-12-28T08:00:00Z",
                 "followups": [{"url": issue_url, "result": "ok", "detail": "issue table of contents"}]}}}
        issues = current_literary_issues([source], state, now)
        self.assertEqual(issues["poet"]["period"], "2026-12")
        rows = [{"id": f"story-{n}", "source_id": s, "section": "literature", "kind": "fiction",
                 "published_at": "2026-12-18T09:00:00Z"} for n, s in enumerate(("a", "b", "c"))]
        rows += [{"id": "poem", "source_id": "poet", "section": "literature", "kind": "poetry",
                  "published_at": None, "issue_url": issue_url},
                 {"id": "archive", "source_id": "archive", "section": "literature", "kind": "poetry",
                  "published_at": None, "issue_url": "https://paper.example/issue/january-2020"}]
        edition = select_edition(rows, {}, now, current_issues=issues)
        self.assertEqual(len(edition["selected_by_section"]["literature"]), 4)
        self.assertIn("poem", edition["selected_ids"])
        self.assertNotIn("archive", edition["selected_ids"])
        self.assertIsNone(rows[-2]["published_at"])
        next_week = select_edition(rows, {"last_featured_items": {"poem": "2026-12-28"}},
                                   now + dt.timedelta(days=7), current_issues=issues)
        self.assertNotIn("poem", next_week["selected_ids"])
        self.assertEqual(edition, select_edition(list(reversed(rows)), {}, now, current_issues=issues))
        more_fiction = {"id": "fourth", "source_id": "d", "section": "literature", "kind": "fiction",
                        "published_at": "2026-12-17T09:00:00Z"}
        mixed = select_edition(rows + [more_fiction], {}, now, current_issues=issues)
        self.assertEqual(len(mixed["selected_by_section"]["literature"]), 4)
        self.assertIn("poem", mixed["selected_ids"], "Verified issue poetry should diversify an all-fiction slate")
        old_state = {"sources": {"poet": dict(state["sources"]["poet"], followups_checked_at="2026-10-01T08:00:00Z")}}
        self.assertEqual(current_literary_issues([source], old_state, now), {})
        self.assertEqual(current_literary_issues([source], dict(sources={"poet": dict(state["sources"]["poet"], status="error")}), now), {})
        failed_latest = {"sources": {"poet": dict(state["sources"]["poet"], followups=[
            {"url": "https://paper.example/issue/january-2027", "result": "error", "detail": "issue table of contents"},
            {"url": issue_url, "result": "ok", "detail": "issue table of contents"}])}}
        self.assertEqual(current_literary_issues([source], failed_latest, now), {})
        summer_url = "https://paper.example/issue/may-2026"
        summer_state = {"sources": {"poet": dict(state["sources"]["poet"], followups=[
            {"url": summer_url, "result": "ok", "detail": "issue table of contents"}])}}
        self.assertEqual(current_literary_issues([source], summer_state, now)["poet"]["period"], "2026-05")
        issue_only = dict(rows[-2], issue_url=summer_url)
        self.assertIn("poem", select_edition([issue_only], {}, now,
                      current_issues=current_literary_issues([source], summer_state, now))["selected_ids"])
        archive_state = {"sources": {"poet": dict(state["sources"]["poet"], followups=[
            {"url": "https://paper.example/issue/january-2025", "result": "ok", "detail": "issue table of contents"}])}}
        self.assertEqual(current_literary_issues([source], archive_state, now), {})

    def test_sparse_day_fills_four_with_at_most_two_per_publisher(self):
        rows = [{"id": f"a-{i}", "source_id": "a", "section": "culture",
                 "published_at": f"2026-12-29T{10+i:02d}:00:00Z"} for i in range(4)]
        rows += [{"id": "b-0", "source_id": "b", "section": "culture", "published_at": "2026-12-29T09:00:00Z"},
                 {"id": "c-0", "source_id": "c", "section": "culture", "published_at": "2026-12-29T08:00:00Z"}]
        edition = select_edition(rows, {}, dt.datetime(2026, 12, 30, 11, tzinfo=UTC))
        chosen = edition["selected_by_section"]["culture"]
        self.assertEqual(len(chosen), 4)
        self.assertEqual(len({item.split("-")[0] for item in chosen}), 3)
        self.assertEqual(sum(item.startswith("a-") for item in chosen), 2)

    def test_dst_days_close_at_paris_six_in_both_seasons(self):
        self.assertEqual(paris_six_am(dt.date(2026, 3, 28)), dt.datetime(2026, 3, 28, 5, tzinfo=UTC))
        self.assertEqual(paris_six_am(dt.date(2026, 3, 29)), dt.datetime(2026, 3, 29, 4, tzinfo=UTC))
        self.assertEqual(paris_six_am(dt.date(2026, 10, 25)), dt.datetime(2026, 10, 25, 5, tzinfo=UTC))
        for today, boundary in ((dt.date(2026, 3, 29), (4, 0)), (dt.date(2026, 10, 25), (5, 0))):
            before = dt.datetime.combine(today, dt.time(boundary[0], boundary[1]), tzinfo=UTC) - dt.timedelta(seconds=1)
            after = before + dt.timedelta(seconds=1)
            self.assertEqual(edition_day(before), today - dt.timedelta(days=1))
            self.assertEqual(edition_day(after), today)
            self.assertEqual(select_edition([], {}, after)["window_end"], after.isoformat().replace("+00:00", "Z"))

    def test_free_tiebreak_and_no_repeat_literature_fallback(self):
        now = dt.datetime(2026, 12, 28, 9, tzinfo=UTC)
        rows = [{"id": "locked", "source_id": "p1", "section": "politics", "access": "restricted", "published_at": "2026-12-26T16:00:00Z"},
                {"id": "free", "source_id": "p2", "section": "politics", "access": "free", "published_at": "2026-12-26T08:00:00Z"},
                {"id": "recent-poem", "source_id": "p3", "section": "literature", "published_at": "2026-12-24T08:00:00Z"},
                {"id": "used", "source_id": "p4", "section": "literature", "published_at": "2026-12-15T08:00:00Z"},
                {"id": "unseen", "source_id": "p5", "section": "literature", "published_at": "2026-12-11T08:00:00Z"}]
        edition = select_edition(rows, {"last_featured_items": {"used": "2026-12-21"}}, now)
        self.assertEqual(edition["selected_by_section"]["politics"], ["free", "locked"])
        self.assertEqual(edition["selected_by_section"]["literature"], ["recent-poem", "unseen"])
        self.assertNotIn("used", edition["reserve_ids"])

    def test_rotation_breaks_equal_history_by_newer_publication(self):
        now = dt.datetime(2026, 12, 28, 9, tzinfo=UTC)
        items = [
            {"id": f"i{n}", "source_id": f"s{n}", "section": "culture", "published_at": f"2026-12-{27-n:02d}T12:00:00Z"}
            for n in range(4)
        ]
        history = {"last_featured": {"culture": {"s0": "2026-12-25", "s1": "2026-12-24", "s2": "2026-12-26", "s3": "2026-12-26"}}}
        edition = select_edition(items, history, now, slots=3)
        # s0 and s1 are the two recency picks. Among equally rotated sources,
        # the newer remaining publication wins the final slot.
        self.assertEqual(edition["selected_by_section"]["culture"], ["i0", "i1", "i2"])

    def test_source_scope_signature_is_stable_and_tracks_eligibility_rules(self):
        sources = [
            {"id": "b", "enabled": True, "sections": ["culture"], "default_section": "culture", "section_rules": {}, "title_rules": [], "exclude_categories": []},
            {"id": "a", "enabled": False, "sections": ["literature"], "default_section": None, "section_rules": {}, "title_rules": [], "exclude_categories": []},
        ]
        reordered = list(reversed(sources))
        self.assertEqual(source_scope_signature(sources), source_scope_signature(reordered))
        changed = [dict(sources[0], default_section="literature"), sources[1]]
        self.assertNotEqual(source_scope_signature(sources), source_scope_signature(changed))
        endpoint_changed = [dict(sources[0], feed_urls=["https://new.example.test/feed"]), sources[1]]
        self.assertNotEqual(source_scope_signature(sources), source_scope_signature(endpoint_changed))


if __name__ == "__main__":
    unittest.main()
