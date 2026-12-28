# Publication source audit

Generated from the local catalog, source register, live evidence and static data using `python -m aggregator.audit`.

**39/60 eligible active publications contribute classified items.** 65 registered; 5 outside the active queue. Eligibility is scope approval, not a register-state change. 'Integrated' means an enabled, live-verified endpoint with classified data; issue-only pointers and empty/broken feeds do not count. Older working archives are identified separately in the notes.

| Section | Items | Contributing publications |
| --- | ---: | ---: |
| Politics | 249 | 18 |
| Culture | 307 | 20 |
| Literature | 73 | 5 |

30 unclassified archived records are not displayed. Publications spanning multiple sections count once in the overall total. Dated counts reflect publisher metadata, not discovery time; unknown access is not presumed free.

## Integrated (39)

| Publication | Permitted sections | Last verified or checked endpoint | Usable snapshot metadata | Access | Limitations / next step |
| --- | --- | --- | --- | --- | --- |
| Damage | politics | [rss](https://www.damagemag.com/feed) | 20 titles/links; 20 bylines; 20 dated (latest 2026-12-21) | unknown 20 | Reported full-text feed; metadata only by default. |
| NLR Sidecar | politics | [rss](https://newleftreview.org/sidecar/feed) | 21 titles/links; 0 bylines; 21 dated (latest 2026-12-24) | unknown 21 | Sidecar only, not full NLR journal. |
| Novara Media | politics | [rss](https://novaramedia.com/category/articles/feed/) | 11 titles/links; 11 bylines; 11 dated (latest 2026-12-28) | unknown 11 | Written articles category; exclude podcast/video-only items. |
| Dissent | politics | [rss](https://dissentmagazine.org/feed/) | 35 titles/links; 35 bylines; 35 dated (latest 2026-12-22) | unknown 35 | — |
| The Baffler | politics, culture, literature | [rss](https://thebaffler.com/feed) | 15 titles/links; 15 bylines; 15 dated (latest 2026-12-22) | unknown 15 | Classify individual pieces; do not duplicate across sections. |
| Red Pepper | politics | [rss](https://www.redpepper.org.uk/feed/) | 10 titles/links; 10 bylines; 10 dated (latest 2026-12-18) | unknown 10 | — |
| Freedom News | politics | [rss](https://freedompress.org.uk/feed/) | 10 titles/links; 10 bylines; 10 dated (latest 2026-12-28) | unknown 10 | Verify redirected publisher identity; exclude obvious merchandise/bookshop ads. |
| New Socialist | politics | [rss](https://newsocialist.org.uk/rss/) | 5 titles/links; 5 bylines; 5 dated (latest 2026-05-27) | unknown 5 | Working RSS, May 2026 newest; site corroborates an irregular publishing cadence. Treat as a slow archive/monitor, not daily news. |
| lundimatin | politics | [rss](https://lundi.am/spip.php?page=backend) | 10 titles/links; 10 bylines; 10 dated (latest 2026-12-21) | unknown 10 | SPIP feed; French. |
| Contretemps | politics | [rss](https://www.contretemps.eu/feed/) | 10 titles/links; 10 bylines; 10 dated (latest 2026-12-28) | unknown 10 | French. |
| Frustration | politics | [rss](https://frustrationmagazine.fr/feed.xml) | 19 titles/links; 19 bylines; 19 dated (latest 2026-12-21) | unknown 19 | French. Verify current host and freshness, select one endpoint. |
| Marseille Infos Autonomes | politics | [rss](https://mars-infos.org/spip.php?page=backend) | 10 titles/links; 0 bylines; 10 dated (latest 2026-12-28) | unknown 10 | Distinguish local event listings and communiques from editorial material; French. |
| Africa Is a Country | politics | [rss](https://africasacountry.com/feed/) | 20 titles/links; 20 bylines; 20 dated (latest 2026-12-24) | unknown 20 | Site generally CC BY 4.0 unless otherwise specified; verify before reuse. |
| Labor Notes | politics | [rss](https://labornotes.org/feed) | 10 titles/links; 9 bylines; 10 dated (latest 2026-12-22) | unknown 10 | — |
| Le Monde diplomatique | politics | [rss](https://mondediplo.com/rss/) | 10 titles/links; 8 bylines; 10 dated (latest 2026-12-15) | unknown 10 | English edition default; French edition optional, do not duplicate translations. Subscription/free access varies. |
| Tribune | politics | [rss](https://tribunemag.co.uk/feed/) | 20 titles/links; 20 bylines; 20 dated (latest 2026-12-22) | unknown 20 | — |
| Declassified UK | politics | [rss](https://www.declassifieduk.org/feed/) | 10 titles/links; 10 bylines; 10 dated (latest 2026-12-28) | unknown 10 | — |
| Democracy Now! | politics | [listing](https://www.democracynow.org/headlines) | 10 titles/links; 10 bylines; 10 dated (latest 2026-12-23) | unknown 10 | General RSS contains segments rather than written-headline URLs. Native /headlines listing exposes individual written headlines; no podcast feed. |
| e-flux Journal | culture | [listing](https://www.e-flux.com/journal) | 9 titles/links; 9 bylines; 9 dated (latest 2026-11-10) | free 9 | Journal-only TOC; broad XML was announcements. Bounded article JSON-LD supplies day, authors and explicit article-level access where available. |
| Artforum | culture | [rss](https://www.artforum.com/feed/) | 12 titles/links; 12 bylines; 12 dated (latest 2026-12-23) | unknown 12 | — |
| ArtReview | culture | [rss](https://artreview.com/rss.xml) | 20 titles/links; 0 bylines; 20 dated (latest 2026-12-24) | unknown 20 | Test and validate actual content and freshness; listing fallback. |
| The Brooklyn Rail | culture, literature | [listing](https://brooklynrail.org/) | 40 titles/links; 0 bylines; 0 dated | unknown 40 | Permitted homepage article paths grouped by reviewed publisher taxonomy. The issue/detail endpoints returned HTTP 403 to automation; no follow-up requests or date guesses, and reader access is not claimed. |
| Tank | culture, literature | [listing](https://tank.tv/magazine) | 32 titles/links; 0 bylines; 0 dated | unknown 32 | Current magazine article paths only, excluding front-of-book promo and audio/video routes. Issue number and headlines verified; do not supply a guessed day. |
| BOMB (painting) | culture | [listing](https://bombmagazine.org/discipline/painting/) | 12 titles/links; 0 bylines; 0 dated | unknown 12 | Only the Painting grid's articleTitle cards; exclude global popular-search links. Exact item dates were not confirmed by article metadata. |
| Grey Room | culture | [issue_contents](https://greyroom.org/issues/) | 6 titles/links; 0 bylines; 0 dated | unknown 6 | Newest issue's article links and headlines verified. Season/year on the TOC is not an item day. Abstract/full-article tags alone are not explicit paywall status. |
| Texte zur Kunst | culture | [listing](https://www.textezurkunst.de/en/) | 8 titles/links; 0 bylines; 0 dated | unknown 8 | English-language web index path only (some German originals linked from it), avoiding a second translated feed. Explicit item day not found in parsed metadata. |
| &&& | culture | [listing](https://tripleampersand.org/) | 25 titles/links; 6 bylines; 6 dated (latest 2026-12-25) | unknown 25 | Journal headline headings only; public structured article metadata supplies dates for a bounded leading batch. |
| Granta | culture, literature | [rss](https://granta.com/feed/) | 5 titles/links; 5 bylines; 5 dated (latest 2026-12-18) | unknown 5 | Separate original fiction, poetry and creative nonfiction from reviews, interviews and essays. Mix of free and subscriber content. |
| n+1 | culture, literature | [rss](https://www.nplusonemag.com/feed/) | 49 titles/links; 49 bylines; 49 dated (latest 2026-12-16) | unknown 49 | Verified publisher-declared RSS at www. Only reviewed issue paths/labels: fiction and drama to Literature; essays, reviews and intellectual-situation pieces to Culture. Original homepage provenance grants no Politics permission. |
| LRB Blog | culture | [rss](https://www.lrb.co.uk/blog/feed) | 5 titles/links; 5 bylines; 0 dated | unknown 5 | RSS contains real blog headlines and links but no publication days in usable fields; URL month alone is insufficient for a weekly slot. |
| Los Angeles Review of Books | culture, literature | [listing](https://lareviewofbooks.org/) | 25 titles/links; 0 bylines; 8 dated (latest 2026-12-27) | unknown 25 | Written editorial links from the publisher homepage; public headline metadata supplies dates for the bounded leading items. No Radio Hour. |
| SPAM (including Plaza) | culture, literature | [rss](https://www.spamzine.co.uk/blog-feed.xml) | 4 titles/links; 4 bylines; 4 dated (latest 2026-12-21) | unknown 4 | Live-verified Wix RSS: publisher-tagged Essays/Reviews only become Culture (4 dated works); announcement categories/titles excluded and ambiguous grouped pieces remain unclassified. No inferred poetry or item dates. |
| Jacket2 | culture, literature | [rss](https://jacket2.org/rss.xml) | 9 titles/links; 9 bylines; 9 dated (latest 2026-12-15) | unknown 9 | Dated written articles, interviews, reviews and commentary only; no podcasts. Commentary and poetics stay in Culture, not original poetry. |
| Datableed | culture, literature | [rss](https://www.datableed.co.uk/malware?format=rss) | 12 titles/links; 12 bylines; 12 dated (latest 2025-08-29) | unknown 12 | Working Malware archive, latest available feed timestamp Aug 2025; archive availability only, not evidence of current publishing cadence. Granular form unavailable. |
| Poetry Foundation / Poetry magazine | literature | [issue_contents](https://www.poetryfoundation.org/poetrymagazine) | 35 titles/links; 0 bylines; 0 dated | unknown 35 | Numbered current Poetry magazine issue TOC, only actual /poetrymagazine/poems/ works. December 2026 TOC is verified; item detail metadata supplies no exact publication day. Daily reprint feed not used. |
| The Quietus | culture | [rss](https://thequietus.com/feed/) | 33 titles/links; 33 bylines; 33 dated (latest 2026-12-28) | unknown 33 | Editorial music and criticism only. |
| The Wire | culture | [rss](https://www.thewire.co.uk/home/rss) | 26 titles/links; 0 bylines; 26 dated (latest 2026-12-11) | unknown 26 | Website's /in-writing/ editorial paths only; no audio, video or print archive claim. |
| Emergence Magazine | culture, literature | [listing](https://emergencemagazine.org/) | 3 titles/links; 3 bylines; 3 dated (latest 2026-12-17) | unknown 3 | Written /essay/ entries only; bounded public article metadata provides dates. Audio and video routes excluded. |
| Tolka | culture, literature | [rss](https://tolkajournal.org/category/read-online/feed/) | 3 titles/links; 3 bylines; 3 dated (latest 2026-12-04) | unknown 3 | Approved Read Online feed. Interview headlines establish Culture; broad Featured/Read Online labels are not individual creative nonfiction classification. |

## Attempted, not integrated (21)

| Publication | Permitted sections | Last verified or checked endpoint | Usable snapshot metadata | Access | Limitations / next step |
| --- | --- | --- | --- | --- | --- |
| The Canary | politics | [rss](https://www.thecanary.co/feed/) | — | — | 31 political records after removing Discovery/SEO material; newest eligible record 31 Oct 2026 and the public homepage comparison confirmed a gap. Deferred from active coverage pending renewed editorial cadence; not declared permanently dormant. |
| The Drift | politics | [rss](https://www.thedriftmag.com/feed/) | — | — | Verified two mixed-form items in RSS but no explicit eligible political classification. Original homepage did not include The Drift; do not route these to Culture or Literature. |
| Reporterre | politics | [rss](https://reporterre.net/spip.php?page=backend-simple) | — | — | robots.txt request returns HTTP 403; fail closed. |
| Spike | culture | [listing](https://spikeartmagazine.com/) | — | — | Index/search responses contain no stable editorial article list; candidate /articles returned 404. Only a shop/promotion link was server-visible on the main page. |
| Frieze | culture | [listing](https://www.frieze.com/magazines/frieze-magazine) | — | — | Editorial magazine listing returned HTTP 403. No access bypass. |
| Cabinet | culture | [rss](https://cabinetmagazine.org/rss/rss.xml) | — | — | RSS produces one undated magazine article once events are removed. Kiosk is a separate irregular written archive; validate and choose a useful maintained endpoint before enablement. |
| Draught | culture, literature | [listing](https://draughtjournal.com/) | — | — | Index links individually addressed contributions, but its anchor text mixes titles, credits and prose snippets. Require a verified title-only selector or bounded article-headline extraction before enabling the mixed-format archive. |
| Blackbox Manifold | literature | [listing](https://blackboxmanifold.sites.sheffield.ac.uk/) | — | — | Current issue index identifies authors and Summer 2026; contributor pages can group several untitled or titled poems. Need a stable link per work or a clearly labelled author bundle, not a guessed item date. |
| Free Trials | literature | [listing](https://pxxtry.com/) | — | — | Index successfully returns contributors/readable links, but anchor labels are authors rather than work titles and date attributes are empty. Need titled individual additions or an explicit pamphlet monitor. |
| Blush | literature | [listing](https://www.blush-lit.com/) | — | — | Publisher's /journal page was readable but exposed no stable item paths in the index; shop, author and publisher navigation do not count. |
| Erotoplasty | literature | [rss](https://erotoplasty.tumblr.com/rss) | — | — | Tumblr RSS disallowed by inaccessible robots (403); publishing activity is not confirmed. |
| Slub Press | literature | [listing](https://slubpress.cargo.site/) | — | — | Index exposes purchase links, not independently verified public works with usable titles/genre and dates. Shop changes do not count. |
| Tentacular | culture, literature | [listing](https://www.tentacularmag.com/current-issue) | — | — | Latest issue 12 spans 2025–26 and many entries are contributor or mixed-form pages, not confirmed individual work titles/dates. Needs narrower labels or anchored pieces. |
| Dirt Children | literature | [listing](https://dirtchildren.com/journal/) | — | — | Journal URL returns a page with no extractable article links or headings; needs an official index or verified server-rendered endpoints. |
| DIAGRAM | literature | [issue_index](https://thediagram.com/) | — | — | Verified undated issue pointer only; omitted from integration count. Issue 26.3 mixes literary contents, grouped poems, reviews, and diagrams. Contributor links are not titles and the current issue supplies no reliable day. |
| Permeable Barrier | literature | [listing](https://www.permeablebarrier.com/) | — | — | Issue navigation and embedded works exist, but older fixed issue and intra-page pieces lack verified stable item links and exact release days. |
| Shitwonder | literature | [listing](https://wonder-publishing.com/shitwonder) | — | — | Publisher's project page has no reusable stable work links; don't poll the whole press feed as though it were the journal. |
| Asymptote | culture, literature | [rss](https://www.asymptotejournal.com/blog/feed/) | — | — | Publisher homepage and blog feed returned HTTP 403. Stop retrying without a permitted official endpoint. |
| Ambient Receiver | culture, literature | [listing](https://www.ambientreceiver.org/contents) | — | — | Legacy contents URL returns 404. Publisher homepage now links to issue four and an index; mixed audio/visual/text needs item-level form markers. |
| Future Feed | culture, literature | [listing](https://future-feed.net/) | — | — | robots.txt redirected outside publisher host |
| Interlude Docs | culture, literature | [collection_index](https://interludedocs.com/home/documents/) | — | — | Numbered archive works, but its index does not reliably separate literary/written documents from visual/time-based works; keep disabled. |

## Approved scope, not yet attempted (0)

None.

## Not in the active queue (5)

| Publication | Permitted sections | Last verified or checked endpoint | Usable snapshot metadata | Access | Limitations / next step |
| --- | --- | --- | --- | --- | --- |
| Basta! | politics | [rss](https://basta.media/spip.php?page=backend) | — | — | Register records merger with Rapports de force, not a separate active publisher. Old candidate is robots-disallowed. A successor needs separate approval. |
| Peoples Dispatch | politics | [rss](https://peoplesdispatch.org/feed/) | — | — | Public homepage explicitly says 'Peoples Dispatch is now BreakThrough News!'; old feed stops in May 2026. Do not count the archive as a separate active integration or add a successor without review. |
| DIS | culture, literature | listing | — | — | Primarily audiovisual service. Defer in v1 because user dropped Other works; only revisit if eligible written material is identified. |
| The White Review | — | listing | — | — | Announced indefinite publishing hiatus in September 2023. Keep disabled in v1; optionally recheck manually. |
| The Stinging Fly | — | listing | — | — | No match in the visible pre-aggregator homepage. The register alone does not grant Culture/Literature provenance in Phase 3. |
