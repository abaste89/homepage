"""Refresh publisher metadata and publish the current deterministic weekly edition."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

from aggregator.core import _atomic_json, ingest, monday_id, select_edition, source_scope_signature

ROOT = Path(__file__).parent
DATA = ROOT / "data"
CONFIG = json.loads((ROOT / "sources.json").read_text(encoding="utf-8"))
now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
summary = ingest(CONFIG, DATA, now)
items_doc = json.loads((DATA / "items.json").read_text(encoding="utf-8"))
history_path = DATA / "selection-history.json"
history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else {"last_featured": {}}
week = monday_id(now)
edition_path = DATA / "editions" / f"{week}.json"
edition = json.loads(edition_path.read_text(encoding="utf-8")) if edition_path.exists() else None
# Ordinary item refreshes do not reshuffle the edition. A change to enabled
# sources, fetch endpoints, or reviewed classification rules does: newly
# eligible records must be reflected without waiting for next Monday.
scope_signature = source_scope_signature(CONFIG.get("sources", []))
if (not edition or edition.get("selection_version") != "section-week-v2"
        or edition.get("source_scope_signature") != scope_signature):
    edition = select_edition(items_doc["items"], history, now)
    edition["source_scope_signature"] = scope_signature
    edition_path.parent.mkdir(parents=True, exist_ok=True)
    _atomic_json(edition_path, edition)
    if edition.get("status") == "generated":
        by_id = {item["id"]: item for item in items_doc["items"]}
        for item_id in edition["selected_ids"]:
            item = by_id.get(item_id)
            if item and item.get("section") and item.get("source_id"):
                history.setdefault("last_featured", {}).setdefault(item["section"], {})[item["source_id"]] = week
        _atomic_json(history_path, history)
_atomic_json(DATA / "latest-edition.json", edition)
print(json.dumps({"ingest": summary, "edition": edition}, ensure_ascii=False, indent=2))
