# Publication aggregator (development branch)

A static, metadata-only reading desk for the homepage. It fetches publisher feeds/indexes at build/update time; the browser does not poll publishers. Article text, excerpts, images, and creative works are never copied into the site.

## Run locally

From the repository root, with Python 3.10+:

```sh
python -m unittest discover -s aggregator -v
python -m aggregator.snapshot --offline --output local-candidate
python -m aggregator.audit
```

The snapshot command builds and validates a separate candidate directory before exposing it; remove `--offline` for live retrieval. For deliberate local development, `python -m aggregator.run` refreshes the working snapshot in place, `--source ID` limits the fetch to a verified batch, and `--offline` reapplies eligibility without fetching. `python -m aggregator.validate_sources --source ID` checks live evidence only; it never enables a source. See the [source audit](SOURCE-AUDIT.md) for coverage and blockers.

Serve the repository over HTTP so relative JSON fetches work. The homepage shows only the weekly edition (Politics, Culture, Literature). The linked reading corner always shows the complete classified feeds (Culture, Literature, Politics), newest first, with undated records last. Unclassified metadata is retained but not put in a feed by inference. Opening a link can passively mark it in the current browser; no read controls, replacements, undo, or reset are visible. The underlying state module remains available, but old replacements are not applied to the homepage edition. The browser smoke test exercises both pages and restores the two local-storage keys it uses.

## Source operations

Edit `sources.json` (the operational catalog) for ingestion behavior and `source-register.json` for the supplied research register. A source is operational only when enabled and live-verified in `evidence.json`. Never enable a candidate on register status alone. Keep unknown access unknown; source-level access is not a claim about individual articles.

- **Add:** cross-check the register against the pre-aggregator homepage for Culture and Literature (Tolka is the explicit exception) and the political list for Politics. Set `permitted_sections` explicitly. Use a shared adapter (`rss`, `listing`, `issue_index`, `issue_contents`, or `collection_index`) and reviewed exact labels or selectors. Check a real retrieval/parse before setting `enabled: true`.
- **Disable/remove:** set `enabled: false` first. Existing metadata is retained, not silently deleted. Remove records only through an explicit reviewed data migration.
- **Repair:** inspect `evidence.json` and source state in `data/ingestion-state.json`; fix a confirmed feed/index change, add a fixture, and validate again. Do not add scraping workarounds for blocks or paywalls.
- **Run:** `python -m aggregator.run`. Conditional HTTP headers are cached when publishers send them. Each source is isolated; a failed source preserves previously collected records.
- **Selection:** up to four dated, reviewed items per section from distinct publications, balancing recency and source rotation; verified free access wins over unknown/restricted among same-day items. The primary window is the completed Paris civil week. Literature can use previously unfeatured dated works up to 28 days old. Edition references stay fixed during ordinary refreshes, with regeneration on scope/schema changes or invalidated references. Classified undated items appear only in full feeds. The `2026-12-28` edition has 4 Politics, 4 Culture and 3 Literature pieces.

## Current limitations and publication safety

- This is a local feature-branch preview. `.github/workflows/refresh-publication-preview.yml` is prepared for manual dispatch only: it has read-only repository permissions and uploads an expiring review artifact, with no push, schedule, or deployment trigger. It has not been pushed or activated. Do not push, merge, deploy, or enable automation without an explicit safety review.
- Interlude Docs has a working archive index and stable document IDs, but its index metadata does not reliably separate eligible written work from primarily visual/time-based material. It is disabled in live ingestion; its parser is exercised only with fixtures.
- DIAGRAM supplies a numbered current issue pointer without a trustworthy publication date or one-form classification. Only its latest issue pointer is retained and it remains unclassified/undated.
- Tolka's feed contains mixed forms and its generic `Featured`/`read-online` categories are insufficient for genre inference. Explicit interview titles are classified as culture; other titles remain unclassified.
- Most items have unknown access. The interface adds a lock only for verified restricted access, rather than guessing. The inactive [scheduled draft and Pages review](../ops/PUBLICATION-UPDATES.md) describe the local validation, cadence, caching, and publication approval steps.
- Source metadata is untrusted input: text is bounded and rendered as text, outbound item URLs are constrained to publisher hosts, response size/time are bounded, and fetches honor robots rules. The ingestion process does not bypass paywalls, consent gates, anti-bot controls, or rate limits.
