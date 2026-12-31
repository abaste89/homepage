"""Build and validate a candidate in a new directory, never over the last good data."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import tempfile
from pathlib import Path

from aggregator.core import allowed_host, canonical_url, current_literary_issues, paris_six_am, parse_date, permitted_section
from aggregator.editorial import LIMITS, VERSION, stamp, verified_issues
from aggregator.run import ROOT, refresh

SECTIONS = ("politics", "culture", "literature")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def validate_snapshot(path: Path, config: dict, prior: Path | None = None) -> dict:
    catalog = {source["id"]: source for source in config["sources"]}
    doc = read_json(path / "items.json")
    if doc.get("schema_version") != 1 or not isinstance(doc.get("items"), list) or not doc["items"]:
        raise ValueError("missing or invalid item snapshot")
    by_id, visible_urls = {}, set()
    for row in doc["items"]:
        item_id, url = row.get("id"), row.get("url")
        spec = catalog.get(row.get("source_id"))
        if not item_id or item_id in by_id or not row.get("title") or not spec or not url or canonical_url(url) != url or not allowed_host(url, spec):
            raise ValueError(f"invalid item ID, title or publisher URL: {item_id}")
        if row.get("published_at") and not parse_date(row["published_at"]):
            raise ValueError(f"invalid publication date: {item_id}")
        if row.get("access") not in {"free", "restricted", "unknown"}:
            raise ValueError(f"invalid access state: {item_id}")
        if "description" in row and (not isinstance(row["description"], str) or len(row["description"]) > 500):
            raise ValueError(f"invalid publisher description: {item_id}")
        if section := row.get("section"):
            if not spec.get("enabled") or not permitted_section(spec, section) or url in visible_urls:
                raise ValueError(f"duplicate or disallowed feed assignment: {item_id}")
            visible_urls.add(url)
        by_id[item_id] = row
    if not visible_urls:
        raise ValueError("candidate lacks any classified articles")
    if prior:
        existing = read_json(prior / "items.json").get("items", [])
        lost = {row["id"] for row in existing} - by_id.keys()
        if lost:
            raise ValueError(f"candidate removed {len(lost)} archived item IDs")
    edition = read_json(path / "latest-edition.json")
    edition_id = dt.date.fromisoformat(edition["edition_id"])
    version = edition.get("selection_version")
    if version not in {"section-week-v4", "section-day-v1", "section-day-v2", "section-day-v3", VERSION}:
        raise ValueError("unknown edition version")
    if version == "section-week-v4" and edition_id.weekday() != 0:
        raise ValueError("legacy edition must use a Monday archive")
    if read_json(path / "editions" / f"{edition_id}.json") != edition:
        raise ValueError("latest edition does not match its dated archive")
    start, end = [parse_date(edition.get(field)) for field in ("window_start", "window_end")]
    if not start or not end or start >= end:
        raise ValueError("invalid edition window")
    if version != "section-week-v4" and end != paris_six_am(edition_id).isoformat().replace("+00:00", "Z"):
        raise ValueError("daily edition must close at 06:00 Paris")
    groups, reserves = edition["selected_by_section"], edition["reserves_by_section"]
    generated = parse_date(edition.get("generated_at"))
    if not generated:
        raise ValueError("missing edition generation time")
    state_path = path / "ingestion-state.json"
    state = read_json(state_path) if state_path.exists() else {}
    # The edition is deliberately stable across later polls. A newer verified
    # issue check must be judged at the candidate snapshot time, not at the
    # unchanged edition's original generation time.
    observed = parse_date(doc.get("generated_at"))
    if not observed:
        raise ValueError("missing snapshot generation time")
    issues = current_literary_issues(config["sources"], state,
                                     dt.datetime.fromisoformat(observed.replace("Z", "+00:00")))
    if set(groups) != set(SECTIONS) or set(reserves) != set(SECTIONS):
        raise ValueError("edition requires every section key")
    flattened = [item_id for section in SECTIONS for item_id in groups[section]]
    reserve_ids = [item_id for section in SECTIONS for item_id in reserves[section]]
    if (flattened != edition["selected_ids"] or reserve_ids != edition["reserve_ids"] or
            len(flattened + reserve_ids) != len(set(flattened + reserve_ids))):
        raise ValueError("flattened references or selection uniqueness failed")
    evidence = edition.get("issue_evidence_by_item", {})
    repeats = edition.get("adaptive_literature_repeats", {})
    if version == VERSION:
        undated_refs = {k for k in flattened + reserve_ids if not by_id.get(k, {}).get("published_at")}
        periods = {k: evidence[k]["period"] for k in flattened if k in evidence and "period" in evidence[k]}
        if not undated_refs <= set(evidence) <= set(flattened + reserve_ids) or periods != edition.get("issue_period_by_item"):
            raise ValueError("edition issue evidence does not match undated references")
        if not set(repeats) <= set(groups["literature"]) or any(
            type(note.get("days_since")) is not int or not 7 <= note["days_since"] < 30 or not note.get("reason")
            for note in repeats.values()
        ):
            raise ValueError("invalid adaptive literature repeat record")
    for section in SECTIONS:
        source_counts = {}
        if len(groups[section]) > 5:
            raise ValueError(f"too many edition items for {section}")
        for item_id in groups[section] + reserves[section]:
            row = by_id.get(item_id, {})
            day = parse_date(row.get("published_at"))
            issue = edition.get("issue_period_by_item", {}).get(item_id)
            current_issue = issues.get(row.get("source_id"), {})
            if version == VERSION:
                seen = parse_date(row.get("first_seen_at"))
                oldest = paris_six_am(edition_id - dt.timedelta(days=30 if section == "politics" else 180))
                older_than_limit = day and stamp(day) < oldest
                if row.get("section") != section or (seen and seen > generated) or (day and day >= end) or older_than_limit:
                    raise ValueError(f"stale or future edition reference: {item_id}")
                if item_id in evidence:
                    proof = evidence[item_id]
                    source = catalog[row["source_id"]]
                    sid = source["id"]
                    # Confirm the stamped proof against the publisher adapter's
                    # own route/period rules. If the recorded source check has
                    # not advanced, also require the original real TOC status.
                    accepted = state.get("sources", {}).get(sid, {})
                    latest_check = parse_date(accepted.get("followups_checked_at") or accepted.get("checked_at"))
                    checked = parse_date(proof.get("verified_at"))
                    limits = {"issue_months": LIMITS["issue_months"][1], "issue_verification_days": LIMITS["issue_verification_days"][1]}
                    if (not seen or not checked or not latest_check or latest_check < checked or
                        section == "politics" or row.get("issue_url") != proof.get("url")):
                        raise ValueError(f"invalid issue proof: {item_id}")
                    historical = {"status": "ok", "followups_checked_at": checked,
                                  "followups": [{"url": proof["url"], "result": "ok", "detail": "issue table of contents"}]}
                    # A later index outage can set status=error without touching
                    # the original successful TOC checks and their timestamp.
                    check_state = {**accepted, "status": "ok"} if latest_check == checked else historical
                    if verified_issues([source], {"sources": {sid: check_state}}, stamp(generated), limits).get(sid) != proof:
                        raise ValueError(f"invalid issue proof: {item_id}")
            elif (row.get("section") != section or (day and day >= end) or
                  (not day and not (section == "literature" and current_issue.get("period")
                                    and (item_id not in groups[section] or issue == current_issue["period"])
                                    and row.get("issue_url") == current_issue.get("url")))):
                raise ValueError(f"stale or future edition reference: {item_id}")
            if item_id in groups[section]:
                if ((version not in {"section-day-v2", "section-day-v3", VERSION} and row["source_id"] in source_counts)
                        or source_counts.get(row["source_id"], 0) >= 2
                        or (version != VERSION and section != "literature" and day < start)):
                    raise ValueError(f"selection violates diversity or recency: {item_id}")
                source_counts[row["source_id"]] = source_counts.get(row["source_id"], 0) + 1
        if version in {"section-day-v2", "section-day-v3", VERSION} and len(groups[section]) >= 3 and len(source_counts) < 2:
            raise ValueError(f"selection lacks publisher diversity: {section}")
    return {"items": len(by_id), "classified": len(visible_urls), "edition": str(edition_id),
            "selected": {section: len(groups[section]) for section in SECTIONS}}


def stage_snapshot(seed: Path, output: Path, config: dict, now: dt.datetime, *, offline: bool, scheduled: bool,
                   editorial_policy: dict | None = None) -> dict:
    seed, output = seed.resolve(), output.resolve()
    if output.exists() or output.is_relative_to(seed) or not (seed / "items.json").is_file():
        raise ValueError("output must be new and outside an existing seed snapshot")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="publication-candidate-", dir=output.parent) as temp:
        stage = Path(temp) / "data"
        shutil.copytree(seed, stage)
        built = refresh(config, stage, now, offline=offline, scheduled=scheduled, editorial_policy=editorial_policy)
        # Emit source errors before the candidate validation so failed builds
        # still have meaningful diagnostics in Actions logs.
        sources = built["ingest"].get("sources", {})
        attempted = built["ingest"].get("attempted", [])
        errors = {sid: s.get("error") for sid, s in sources.items() if s.get("status") == "error"}
        secondary = {sid: [check for check in s.get("followups", []) if check["result"] not in {"ok", "not_modified"}]
                     for sid, s in sources.items() if sid in attempted and s.get("followups_checked_at") == s.get("checked_at")}
        print(json.dumps({"attempted": attempted, "source_failures": {sid: error for sid, error in errors.items() if sid in attempted},
                          "retained_previous_failures": {sid: error for sid, error in errors.items() if sid not in attempted},
                          "followup_failures": {sid: checks for sid, checks in secondary.items() if checks}}))
        if attempted and all(sid in errors for sid in attempted):
            raise ValueError("every attempted source failed; keep last validated snapshot")
        verified = validate_snapshot(stage, config, seed)
        stage.rename(output)
    return verified


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="seed", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, required=True, help="new candidate snapshot directory")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--offline", action="store_true", help="exercise staging without making any network requests")
    modes.add_argument("--scheduled", action="store_true", help="honor polling cadence and daily 06:00 Paris gate")
    parser.add_argument("--editorial-candidate", action="store_true", help="opt into the review-only homepage editorial policy")
    args = parser.parse_args()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    try:
        config = read_json(ROOT / "sources.json")
        policy = read_json(ROOT / "editorial-policy.json") if args.editorial_candidate else None
        output = stage_snapshot(args.seed, args.output, config, now, offline=args.offline, scheduled=args.scheduled,
                                editorial_policy=policy)
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Candidate rejected; prior data untouched: {exc}\n")
    print(json.dumps(output))


if __name__ == "__main__":
    main()
