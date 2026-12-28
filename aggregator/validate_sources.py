"""Run a live fetch/parse evidence pass for enabled publisher sources."""
import datetime as dt
import json
from pathlib import Path

from aggregator.core import fetch, parse_collection_index, parse_feed, parse_issue_index, parse_listing

root = Path(__file__).parent
config = json.loads((root / "sources.json").read_text(encoding="utf-8"))
evidence = []
for source in config["sources"]:
    if not source.get("enabled") and not source.get("prototype_check"):
        continue
    urls = source.get("feed_urls", []) if source.get("adapter") == "rss" else [source.get("listing_url", "")]
    row = {"id": source["id"], "name": source["name"], "adapter": source.get("adapter"), "checks": []}
    for url in urls:
        result = fetch(url, source, {})
        check = {"url": url, "final_url": result.final_url, "result": result.status, "error": result.error, "robots": "allowed (fetch proceeded)" if result.status in ("ok", "not_modified") else "not confirmed; see error", "access": "unknown"}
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
                dates = [x.get("published_at") for x in parsed if x.get("published_at")]
                check.update({"parse": "ok", "items": len(parsed), "latest_date": max(dates, default="undated"), "metadata": {"titles": sum(bool(x.get("title")) for x in parsed), "authors": sum(bool(x.get("author")) for x in parsed), "dated": len(dates), "classified": sum(bool(x.get("section")) for x in parsed)}, "sample_titles": [x["title"] for x in parsed[:3]]})
                if not parsed:
                    check["parse"] = "valid response but no eligible items"
            except Exception as exc:
                check.update({"parse": "failed", "error": f"{type(exc).__name__}: {exc}"})
        row["checks"].append(check)
    evidence.append(row)
    print(json.dumps(row, ensure_ascii=False))
(root / "evidence.json").write_text(json.dumps({"checked_at": dt.datetime.now(dt.timezone.utc).isoformat(), "results": evidence}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
