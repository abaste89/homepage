# Aggregator implementation checkpoint

## Baseline and branch
- Starting commit: `4b12a413c7743e3241d5223f2b192182fa4c75eb` (`origin/main`, 2026-02-04 tree snapshot).
- Development branch: `feature/publication-aggregator`.
- Current checkpoint commit: phase-2 baseline `e4ede0b` (previous implementation; this checkpoint update is pending).
- Working repository: `C:\Users\Epitech\Documents\Coding\homepage-live` (authoritative Git clone).
- The separate `C:\Users\Epitech\Documents\Coding\homepage` directory is an older, non-Git archive and is not being modified.

## Current stage
Phase 2 started from clean local branch `feature/publication-aggregator` at `e4ede0b`. Existing 10 unit tests, `compileall`, and `node --check` pass. Source register has 65 entries: 58 planned, 5 discovery-required, 1 inactive and 1 deferred-other-works; five prototype sources are enabled. No remote changes have been made.

## Completed
- Read the user-provided handoff and source register; preserved their conservative metadata-only and publication-safety requirements.
- Confirmed the baseline homepage is static HTML/JS with Comic Sans/Patrick Hand, blue/green colors, archway image, site search/editor behavior and flower interaction. Added only a reading-desk link to the homepage.
- Implemented standard-library ingestion primitives for RSS/Atom, publisher listing, issue index and collection index adapters; bounded text and response size; stable IDs; host allowlists; robots honoring; ETag/Last-Modified state; source isolation; incremental record merge; and deterministic Europe/Paris Monday edition selection.
- Live-verified five enabled prototype feeds/indexes. On the latest evidence pass: Novara 10 items (latest `2026-12-27T08:30:27Z`), NLR Sidecar 30 (`2026-12-24T11:01:16Z`), The Quietus 32 (`2026-12-23T09:03:06Z`), Tolka 10 (`2026-12-18T13:15:57Z`), and DIAGRAM 1 latest issue pointer (undated). Metadata counts and sample titles are in `aggregator/evidence.json`.
- Live-checked Interlude Docs archive index separately: 177 stable undated documents. Kept it disabled because the index does not reliably distinguish eligible written work from primarily visual/time-based work. Fixture tests cover index stability and duplicate “Read More” links.
- Added deterministic weekly edition generation. A local initial run produced 83 metadata records from the five enabled sources and the Monday `2026-12-28` edition. Selected current items are two politics entries and one culture entry; no eligible literature metadata was evidenced yet. Unknown access is not guessed.
- Implemented `reading.html` + `reading.js`: weekly edition and full-feed views, section/publication/form/access filters, read/unread persistence, hide-and-replace from reserves, undo and reset. Added a compact homepage link without changing existing search/editor/flower code. Confirmed JavaScript syntax and static JSON/UI data contracts; browser interaction and screen-reader testing remain outstanding.
- Corrected the edition key to use the Europe/Paris Monday calendar date (rather than the preceding UTC date); regression tests cover standard and summer offsets.

## Files created or modified
- `aggregator/core.py`, `sources.json`, `source-register.json`, `validate_sources.py`, `evidence.json`, `test_core.py`, `run.py`, `README.md`, `.gitignore`, and generated `aggregator/data/` JSON.
- `reading.html`, `reading.js`, and a single link in `index.html`.
- `CHECKPOINT.md` (this file).

## Tests and checks performed
- `python -m unittest aggregator.test_core -v`: 10 tests pass, including sanitization/stable IDs, RSS/Atom, host rejection, listing dedupe, reviewed classification, issue/collection reorder, failure preservation, merge idempotence, Paris-week keys, edition diversity and repeatability.
- `python -m compileall -q aggregator`: passed.
- `node --check reading.js`: passed.
- Static UI/data contract assertions: passed (83 unique records, all publisher URLs are HTTP(S), selected/reserve IDs resolve and are disjoint, correct Paris Monday ID, five enabled sources, Interlude disabled, frontend JSON paths and homepage link present).
- `python -m aggregator.validate_sources`: latest live fetch/parse evidence pass succeeded for five enabled sources plus the disabled Interlude Docs prototype index; robots permission, final URLs, parse results, item counts, latest valid dates, metadata counts, access unknown and sample titles recorded.
- `python -m aggregator.run`: generated the first normalized local data set and corrected Monday edition. Edition selected IDs resolve to records; no dangling selected IDs.
- Public Pages API had previously returned unauthenticated 404 for settings; repository metadata indicated Pages enabled but deployment details remain unconfirmed. Remote `git ls-remote --heads origin` exposed only `main`; no feature branch has been pushed. No `.github` workflow files exist in the local checkout and no workflow was activated.

## Publication status
- Implemented locally on `feature/publication-aggregator` only.
- No remote push, merge, Pages deployment, or scheduled workflow has been performed.
- Five sources are enabled for the local prototype; Interlude Docs remains disabled. The other supplied candidates remain disabled/unverified.
- The existing homepage and project have not been deployed or represented as production-ready.

## Known limitations and decisions
- NLR Sidecar feed has dates/titles/categories but no parsed author field in the feed items; metadata count is zero authors. This is recorded, not inferred from title text.
- Tolka has mixed forms and no useful feed genre taxonomy. Only explicit “An Interview with…” titles map to culture; other forms remain unclassified. Current prototype has no literature-classified item and the edition can therefore have no literature section until reliable metadata is found.
- DIAGRAM currently exposes an issue pointer, not individual dated/classified works; only the newest numbered issue is retained, undated and unclassified.
- Interlude Docs is not eligible for live ingestion until source metadata supports the written-work boundary.
- Access is unknown for all current entries; no paywall or free-access claim is made.
- The UI has passed source/syntax checks but has not yet been exercised in a browser or across screen-reader/browser combinations.
- No deployment automation. Confirm Pages source, preview approach, workflow permissions and rollback path before any remote publishing.

## Phase-2 next specific tasks
1. Fix and test per-section edition reserves and source/date rotation semantics, plus link-open read-state and malformed local-state handling.
2. Add approved `planned` sources in verified feed/index batches; leave `inactive`, `deferred_other_works`, and unverified `discovery_required` sources disabled. Keep evidence per endpoint.
3. Add three compact homepage sections with a non-blocking fallback and shared local state; then browser-test at desktop/mobile sizes if the available local browser can be automated.
4. Prepare and locally validate, but do not activate, a no-deployment GitHub Actions workflow. Verify Pages/remote safety only as far as public access permits.

## Resume instructions for another coding agent
1. Work only in `C:\Users\Epitech\Documents\Coding\homepage-live` on `feature/publication-aggregator`.
2. Read this checkpoint, then run `C:\Program Files\Git\cmd\git.exe status --short --branch` and `... git log -3 --oneline`; do not reset or overwrite unrelated work.
3. Preserve baseline `4b12a413c7743e3241d5223f2b192182fa4c75eb`; do not push to `main`, merge, deploy or activate automation.
4. Update this checkpoint after every coherent tested milestone, then make a small commit.
5. Treat original handoff/source register as requirements/research; live-test every enabled endpoint and separate implemented, tested and speculative behavior.
