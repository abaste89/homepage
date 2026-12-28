"""Run a robots-honoring live evidence pass for enabled/planned sources."""
from __future__ import annotations

import argparse
import datetime as dt
import json
from collections import Counter
import time
from pathlib import Path

from aggregator.core import _atomic_json, fetch, parse_collection_index, parse_feed, parse_issue_index, parse_listing

root = Path(__file__).parent
config = json.loads((root / "sources.json").read_text(encoding="utf-8"))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source", action="append", default=[], help="check one planned or already-enabled source ID; repeat as needed")
parser.add_argument("--all-planned", action="store_true", help="check every planned source candidate (never enables it)")
parser.add_argument("--delay", type=float, default=0.4, help="seconds between endpoints (default: 0.4; minimum: 0.2)")
args = parser.parse_args()
if args.source and args.all_planned:
    parser.error("choose --source or --all-planned, not both")
if args.delay < 0.2:
    parser.error("--delay cannot be below 0.2 seconds")

requested = set(args.source)
known = {source["id"] for source in config["sources"]}
unknown = requested - known
if unknown:
    parser.error("unknown source ID(s): " + ", ".join(sorted(unknown)))

if requested:
    targets = [source for source in config["sources"] if source["id"] in requested]
elif args.all_planned:
    targets = [source for source in config["sources"] if source.get("register_state") == "planned"]
else:
    targets = [source for source in config["sources"] if source.get("enabled") or source.get("prototype_check")]

targets = [source for source in targets
           if source.get("permitted_sections") and source.get("register_state") not in ("inactive", "deferred_other_works")
    and (source.get("register_state") != "discovery_required" or source["id"] in requested)]

previous_path = root / "evidence.json"
previous = json.loads(previous_path.read_text(encoding="utf-8")) if previous_path.exists() else {"results": []}
merged = {row["id"]: row for row in previous.get("results", []) if row.get("id")}
checked_at = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

for source in targets:
    urls = source.get("feed_urls", []) if source.get("adapter") == "rss" else [source.get("listing_url", "")]
    row = {
        "id": source["id"], "name": source["name"], "adapter": source.get("adapter"),
        "register_state": source.get("register_state"), "enabled": bool(source.get("enabled")),
        "checked_at": checked_at, "permitted_sections": source["permitted_sections"], "checks": [],
    }
    for index, url in enumerate(url for url in urls if url):
        result = fetch(url, source, {})
        check = {
            "url": url, "final_url": result.final_url, "result": result.status,
            "error": result.error,
            "robots": "allowed (fetch proceeded)" if result.status in ("ok", "not_modified") else "not confirmed; see error",
            "access": "unknown",
        }
        if result.body is not None:
            try:
                adapter = source.get("adapter")
                if adapter == "rss":
                    parsed = parse_feed(result.body, source)
                elif adapter == "issue_index":
                    parsed = parse_issue_index(result.body, source)
                elif adapter == "collection_index":
                    parsed = parse_collection_index(result.body, source)
                else:
                    parsed = parse_listing(result.body, source)
                dates = [item.get("published_at") for item in parsed if item.get("published_at")]
                samples = [{
                    "title": item["title"], "url": item["url"],
                    "published_at": item.get("published_at"), "author": item.get("author"),
                    "publisher_categories": item.get("publisher_categories", []),
                    "section": item.get("section"), "kind": item.get("kind"),
                } for item in parsed[:5]]
                check.update({
                    "parse": "ok" if parsed else "valid response but no eligible items",
                    "items": len(parsed),
                    "latest_date": max(dates, default="undated"),
                    "metadata": {
                        "titles": sum(bool(item.get("title")) for item in parsed),
                        "authors": sum(bool(item.get("author")) for item in parsed),
                        "dated": len(dates),
                        "classified": sum(bool(item.get("section")) for item in parsed),
                        "with_publisher_categories": sum(bool(item.get("publisher_categories")) for item in parsed),
                        "publisher_category_counts": dict(Counter(category for item in parsed for category in item.get("publisher_categories", []) if isinstance(category, str))),
                        "section_counts": dict(Counter(item["section"] for item in parsed if item.get("section"))),
                        "kind_counts": dict(Counter(item["kind"] for item in parsed if item.get("kind"))),
                        "access_counts": dict(Counter(item.get("access", "unknown") for item in parsed)),
                    },
                    "sample_items": samples,
                })
            except Exception as exc:
                check.update({"parse": "failed", "error": f"{type(exc).__name__}: {exc}"})
        row["checks"].append(check)
        if index + 1 < len(urls):
            time.sleep(args.delay)
    merged[source["id"]] = row
    # Keep completed results even when a later publisher times out or the run
    # is interrupted. Console output is concise and portable to Windows pipes.
    _atomic_json(previous_path, {
        "checked_at": checked_at,
        "selection": "explicit IDs" if requested else ("all planned register entries" if args.all_planned else "enabled/prototype sources"),
        "results": sorted(merged.values(), key=lambda row: row.get("id", "")),
    })
    print(json.dumps({"id": row["id"], "checks": [{k: c.get(k) for k in
        ("url", "result", "error", "parse", "items", "latest_date")} | {
        "sections": c.get("metadata", {}).get("section_counts", {})} for c in row["checks"]]}), flush=True)
