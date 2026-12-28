# Publication aggregator — phase 5 checkpoint

## Phase 5 · issue-aware literature, expanded coverage and diversified feeds

- Started from `bbca238` on `feature/publication-aggregator`; ordering and bullet removal were checkpointed at `66782e6`. Floral article bullets and their reserved indentation are gone from both pages. At the user's subsequent request, the second page replaces “reading corner” and “back home” with a matching yellow `hello :)` linked back to the homepage. Original pink category headings, translucent blue columns, directory, search and flower remain unchanged.
- Full feeds round-robin publications **within** newest-first Europe/Paris weekly Culture/Politics bands and monthly Literature bands. All 629 classified items remain accessible. Verified publisher issue-month works appear in their literary month without claiming an article day; otherwise undated items come last. The homepage weekly edition remains independently saved.
- Literary editions may select an undated individual work only from the newest successful publisher table of contents, with an explicitly parsed issue month/year no more than 12 months old and a successful check within 45 days. The selected work retains `published_at: null`, while the UI says “December 2026 issue.” Unverified, older, future, stale and previously featured issues/works cannot masquerade as newly published. Distinct publications and forms are preferred when available, with rotation and stable same-week editions. The saved `2026-12-28` edition now has 4 Culture, 4 Literature (Granta, The Baffler, n+1, Poetry magazine), 4 Politics.
- Narrow source expansion: live-verified SPAM RSS contributes four dated, publisher-labeled Culture essays/reviews. Publisher-tagged announcements and explicit announcement headlines are excluded; grouped or unclassified forms stay outside feeds. Totals: **39/60** eligible contributing publications, **629 classified / 659 retained** records. DIAGRAM, Blackbox Manifold and Ambient Receiver were re-audited but lack sufficiently precise issue period or individual work titles to safely include as literary works. Tentacular has individually dated examples but mixed multi-work pages and no reliable overall issue date; do not bulk-enable. No speculative archived-as-new material was added.
- Checks: 32 Python tests, JavaScript ordering/state tests, validated staged snapshot and live SPAM endpoint; Chrome smoke passed at 1440/960/390px with 629 complete-feed entries, 12 weekly entries, browser navigation, headings, read state, editor, both flower interactions, search and missing/empty data. Reviewed [homepage](docs/phase5-preview/homepage.png), [full feed](docs/phase5-preview/aggregator.png) and [bottom search](docs/phase5-preview/homepage-bottom.png); [test result](docs/phase5-preview/browser-result.txt). No push, merge, deployment, remote workflow or schedule activation.

## Historical phase 4 checkpoint

## Final desktop refinement

- Continued from `dc05545` and the saved, uncommitted Phase 4 work. The newer mockup supersedes the previous transparent ruled-list treatment: `hello :)` links to the aggregator without changing its appearance; the separate homepage reading heading is gone. The directory and grouped bottom search/flower remain intact.
- Both pages use Culture / Literature / Politics with distinct `rgba(9, 36, 101, .24)` blue backings, equal-height desktop columns, small gaps, no borders/rounded corners/shadows/blur, and pale-yellow text-presentation ✿ bullets implemented as decorative CSS pseudo-elements. Wrapped titles and metadata use a hanging indent. Original pink outlined category styling remains. Below 760px the layout is single-column.
- Headless Chrome smoke checks passed at 1440, 960 and 390px for geometry, headings, backing, bullets, wrapping, directory links, read state, quick and advanced search, editor, both flower interactions and missing/empty data. A real click on the greeting navigated to the full feed. Screenshots were captured and reviewed before the separate CDP screenshot session disconnected while continuing to auxiliary captures; the required three screenshots were already saved. A second independent Chrome launch exited -1 without diagnostics. The successful browser assertion result is saved in [browser-result.txt](docs/desktop-final-preview/browser-result.txt).
- Updated 1440×1050 screenshots: [homepage](docs/desktop-final-preview/homepage.png), [full aggregator](docs/desktop-final-preview/aggregator.png), and [search and flower](docs/desktop-final-preview/homepage-bottom.png). Earlier [Phase 4 screenshots](docs/phase4-preview/homepage.png) show the superseded ruled design and are retained as a record, not the current appearance.
- 30 Python tests, JS syntax checks and three shared-state scenarios passed. Git comparison against `dc05545` confirms ingestion, generated data, configuration, automation, editor and search sources were not modified. Preview: `http://127.0.0.1:8765/` and `/reading.html`. No push, merge or deployment.

## Historical phase 3 checkpoint

## Phase 3 handover

- Finished locally on `feature/publication-aggregator`. Preview: `http://127.0.0.1:8765/`, `/reading.html`, and `/browser-smoke.html`. To restart the preview from this repository, run `python -m http.server 8765 --bind 127.0.0.1`.
- **38/60 eligible sources contribute classified records** (23 newly integrated in this phase). Of the 65 registered records, 5 are outside the active queue; the 22 eligible non-contributors were all attempted or researched. One still-enabled DIAGRAM issue pointer does not count. The source register was not changed. The [audit](aggregator/SOURCE-AUDIT.md) gives the complete per-source decisions and endpoint details.
- Confirmed data: 650 total (625 visible; 25 archived/unclassified), 249 Politics / 303 Culture / 73 Literature; 18 / 19 / 5 contributors respectively, with overlaps counted only once overall. Edition `2026-12-28` is 4 / 4 / 3. The 28-day literary rule was not extended.
- Final headless Chrome passed all seven groups of checks with the expanded data: 1440px and 960px desktop, 390px fallback, independent edition/feed, provenanced links and chronology, cross-page passive state, all 56 directory links and headings, search/editor/flower, and empty/404 snapshots. The final 1440×1050 [homepage screenshot](docs/phase3-preview/homepage.png) and [aggregator screenshot](docs/phase3-preview/aggregator.png) supersede the pre-expansion screenshots. The Python suite passed 30 tests; compileall, JS syntax, three state scenarios, YAML safety, staged live/offline/scheduled-mode checks and whitespace validation passed.
- No push, merge, schedule activation, credential changes or deployment. Next: your visual review, dedicated mobile/contrast restyling, then explicit approval of authenticated Pages settings and a staged publish/rollback plan. Blocked endpoints, imprecise issue dates and mixed-form source metadata remain documented in the audit; do not bypass access restrictions or manufacture chronology.

## Phase 3 · publication categorisation

- Started on clean `feature/publication-aggregator` at `314d671`. Read the original handoff in Downloads (`homepage-aggregator-DSH-handoff.md`), the research register, and the actual pre-aggregator Git tree `4b12a41`.
- The register's Politics list and the visible original `sites.js` directory are separate gates. Every runtime source now has `permitted_sections` and a provenance record. Culture/Literature need a verified original-directory match (or the explicit Tolka addition). The Drift is politics-only under that rule; The White Review and The Stinging Fly lack a visible baseline match. Distinct original entries not in the register were not silently enabled. A qualifying overlap does not duplicate individual articles: The Baffler is an original cultural link and a registered political source, with verified original-fiction labels for Literature.
- The policy gates RSS defaults/category/title rules and listing/index sections, and is reapplied to retained records even on fetch failure/304. It retains metadata/IDs while ensuring only one visible section per canonical URL. AIAC's 20 saved items are all Politics. Baffler fiction and criticism and Granta poetry/fiction retain distinct genre labels; ambiguous mixed labels aren't guessed. Register statuses are unchanged.
- `python -m aggregator.run --offline` rebuilt the cached 244-item snapshot and weekly edition without network calls: 139 Politics, 70 Culture, 9 Literature, 26 unclassified; weekly selection 4/3/2. `python -m unittest aggregator.test_core` passed 18 tests including provenance/overrides, cached reclassification, and canonical-URL duplicate handling.
- Next: redesign both pages and verify in Chrome (screenshots) **before** broad onboarding. Then audit prior evidence, batch confirmed feed/listing work, revisit literary issue metadata, and prepare (do not activate) production automation. No push/merge/deploy.

## Phase 3 · design implementation

- Replaced the reading panels and controls with transparent headings and compact metadata lists in the original homepage green (`#39FF14`), pink (`#d7b3e6`), and font stack. The linked `reading corner` heading is the only homepage aggregator navigation. The homepage renders the saved weekly selection (not old local replacements); the desk reads only the item snapshot and shows all classified items in Culture / Literature / Politics order. Unclassified metadata is retained in the archive but not rendered in a section. `publication-state.js` remains intact, with unobtrusive passive open marks.
- The directory flows in three columns on desktop (four above 1450px), with named groups kept unbroken and only the untitled first group free to flow. All groups/links remain driven by the editor's unchanged `sites.js`; bare external hostnames are rendered as HTTPS links rather than local paths. Quick and advanced search sit above the directory, and the flower/parallax behaviors and original background remain. At 760px and below, both pages and the directory collapse to single-column scrolling.
- Replaced the old control-oriented browser harness with snapshot-driven layout, navigation, provenance, opening, directory/feature, and failure/empty-data assertions. Browser validation and saved reference screenshots follow in a separate checkpoint before source expansion.

## Phase 3 · browser validation (before expansion)

- Real headless Chrome verified both pages at 1440, 960 and 390 CSS px: three desktop columns, single-column narrow fallback, no horizontal overflow. The saved 9-item weekly edition is independent of the 218-item full feeds. Checks passed for provenance/AIAC, unique article links, access metadata, descending dates, passive read across pages, linked heading/back navigation, the 56 directory links and headings in original order, quick/advanced search, editor load and preview, flower tap/hold, and missing/empty aggregator data.
- Visually inspected and saved 1440 × 1050 viewport screenshots in `docs/phase3-preview/` for both pages. The original imagery and green links still occasionally have low contrast, by design; dedicated mobile styling remains deferred. External links were checked for rendered destinations, not mass-clicked in the browser.
- The `publication-state` Node suite (3 scenarios), JS syntax checks, parser suite (18 tests) and whitespace checks passed. Next: source audit and verified feed batch. The screenshot review flagged Granta's explicitly named `Top Reads` roundups as editorial, not original genre work; exclude them from Literature in the coverage milestone.

## Phase 3 · verified feed batch

- Added 10 usable sources via the shared RSS adapter: Damage (20 articles), Dissent (35), Freedom News (10), lundimatin (10), Marseille Infos Autonomes (10), Le Monde diplomatique English (10), LRB Blog (5), Jacket2 (9), datableed's Malware archive (12), and The Wire (26). Both the evidence pass and the actual targeted import succeeded for all ten. Dissent uses its observed non-`www` endpoint and excludes podcasts/announcements; Freedom's old domain redirects to its publisher's current home; Wire/Jacket2 restrict to written paths. LRB Blog articles are undated in the feed; Malware is an older literary archive rather than evidence of recent publication.
- Evidence validation now persists each result and logs short Windows-safe summaries. Feed admission requires at least one useful article; reusable URL/category filters apply to cached metadata as well. Fetch/robots redirects are allowlisted before following, and content redirects require robots permission at the destination. `aggregator.run --source ID` supports targeted imports. Granta's exact editorial `Top Reads |` roundups now go to Culture instead of inheriting original-work genres.
- Current snapshot: 391 records, 234 Politics / 113 Culture / 19 Literature / 25 unclassified. 26 operational adapters; DIAGRAM's undated issue pointer is still not a contributing publication, so 25 currently contribute classified material. Edition 4 / 3 / 2. Next: shared listing/issue retrieval (start with e-flux Journal, LARB, BOMB Painting, TANK, Texte, TripleAmpersand, Emergence, Grey Room, and literary tables of contents); investigate Tolka genres and the thin literary date window. First-pass checks of the dormant/blocked/mixed/stale candidates are durable in `aggregator/evidence.json`; do not count them on HTTP status alone.

## Phase 3 · shared listings and magazine issues

- Added eight validated integrations: e-flux Journal, TANK (written magazine paths), Grey Room, Texte zur Kunst, TripleAmpersand, Los Angeles Review of Books, Emergence (written essays), and Poetry magazine. First and actual import both fetched and parsed useful content. Generic scoped anchor/heading selectors strip decks/utility links; bounded detail metadata reads explicit publication days, author and access where available. Numbered TOCs keep individual work links and verified issue provenance; generic magazine fallback won't use first-seen dates. No daily reprint feed, paywall bypass or parser per source.
- The December 2026 Poetry magazine TOC yields 35 actual poems, but the observed item metadata does not supply exact publication days. They appear in the complete Literature feed, not the weekly curation. Grey Room's fall issue similarly has season-level publication information only. A 28-day fallback remains unchanged as of this milestone; do not manufacture a release date to fill a slot.
- 534 records, 234 Politics / 221 Culture / 54 Literature / 25 unclassified; 33 contributing publications (34 enabled adapters including DIAGRAM's noncontributing pointer). Edition 4 / 4 / 2. `python -m unittest discover -s aggregator -v` passed 22 tests including selector, metadata and TOC fixtures. `python -m aggregator.audit` generates the full source-by-source inventory from verified data; mergers and non-provenance sources are outside the active denominator.
- Next: targeted third batch for n+1 (the original link, verified www alias), the Rail's conventional section paths, Democracy Now!'s written headlines, BOMB's actual Painting grid, and remaining reliable issue data. Then production preparation and final browser/preview checks. No remote changes.

## Phase 3 · focused third coverage batch and literary review

- Added five verified sources with the same adapters: BOMB Painting (grid-scoped, 12), The Brooklyn Rail (permitted homepage sections, 40), Democracy Now! (written headlines, 10), n+1 (49 confirmed issue entries: 30 Culture, 19 Literature), and New Socialist (5, an irregular, slower monitored archive). The Rail's blocked issue endpoint is not used. n+1's explicit issue categories separate fiction/drama from essays/criticism; the publication has no Politics permission. Erotoplasty is robots-blocked and Dirt Children yielded no item links; neither was enabled.
- 650 records: 249 Politics, 303 Culture, 73 Literature, 25 unclassified. **38/60 eligible registered publications contribute**; 39 operational adapters including DIAGRAM's noncontributing issue pointer. The weekly edition now has Politics 4, Culture 4, Literature 3 (Granta, The Baffler, n+1). The gain came from actual classified issue material with publisher dates, not a broader or fabricated date window. Poetry magazine's undated poems remain in the full feed only.
- No change to the 28-day threshold is needed to reach the requested 3–5 range in this snapshot. For sparse future weeks, a possible explicit option is at most one previously unfeatured work per publisher from its latest verified issue, with a separate displayed issue label and a clear age cap (e.g. one quarter for quarterly journals). A coarse issue period must never become an invented timestamp; such entries would be clearly an issue fallback, not a recent story. This option is not enabled.
- `aggregator/SOURCE-AUDIT.md` captures remaining work by publisher, usable metadata and specific obstacles. Next: staged updates, Paris week boundary and publication-rotation checks, inactive schedule draft, final design regression and handover.

## Phase 3 · update pipeline prepared but inactive

- The existing manual-dispatch workflow now calls `aggregator.snapshot` and uploads a validated candidate only. The scheduled YAML is an inert `.example` under `ops/`, not an Actions workflow; it also contains a disabled-by-default repository-variable gate. Neither permits repository writes, installing credentials, nor deployment.
- Candidate snapshots are built in a new directory and checked against the last valid seed before being exposed. Validation covers archive preservation, source/URL scope, unique sections/items, selection references/window/diversity and Monday archive consistency. Per-source 12/24/72/168-hour intervals, bounded failure retries, conditional requests, Monday Paris 06:00 edition gate, and durable status/diagnostics are in place. Cache is a last-good seed, not a long-term archive. No-reshuffle, partial preservation, total outage, DST and older-literature non-repeat behavior are tested. Confirmed free material is preferred within the same Paris publication day.
- Tested the manual full live pipeline locally: all 39 enabled endpoints returned successfully (650 records, 625 classified); eight Rail detail requests returned 403, so detail fetching for that publication was removed, leaving only its usable homepage metadata. The scheduled-mode staging run then reused the recent seed without polling (zero due) and produced a valid candidate. The served/committed data was rebuilt offline through the v3 selector and was not replaced by the live dry run. Both YAML files parsed and passed trigger/permissions/artifact checks; no GitHub run was dispatched.
- Public GitHub APIs confirm default branch `main` and a successful historical Pages deployment of `4b12a41` to `https://abaste89.github.io/homepage/`, but owner-only Pages source/folder, Actions settings and protections still require review. See `ops/PUBLICATION-UPDATES.md` for rehearsal, approval, publication and rollback steps. The implementation has no write or deployment stage.

## Historical phase 2 record

## Baseline and branch
- Baseline commit: `4b12a413c7743e3241d5223f2b192182fa4c75eb` (`origin/main`, 2026-02-04 tree snapshot).
- Work branch: `feature/publication-aggregator` in `C:\Users\Epitech\Documents\Coding\homepage-live`.
- The separate `C:\Users\Epitech\Documents\Coding\homepage` directory is an older non-Git archive and is not being modified.
- The existing homepage is still static HTML/JS with its site search, editor, flower interaction, visual style, and image. The new reading corner is placed under the heading, before the long site-link list.

## Current phase
Phase 2 is implemented locally on the feature branch. The supplied source register still has 65 records with its original states: 58 `planned`, 5 `discovery_required`, 1 `inactive`, and 1 `deferred_other_works`. The separate operational catalog enables 16 live-verified sources: the five original prototype sources and 11 additional planned candidates. No register state was changed to `approved` or `excluded`.

Generated data currently contains 244 metadata records. Edition `2026-12-28` has 4 Politics items, 4 Culture items, and 2 Literature items. Literature remains underfilled: the primary week has no safely classified literature candidates, and the permitted 28-day fallback yields only Granta and The Baffler. No third item, date, or classification was fabricated.

## Completed in phase 2
- Added reviewed source/category rules, exact excluded-category handling, and protection against conflicting source/category rules producing a guessed section.
- Expanded live-verified coverage with Baffler, AIAC, Granta, Artforum, Contretemps, Labor Notes, Declassified, Tribune, Red Pepper, Frustration, and ArtReview. ArtReview is configured at the robots-allowed `https://artreview.com/rss.xml`; `/feed/` returned 404. Evidence is retained in `aggregator/evidence.json`.
- Kept the source register separate from operational configuration and preserved all original register statuses.
- Updated section-aware selection to four slots per section with distinct sources within a section and per-section reserves. A stable source-scope signature causes a new edition when enabled sources, fetch endpoints, or reviewed classification scope changes; routine item refreshes do not reshuffle an existing edition.
- Regenerated the local item and edition data. Current edition selection is Politics 4, Culture 4, Literature 2; literature reserves cannot supply a defensible third item from the current pool.
- Integrated Politics, Culture, and Literature into the homepage, with semantic list items and a direct link to the full reading desk. Both views share version-2 browser-local state under `adam_publication_aggregator_v1`; read marks, edition-scoped hide/replace, undo, and reset are consistent across pages.
- Added `browser-smoke.html`, a same-origin browser harness for desktop/mobile rendering and read, hide/replace, undo, cross-page sync, and reset. It clears only the aggregator key for the local preview origin when run.
- Improved narrow-screen layout for the homepage search field and reading-desk tabs, toolbar controls, and metadata wrapping.
- Prepared `.github/workflows/refresh-publication-preview.yml` for manual dispatch only. It has read-only repository permissions and uploads an expiring artifact; it has no push, schedule, or deployment trigger. It remains local and unactivated.

## Evidence-based limitations
- The literature gap is a source/classification limitation, not a selector failure. DIAGRAM currently exposes a latest issue pointer without item-level dates/classification. Jacket2 has no current-week items and ambiguous form labels. Tolka's broad categories are not sufficient for classifying its mixed entries. Poetry Foundation's daily feed can republish older works and remains disabled under the supplied register notes.
- Interlude Docs has a stable archive index but its available metadata does not separate eligible written work from primarily visual/time-based material; it remains disabled in live ingestion.
- Access remains `unknown` unless item-level publisher metadata verifies a status. No paywall, free-access, or availability claims are inferred from a source-level label.
- The system stores bounded publisher metadata and links, not full articles or creative works. It does not bypass paywalls, consent gates, anti-bot controls, or robots restrictions.

## Tests and local validation
- `python -m unittest aggregator.test_core -v`: 15 tests cover selection windows, section/source diversity, literature fallback, category conflicts/exclusions, stable source-scope signatures, reserve disjointness, and date handling.
- `python -m compileall -q aggregator`: passed.
- `node --check publication-state.js`, `node --check publication-home.js`, and `node --check reading.js`: passed.
- `node publication-state.test.js`: browser-state unit tests passed.
- `browser-smoke.html` in headless Chrome: passed nine checks — 10 homepage edition slots with semantic lists; shared read state; hide/replace and reserve behavior; undo; 244-item full-feed rendering with retained read state; mobile homepage width; mobile control bounds; mobile reading-desk width; and reset.
- The local edition/data contract was verified: selected IDs resolve, per-section reserves are separate, the edition key is Europe/Paris Monday `2026-12-28`, and 244 item records are present.
- GitHub Actions YAML parsed successfully with PyYAML; the manual-only trigger, read-only contents permission, artifact-only output, and absence of deployment actions were checked locally. The workflow has not been pushed, manually dispatched, or otherwise activated.

## Preview
From the repository root, run `python -m http.server 8765 --bind 127.0.0.1`, then open:
- `http://127.0.0.1:8765/` — homepage reading corner.
- `http://127.0.0.1:8765/reading.html` — full reading desk.
- `http://127.0.0.1:8765/browser-smoke.html` — local browser smoke test (clears aggregator state for this preview origin).

## Publication and automation safety
- No remote push, merge, deployment, or workflow dispatch has been performed.
- Do not push or merge this branch, enable a schedule, or deploy Pages without a separate review of repository/Pages configuration and the workflow's effects.
- The manual workflow packages a review artifact only; it does not commit data back to the repository or deploy the site.

## Next work
1. Continue live-checking eligible planned candidates in bounded batches, leaving discovery-required, inactive, and deferred-other-works sources disabled.
2. Revisit the Literature gap only when a source provides dated, item-level evidence that supports a safe classification; do not fill the slot by inference.
3. Keep the source evidence, edition/data, homepage, and desk in sync, and update this checkpoint after the next tested milestone.
