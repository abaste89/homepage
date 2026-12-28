# Publication aggregator (development branch)

A static, metadata-only reading desk for the homepage. It fetches publisher feeds/indexes at build/update time; the browser does not poll publishers. Article text, excerpts, images, and creative works are never copied into the site.

## Run locally

From the repository root, with Python 3.10+:

```sh
python -m unittest aggregator.test_core -v
python -m aggregator.validate_sources
python -m aggregator.run
```

`validate_sources` records a live evidence snapshot at `aggregator/evidence.json`. `run` refreshes the normalized publisher metadata and writes `aggregator/data/` (items, source fetch state, current weekly edition, and rotation history). The weekly edition is stable within its Monday key and later refreshes do not reshuffle it (unless a selection-schema migration is required). Its primary window is the completed Monday-to-Monday week in Europe/Paris; dated literature may use older, not-yet-featured material within a 28-day maximum lookback only to fill a short section. Times are stored in UTC.

Open `reading.html` from a local static server at the repository root so its relative JSON fetches work. The homepage links to this page. The full-feed view includes unclassified entries; the weekly edition only uses dated, reviewed section classifications. Read/unread marks persist only in this browser. Replacements and undo are edition-scoped; reset clears only aggregator browser state. Browser storage is not synchronized across devices.

## Source operations

Edit `sources.json` (the operational catalog) for ingestion behavior and `source-register.json` for the supplied research register. A source is operational only when enabled and live-verified in `evidence.json`. Never enable a candidate on register status alone. Keep unknown access unknown; source-level access is not a claim about individual articles.

- **Add:** use a listed source only; select a reusable adapter (`rss`, `listing`, `issue_index`, or `collection_index`), configure publisher-host-safe selectors/patterns, keep classifications explicit, validate via `python -m aggregator.validate_sources`, and add regression fixtures before setting `enabled: true`.
- **Disable/remove:** set `enabled: false` first. Existing metadata is retained, not silently deleted. Remove records only through an explicit reviewed data migration.
- **Repair:** inspect `evidence.json` and source state in `data/ingestion-state.json`; fix a confirmed feed/index change, add a fixture, and validate again. Do not add scraping workarounds for blocks or paywalls.
- **Run:** `python -m aggregator.run`. Conditional HTTP headers are cached when publishers send them. Each source is isolated; a failed source preserves previously collected records.
- **Selection:** `core.select_edition` independently selects up to 3–5 dated, reviewed items per section from distinct publications. The completed seven-day week is primary for every section; literature may fall back to older dated items, no more than 28 days old, when its primary pool is sparse. Per-section reserve IDs are stable and disjoint from selected IDs. Undated issue/index entries and undated Atom `updated` timestamps remain in full feeds but are not guessed into a dated edition.

## Current limitations and publication safety

- This is a local feature-branch preview. No workflow is enabled, no branch is merged, no remote branch was pushed, and no Pages deployment was triggered. Do not add a schedule/deploy workflow until the repository's Pages source and a safe preview-publishing method are confirmed.
- Interlude Docs has a working archive index and stable document IDs, but its index metadata does not reliably separate eligible written work from primarily visual/time-based material. It is disabled in live ingestion; its parser is exercised only with fixtures.
- DIAGRAM supplies a numbered current issue pointer without a trustworthy publication date or one-form classification. Only its latest issue pointer is retained and it remains unclassified/undated.
- Tolka's feed contains mixed forms and its generic `Featured`/`read-online` categories are insufficient for genre inference. Explicit interview titles are classified as culture; other titles remain unclassified.
- Confirmed access labels are absent from these prototype feed items; the interface therefore displays `access unknown` rather than guessing.
- Source metadata is untrusted input: text is bounded and rendered as text, outbound item URLs are constrained to publisher hosts, response size/time are bounded, and fetches honor robots rules. The ingestion process does not bypass paywalls, consent gates, anti-bot controls, or rate limits.
