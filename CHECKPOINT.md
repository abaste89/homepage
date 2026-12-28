# Aggregator implementation checkpoint

## Baseline and branch
- Starting commit: `4b12a413c7743e3241d5223f2b192182fa4c75eb` (`origin/main`, 2026-02-04 tree snapshot).
- Development branch: `feature/publication-aggregator`.
- Current checkpoint commit: `bf34279` (section-aware edition selection; phase-2 checkpoint update follows).
- Working repository: `C:\Users\Epitech\Documents\Coding\homepage-live` (authoritative Git clone).
- The separate `C:\Users\Epitech\Documents\Coding\homepage` directory is an older, non-Git archive and is not being modified.

## Current stage
Phase 2 is in progress on `feature/publication-aggregator` at `bf34279`. The 13-test suite, `compileall`, and `node --check reading.js` pass. The source register contains 65 entries: 58 `planned`, 5 `discovery_required`, 1 `inactive`, and 1 `deferred_other_works`; it contains no literal `approved` or `excluded` state and no excluded-source list. Only live-verified planned candidates may be enabled; discovery-required, inactive, and deferred entries stay disabled. No remote changes have been made.

## Completed
- Read the user-provided handoff and source register; preserved their conservative metadata-only and publication-safety requirements.
- Confirmed the baseline homepage is static HTML/JS with Comic Sans/Patrick Hand, blue/green colors, archway image, site search/editor behavior and flower interaction. Added only a reading-desk link to the homepage.
- Implemented standard-library ingestion primitives for RSS/Atom, publisher listing, issue index and collection index adapters; bounded text and response size; stable IDs; host allowlists; robots honoring; ETag/Last-Modified state; source isolation; incremental record merge; and deterministic Europe/Paris Monday edition selection.
- Live-verified five enabled prototype feeds/indexes. On the latest evidence pass: Novara 10 items (latest `2026-12-27T08:30:27Z`), NLR Sidecar 30 (`2026-12-24T11:01:16Z`), The Quietus 32 (`2026-12-23T09:03:06Z`), Tolka 10 (`2026-12-18T13:15:57Z`), and DIAGRAM 1 latest issue pointer (undated). Metadata counts and sample titles are in `aggregator/evidence.json`.
- Live-checked Interlude Docs archive index separately: 177 stable undated documents. Kept it disabled because the index does not reliably distinguish eligible written work from primarily visual/time-based work. Fixture tests cover index stability and duplicate “Read More” links.
- Added deterministic weekly edition generation. The existing prototype dataset has 83 metadata records from five enabled sources and a Monday `2026-12-28` edition. Its v1 selection contains two politics entries and one culture entry; there is no currently evidenced literature-classified candidate. The selector now uses the completed Monday-to-Monday Europe/Paris week, supports up to five independently per section, keeps per-section reserve pools, and uses older literature (up to 28 days) only as sparse-section fallback. Unknown access is not guessed.
- Implemented `reading.html` + `reading.js`: weekly edition and full-feed views, section/publication/form/access filters, read/unread persistence, hide-and-replace from reserves, undo and reset. Added a compact homepage link without changing existing search/editor/flower code. Confirmed JavaScript syntax and static JSON/UI data contracts; browser interaction and screen-reader testing remain outstanding.
- Corrected the edition key to use the Europe/Paris Monday calendar date (rather than the preceding UTC date); regression tests cover standard and summer offsets.

## Files created or modified
- `aggregator/core.py`, `sources.json`, `source-register.json`, `validate_sources.py`, `evidence.json`, `test_core.py`, `run.py`, `README.md`, `.gitignore`, and generated `aggregator/data/` JSON.
- `reading.html`, `reading.js`, and a single link in `index.html`.
- `CHECKPOINT.md` (this file).

## Tests and checks performed
- `python -m unittest aggregator.test_core -v`: 13 tests pass, including completed-week boundaries, per-section 3–5 selection capacity, distinct-source diversity, literature fallback, reserve disjointness, rotation tie-breaks, and undated-update rejection.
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
- Tolka's live feed was rechecked with robots-permitted fetch: 10 items, categories only `Featured`/`read-online`, and no current-week item (latest 2026-12-18). Three explicit “An Interview with…” titles are classified as culture, but the seven other mixed-form titles remain unclassified. The feed adapter is working; current-week supply and item-level genre evidence are both gaps.
- DIAGRAM's latest issue pointer (`26.3`) was fetched via its configured issue adapter. Its issue page showed no `time`/`datetime`/`datePublished` metadata and only a masthead link in the available anchor metadata. It remains one undated, unclassified issue pointer; individual dated works are not supplied by the current adapter.
- Interlude Docs is not eligible for live ingestion until source metadata supports the written-work boundary.
- Access is unknown for all current entries; no paywall or free-access claim is made.
- The UI has passed source/syntax checks but has not yet been exercised in a browser or across screen-reader/browser combinations.
- No deployment automation. Confirm Pages source, preview approach, workflow permissions and rollback path before any remote publishing.

## Phase-2 next specific tasks
1. Add verified `planned` sources in feed/index batches; leave `inactive`, `deferred_other_works`, and unverified `discovery_required` entries disabled. Keep endpoint evidence and explicit item classifications.
2. Upgrade `reading.js` to per-section slot replacements and shared versioned state; add home sections and mark-on-open behavior without altering existing site interactions.
3. Recompute local metadata/edition after UI integration and test desktop/mobile, missing/bad/stale data, read/hide/undo/reset and existing homepage controls if browser automation is available.
4. Prepare and locally validate, but do not activate, a no-deployment GitHub Actions workflow. Verify Pages/remote safety only as far as public access permits.

## Resume instructions for another coding agent
1. Work only in `C:\Users\Epitech\Documents\Coding\homepage-live` on `feature/publication-aggregator`.
2. Read this checkpoint, then run `C:\Program Files\Git\cmd\git.exe status --short --branch` and `... git log -3 --oneline`; do not reset or overwrite unrelated work.
3. Preserve baseline `4b12a413c7743e3241d5223f2b192182fa4c75eb`; do not push to `main`, merge, deploy or activate automation.
4. Update this checkpoint after every coherent tested milestone, then make a small commit.
5. Treat original handoff/source register as requirements/research; live-test every enabled endpoint and separate implemented, tested and speculative behavior.
