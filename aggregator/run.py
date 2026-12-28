"""Refresh publisher metadata and generate the current deterministic weekly edition."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path

from aggregator.core import _atomic_json, apply_publication_policy, ingest, monday_id, select_edition, source_scope_signature

ROOT = Path(__file__).parent


def refresh(config: dict, data: Path, now: dt.datetime, *, offline: bool = False, only_sources: set[str] | None = None) -> dict:
    items_path = data / "items.json"
    if offline:
        items_doc = json.loads(items_path.read_text(encoding="utf-8"))
        items_doc["items"] = apply_publication_policy(items_doc["items"], config["sources"])
        _atomic_json(items_path, items_doc)
        summary = {"items": len(items_doc["items"]), "offline": True}
    else:
        summary = ingest(config, data, now, only_sources=only_sources)
        items_doc = json.loads(items_path.read_text(encoding="utf-8"))
    history_path = data / "selection-history.json"
    history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else {"last_featured": {}}
    week = monday_id(now)
    edition_path = data / "editions" / f"{week}.json"
    edition = json.loads(edition_path.read_text(encoding="utf-8")) if edition_path.exists() else None
    # Ordinary ingestion does not reshuffle an edition. A change in eligibility
    # regenerates it, so cached/retained items don't keep obsolete sections.
    scope_signature = source_scope_signature(config["sources"])
    if (not edition or edition.get("selection_version") != "section-week-v2"
            or edition.get("source_scope_signature") != scope_signature):
        # The edition being replaced is not prior exposure for its own rotation.
        previous = {"last_featured": {section: {source: day for source, day in featured.items() if day < week}
                    for section, featured in history.get("last_featured", {}).items()}}
        edition = select_edition(items_doc["items"], previous, now)
        edition["source_scope_signature"] = scope_signature
        edition_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_json(edition_path, edition)
        by_id = {item["id"]: item for item in items_doc["items"]}
        for item_id in edition["selected_ids"]:
            item = by_id[item_id]
            previous["last_featured"].setdefault(item["section"], {})[item["source_id"]] = week
        _atomic_json(history_path, previous)
    _atomic_json(data / "latest-edition.json", edition)
    return {"ingest": summary, "edition": edition}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="reclassify collected metadata and update edition without publisher requests")
    mode.add_argument("--source", action="append", help="retrieve only the named enabled source; repeat for a batch")
    args = parser.parse_args()
    config = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
    selected = set(args.source) if args.source else None
    missing = (selected or set()) - {x["id"] for x in config["sources"] if x.get("enabled")}
    if missing:
        parser.error("unknown or disabled source: " + ", ".join(sorted(missing)))
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    print(json.dumps(refresh(config, ROOT / "data", now, offline=args.offline, only_sources=selected), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
