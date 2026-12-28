# Homepage and publication preview

## Publication reading corner (phase 3, local branch)

The homepage shows a compact weekly Politics / Culture / Literature edition above the original site directory. Click **reading corner** to open all classified items in three independent chronological feeds. Both pages use the original green and pink palette and font. Opened links can be marked passively in the current browser; there are no visible state controls. Only publisher metadata and links are stored. For verified counts, provenance, and outstanding limitations, see [the checkpoint](CHECKPOINT.md).

From the repository root, Python 3.10+ and Node.js are sufficient for the local checks:

```sh
python -m unittest discover -s aggregator -v
python -m compileall -q aggregator
node --check publication-state.js
node --check publication-view.js
node --check publication-home.js
node --check reading.js
node publication-state.test.js
python -m aggregator.snapshot --offline --output local-candidate
python -m http.server 8765 --bind 127.0.0.1
```

Open `http://127.0.0.1:8765/` for the homepage, `http://127.0.0.1:8765/reading.html` for the desk, and `http://127.0.0.1:8765/browser-smoke.html` for same-origin desktop/mobile and cross-page interaction checks. The smoke page temporarily tests local reading and search state, restores both keys afterward, and does not change repository data. `python -m aggregator.validate_sources` performs live requests to currently enabled/prototype sources; `--all-planned` checks all eligible planned candidates but does not enable any source. Both honor the configured robots rules and use bounded fetches.

`.github/workflows/refresh-publication-preview.yml` is a prepared, manual-dispatch-only workflow. It uses read-only repository permissions and uploads a short-lived review artifact; there are no push/schedule/deploy triggers and no repository writes. The workflow is local to this branch and has not been pushed or activated. Do not push, merge, deploy, or enable it without an explicit safety review.

See the [aggregator guide](aggregator/README.md), [source audit](aggregator/SOURCE-AUDIT.md), and [inactive update/Pages plan](ops/PUBLICATION-UPDATES.md). The historical homepage editor notes below are not authorization to publish this branch.

---

In order to make edits to the contents of the homepage, the search bar function, and the advanced search function:

1. Ensure the most recent version of sites.js is in this folder (the simplest thing to do is to download the live version of the file from github).
2. Open the editor and make any desired edits (you may need to manually import it using the button at the top of the editor page).
3. Click to export the new version of sites.js.
4. Test locally if desired.
5. Upload to github (it will automatically replace the older version of sites.js).

This will allow you to edit and re-order entries and to add new sections to the homepage, as well as to edit groups for advanced search functionalities*, and to choose whether sites are included on the homepage, in the search bar search, are selectable in "advanced search", and whether they are selected by default in the advanced search.

*(I haven't yet tested if new tags can be added, or if you simply have to choose from the existing ones).

A couple of bugs in the editor:
1. If a site is included in search but not on the homepage, in order for it to appear on the homepage, you need to delete the entry and re-add it.
2. The master list of all sites is only displayed once you click on a site and scroll down to the bottom on the right.

Next edits and additions:
1. Add a politics section to the advanced search (not included in search bar, and not included in advanced search by default).
2. Add more sites to the politics section.
3. Add more journals and booksellers to the "physical" section.
4. Add a "food" group to the advanced search only, to enable searching ingredients and ideas across multiple trusted recipe sites.
5. Add more libraries inc Ubu, maybe the geocities gif library/cameron's place for fun.
6. Add a section on defunct pdf publishers (gauss, troll thread, lost rocks).
7. Add a drop-down "group" menu on the advanced search, to supplement the tags (it's more useful than tags).
8. Double check the randomizer is doing its job properly: it seems to favour certain searches and it'd be great if it never repeated multi-word searches - it's quite boring for it just to repeat old searches you've made.

Long term edits:
1. Add Raindrop integration?*
2. Add Obsidian integration? This would introduce problems around access and security.*
3. Add RSS?! (I doubt enough of the sites have RSS to make this worthwhile).
4. Some kind of automated bypass for paywalled sites? This would presumably have to be managed outside of the homepage, but it'd be great to be able to click on paywalled search results and have them just load.
5. Add random functionality to the flower gif, either (or both) loading a random page from the homepage, or recombining old search terms (an even more interesting variation of this would be 70% old search terms and 30% new terms generated based on previous terms).

*On second thoughts I'm not sure what the point would be: the homepage/search functionalities solve problems, adding raindrop/obsidian to the homepage doesn't really enable you to do anything you couldn't before.

List of sites to add:

Journals:

Hotel https://partisanhotel.co.uk/About
Effects https://effects-journal.com/

Publishers:

https://tenementpress.bigcartel.com/
https://peninsulapress.co.uk/

update datableed url


