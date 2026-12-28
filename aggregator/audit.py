"""Produce a reproducible source inventory from the register, evidence and live snapshot."""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

ROOT = Path(__file__).parent


def build_audit(root: Path = ROOT) -> str:
    def load(name):
        return json.loads((root / name).read_text(encoding="utf-8"))

    register = load("source-register.json")["sources"]
    catalog = {s["id"]: s for s in load("sources.json")["sources"]}
    evidence = {e["id"]: e for e in load("evidence.json")["results"]}
    state = load("data/ingestion-state.json")["sources"]
    decisions = load("audit-notes.json")
    items = load("data/items.json")["items"]
    visible = [r for r in items if r.get("section")]
    by_section = collections.Counter(r["section"] for r in visible)
    by_pub = collections.defaultdict(list)
    for row in visible:
        by_pub[row["source_id"]].append(row)
    report = collections.defaultdict(list)
    excluded = {"inactive", "deferred_other_works"}
    for reg in register:
        key = reg["id"]
        spec, live, note = catalog[key], state.get(key, {}), decisions.get(key, {})
        check_rows = evidence.get(key, {}).get("checks", [])
        observed = [r for r in check_rows if r.get("result") == "ok" and r.get("items")]
        hit = next((r for r in observed if r.get("final_url") == live.get("verified_url")), observed[0] if observed else {})
        endpoint = live.get("verified_url") or hit.get("final_url") or (check_rows[0].get("url") if check_rows else None)
        permissions = spec["permitted_sections"]
        if reg["state"] in excluded or not permissions or note.get("out_of_scope"):
            group = "Not in the active queue"
        elif spec.get("enabled") and by_pub[key] and live.get("verified_url"):
            group = "Integrated"
        elif check_rows or note.get("attempted"):
            group = "Attempted, not integrated"
        else:
            group = "Approved scope, not yet attempted"
        pubs = by_pub[key]
        dated = [r["published_at"][:10] for r in pubs if r.get("published_at")]
        author = sum(bool(r.get("author")) for r in pubs)
        access = collections.Counter(r.get("access", "unknown") for r in pubs)
        access_display = ", ".join(f"{k} {v}" for k, v in sorted(access.items())) or "—"
        metadata = f"{len(pubs)} titles/links; {author} bylines; {len(dated)} dated" if pubs else "—"
        if dated:
            metadata += f" (latest {max(dated)})"
        diagnosis = note.get("note") or ("; ".join(str(r.get("error") or r.get("parse") or r.get("result")) for r in check_rows) if group.startswith("Attempted") else "")
        if not diagnosis and group == "Not in the active queue":
            diagnosis = reg["retrieval"].get("notes") or reg["state"]
        if not diagnosis:
            diagnosis = reg["retrieval"].get("notes") or "—"
        if live.get("status") == "error" and group == "Integrated":
            diagnosis = f"Last refresh failed (cached items retained): {live.get('error')}. {diagnosis}"
        fmt = lambda value: str(value).replace("|", "\\|").replace("\n", " ")
        link = f"[{spec['adapter']}]({endpoint})" if endpoint else spec["adapter"]
        report[group].append("| " + " | ".join(map(fmt, (reg["name"], ", ".join(permissions) or "—", link, metadata, access_display, diagnosis))) + " |")
    groups = ("Integrated", "Attempted, not integrated", "Approved scope, not yet attempted", "Not in the active queue")
    total = len(register)
    outside = len(report[groups[-1]])
    lines = ["# Publication source audit", "", "Generated from the local catalog, source register, live evidence and static data using `python -m aggregator.audit`.", "",
             f"**{len(report['Integrated'])}/{total - outside} eligible active publications contribute classified items.** {total} registered; {outside} outside the active queue. "
             "Eligibility is scope approval, not a register-state change. 'Integrated' means an enabled, live-verified endpoint with classified data; issue-only pointers and empty/broken feeds do not count. Older working archives are identified separately in the notes.", "",
             "| Section | Items | Contributing publications |", "| --- | ---: | ---: |"]
    for section in ("politics", "culture", "literature"):
        lines.append(f"| {section.title()} | {by_section[section]} | {len({r['source_id'] for r in visible if r['section'] == section})} |")
    lines += ["", f"{len(items) - len(visible)} unclassified archived records are not displayed. Publications spanning multiple sections count once in the overall total. Dated counts reflect publisher metadata, not discovery time; unknown access is not presumed free."]
    for group in groups:
        lines.extend(["", f"## {group} ({len(report[group])})", ""])
        if report[group]:
            lines.extend(["| Publication | Permitted sections | Last verified or checked endpoint | Usable snapshot metadata | Access | Limitations / next step |", "| --- | --- | --- | --- | --- | --- |", *report[group]])
        else:
            lines.append("None.")
    return "\n".join(lines) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "SOURCE-AUDIT.md")
    args = parser.parse_args()
    args.output.write_text(build_audit(), encoding="utf-8")


if __name__ == "__main__":
    main()
