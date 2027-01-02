"""Refresh publisher metadata and generate the current deterministic Paris daily edition."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path

from aggregator.core import _atomic_json, apply_publication_policy, current_literary_issues, edition_day, ingest, paris_local, paris_six_am, parse_date, select_edition, source_scope_signature
from aggregator.editorial import VERSION, compose, iso, validate_policy, verified_issues

ROOT = Path(__file__).parent


def daily_refresh_due(now: dt.datetime) -> bool:
    """Keep yesterday's edition until 06:00 Paris, then catch up if late."""
    return paris_local(now).hour >= 6


def references_current(edition: dict, by_id: dict, issues: dict | None = None) -> bool:
    end = edition.get("window_end")
    issues = issues or {}
    if not end:
        return False
    for key in ("selected_by_section", "reserves_by_section"):
        for section, ids in edition.get(key, {}).items():
            for item_id in ids:
                item = by_id.get(item_id, {})
                day = parse_date(item.get("published_at"))
                if item.get("section") != section or (day and day >= end):
                    return False
                if edition.get("selection_version") == VERSION:
                    proof = edition.get("issue_evidence_by_item", {}).get(item_id)
                    if proof and item.get("issue_url") != proof.get("url"):
                        return False
                    if not day and (section not in ("culture", "literature") or not proof or not proof.get("url")):
                        return False
                    if day:
                        oldest = dt.date.fromisoformat(edition["edition_id"]) - dt.timedelta(days=30 if section == "politics" else 180)
                        if day < iso(paris_six_am(oldest)):
                            return False
                elif not day and (section != "literature" or item.get("issue_url") != issues.get(item.get("source_id"), {}).get("url")):
                    return False
    return True


def rotation_before(history: dict, data: Path, by_id: dict, edition_id: str, *, days: int = 21) -> dict:
    # Historic weekly archives and daily archives share one exposure history.
    cutoff = (dt.date.fromisoformat(edition_id) - dt.timedelta(days=days)).isoformat()
    previous = {
        "last_featured": {section: {source: seen_day for source, seen_day in featured.items() if seen_day < edition_id}
                          for section, featured in history.get("last_featured", {}).items()},
        "last_featured_items": {key: seen_day for key, seen_day in history.get("last_featured_items", {}).items()
                                if cutoff <= seen_day < edition_id},
    }
    for path in sorted((data / "editions").glob("????-??-??.json")):
        if not cutoff <= path.stem < edition_id:
            continue
        archive = json.loads(path.read_text(encoding="utf-8"))
        for item_id in archive.get("selected_ids", []):
            previous["last_featured_items"][item_id] = max(path.stem, previous["last_featured_items"].get(item_id, ""))
            item = by_id.get(item_id, {})
            if item.get("section") and item.get("source_id"):
                features = previous["last_featured"].setdefault(item["section"], {})
                features[item["source_id"]] = max(path.stem, features.get(item["source_id"], ""))
    return previous


def refresh(config: dict, data: Path, now: dt.datetime, *, offline: bool = False,
            only_sources: set[str] | None = None, scheduled: bool = False,
            editorial_policy: dict | None = None) -> dict:
    if editorial_policy is not None:
        validate_policy(editorial_policy, {source["id"] for source in config["sources"]})
    items_path = data / "items.json"
    # Due-only catch-up runs must not poll publishers or rewrite an edition
    # already validated/persisted for this day, even after a failed Pages deploy.
    # An explicit non-scheduled release retains the existing migration path.
    latest_path = data / "latest-edition.json"
    if scheduled and only_sources is None and latest_path.exists():
        saved = json.loads(latest_path.read_text(encoding="utf-8"))
        expected = VERSION if editorial_policy is not None else "section-day-v3"
        if saved.get("edition_id") == edition_day(now).isoformat() and saved.get("selection_version") == expected:
            return {"ingest": {"attempted": [], "reused_daily_snapshot": True}, "edition": saved}
    if offline:
        items_doc = json.loads(items_path.read_text(encoding="utf-8"))
        items_doc["items"] = apply_publication_policy(items_doc["items"], config["sources"])
        items_doc["generated_at"] = now.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        _atomic_json(items_path, items_doc)
        summary = {"items": len(items_doc["items"]), "offline": True}
    else:
        summary = ingest(config, data, now, only_sources=only_sources, due_only=scheduled)
        items_doc = json.loads(items_path.read_text(encoding="utf-8"))
    latest_path = data / "latest-edition.json"
    if not daily_refresh_due(now) and latest_path.exists():
        return {"ingest": summary, "edition": json.loads(latest_path.read_text(encoding="utf-8")), "edition_deferred": True}
    history_path = data / "selection-history.json"
    history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else {"last_featured": {}}
    day = edition_day(now).isoformat()
    edition_path = data / "editions" / f"{day}.json"
    edition = json.loads(edition_path.read_text(encoding="utf-8")) if edition_path.exists() else None
    # Ordinary ingestion does not reshuffle an edition. A change in eligibility
    # regenerates it, so cached/retained items don't keep obsolete sections.
    scope_signature = source_scope_signature(config["sources"])
    interest_profile = json.loads((ROOT / "interest-profile.json").read_text(encoding="utf-8"))
    signature_input = [interest_profile, editorial_policy] if editorial_policy is not None else interest_profile
    profile_signature = hashlib.sha256(json.dumps(signature_input, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:20]
    by_id = {item["id"]: item for item in items_doc["items"]}
    state_path = data / "ingestion-state.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    issues = current_literary_issues(config["sources"], state, now)
    issue_enriched = False
    for item in items_doc["items"]:
        issue = issues.get(item.get("source_id"), {})
        if item.get("section") == "literature" and item.get("issue_url") == issue.get("url") and item.get("issue_period") != issue.get("period"):
            item["issue_period"] = issue["period"]
            issue_enriched = True
    if issue_enriched:
        _atomic_json(items_path, items_doc)
    version = VERSION if editorial_policy is not None else "section-day-v3"
    if (not edition or edition.get("selection_version") != version
            or edition.get("source_scope_signature") != scope_signature
            or edition.get("interest_profile_signature") != profile_signature
            or not references_current(edition, by_id, issues)):
        # The edition being replaced is not prior exposure for its own rotation.
        previous = rotation_before(history, data, by_id, day, days=180 if editorial_policy is not None else 21)
        if edition and edition.get("selection_version") == "section-week-v4":
            # Migration can occur on Monday itself: keep the original archive
            # and count its already-visible works as exposure on this day.
            (data / "legacy-weekly").mkdir(parents=True, exist_ok=True)
            _atomic_json(data / "legacy-weekly" / f"{day}.json", edition)
            for item_id in edition.get("selected_ids", []):
                previous["last_featured_items"][item_id] = day
                item = by_id.get(item_id, {})
                if item.get("source_id") and item.get("section"):
                    previous["last_featured"].setdefault(item["section"], {})[item["source_id"]] = day
        if editorial_policy is not None:
            evidence = verified_issues(config["sources"], state, now, editorial_policy)
            edition, _, _, _ = compose(by_id.values(), previous, now, interest_profile, editorial_policy, evidence)
        else:
            edition = select_edition(by_id.values(), previous, now, current_issues=issues, interest_profile=interest_profile)
            edition["issue_period_by_item"] = {
                item_id: issues[by_id[item_id]["source_id"]]["period"] for item_id in edition["selected_ids"]
                if by_id[item_id].get("issue_url") == issues.get(by_id[item_id]["source_id"], {}).get("url")
                and not by_id[item_id].get("published_at")
            }
        edition["source_scope_signature"] = scope_signature
        edition["interest_profile_signature"] = profile_signature
        edition_path.parent.mkdir(parents=True, exist_ok=True)
        _atomic_json(edition_path, edition)
        for item_id in edition["selected_ids"]:
            item = by_id[item_id]
            previous["last_featured"].setdefault(item["section"], {})[item["source_id"]] = day
            previous["last_featured_items"][item_id] = day
        _atomic_json(history_path, previous)
    _atomic_json(latest_path, edition)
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
