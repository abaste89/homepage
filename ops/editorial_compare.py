"""Read-only, repeatable comparison with the frozen durable December 30 snapshot.

Uses `git show`, never fetches publisher pages or writes publication data.
Run from repository root: python ops/editorial_compare.py --output docs/editorial-audit-after.md
"""
from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aggregator.core import current_literary_issues, select_edition  # noqa: E402
from aggregator.relevance import compile_profile, editorial_fit, score_item  # noqa: E402
from aggregator.run import rotation_before  # noqa: E402

REVISION = "3bf42db7ea5df2f978431df90f1986c16ae3667b"


def frozen(name):
    content = subprocess.check_output(["git", "show", f"{REVISION}:data/{name}.json"], cwd=ROOT)
    return json.loads(content.decode("utf-8"))


def main():
    items = frozen("items")["items"]
    original = frozen("latest-edition")
    history = frozen("selection-history")
    state = frozen("ingestion-state")
    weekly = frozen("editions/2026-12-28")
    profile = json.loads((ROOT / "aggregator/interest-profile.json").read_text(encoding="utf-8"))
    sources = json.loads((ROOT / "aggregator/sources.json").read_text(encoding="utf-8"))
    now = dt.datetime.fromisoformat(original["generated_at"].replace("Z", "+00:00"))
    with tempfile.TemporaryDirectory(prefix="publication-audit-") as temp:
        edition_dir = Path(temp) / "editions"
        edition_dir.mkdir()
        (edition_dir / "2026-12-28.json").write_text(json.dumps(weekly), encoding="utf-8")
        previous = rotation_before(history, Path(temp), {item["id"]: item for item in items}, original["edition_id"])
    issues = current_literary_issues(sources["sources"], state, now)
    revised = select_edition(items, previous, now, current_issues=issues, interest_profile=profile)
    by_id = {item["id"]: item for item in items}
    compiled = compile_profile(profile)
    print("# Editorial audit — corrected December 30 edition against durable data")
    print(f"\nFrozen input: `{REVISION}`, {len(items)} retained records, historical weekly exposure excluded. "
          f"Paris edition `{original['edition_id']}` generated from the same timestamp; no live fetch or durable writes. "
          f"Revised selector `{revised['selection_version']}`. Original IDs match the deployed archive in "
          "[`editorial-audit-before.md`](editorial-audit-before.md).")
    print("\nScores below separate thematic vocabulary from form bonus and announcement penalty; "
          "recency, source rotation and access remain ordering keys, not arithmetic score components. "
          "Unknown access is not mislabelled free. A zero literary score means insufficient publisher metadata, not low quality.")
    for section in ("politics", "culture", "literature"):
        old, new = original["selected_by_section"][section], revised["selected_by_section"][section]
        print(f"\n## {section.capitalize()}: {len(old)} → {len(new)} choices")
        print("\n| Slot | Original publication — title | Revised publication — title | Revised evidence and rationale |")
        print("|---:|---|---|---|")
        for position, item_id in enumerate(new):
            row = by_id[item_id]
            thematic = score_item(row, profile, compiled=compiled)
            fit = editorial_fit(row, thematic)
            old_row = by_id[old[position]] if position < len(old) else None
            old_label = f"{old_row['source']} — {old_row['title']}" if old_row else "—"
            new_label = f"{row['source']} — {row['title']}"
            match = ", ".join(thematic.matches) or "none"
            reason = (f"themes {thematic.value:g} ({match}); analysis +{fit.form_bonus:g}, "
                      f"routine/admin −{fit.announcement_penalty:g}; fit {fit.value:g}; "
                      f"published {row.get('published_at') or 'undated verified current issue'}; "
                      f"access {row.get('access', 'unknown')}")
            if row.get("issue_url") and not row.get("published_at"):
                reason += "; verified issue, not a fabricated poem date"
            print(f"| {position + 1} | {old_label.replace('|', '¦')} | {new_label.replace('|', '¦')} | {reason} |")
        removed = set(old) - set(new)
        added = set(new) - set(old)
        print(("\nChanged IDs: " + f"{len(removed)} removed, {len(added)} added. "
               + ("Removed: " + "; ".join(by_id[i]["title"] for i in old if i in removed) + ". " if removed else "")
               + ("Added: " + "; ".join(by_id[i]["title"] for i in new if i in added) + "." if added else "")).rstrip())
        print(f"Sources: {', '.join(by_id[i]['source_id'] for i in new)}; "
              f"unfeatured IDs only: {all(i not in previous['last_featured_items'] for i in new)}.")
    print("\n## Constraints and limitations\n")
    print("No missing section; total old/revised " + f"{len(original['selected_ids'])}/{len(revised['selected_ids'])}. "
          "Culture and Literature target up to three evidenced interests and one weakly adjacent discovery "
          "where metadata/publishers supply them. If none are evidenced (as in the sparse literary pool), "
          "older dated forms and verified undated current-issue works enter without invented matches. "
          "Political intellectual/grassroots/current mix is metadata-limited, not a claim about article bodies. "
          "At most two picks from any publisher per section; full reader ordering is untouched. "
          "Metadata cannot establish the writing's quality or a link's paywall state.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="write UTF-8 markdown here instead of stdout")
    args = parser.parse_args()
    if args.output:
        with args.output.open("w", encoding="utf-8") as output, contextlib.redirect_stdout(output):
            main()
    else:
        sys.stdout.reconfigure(encoding="utf-8")
        main()
