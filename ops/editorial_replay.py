"""Read-only comparison against versioned publisher metadata; no publisher requests."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import statistics
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aggregator.core import current_literary_issues, paris_local, paris_six_am, select_edition  # noqa: E402
from aggregator.editorial import (SECTIONS, base_rank, compose, evidence, repeat_gap, stamp,  # noqa: E402
                                  validate_policy, verified_issues)
from aggregator.relevance import compile_profile, editorial_fit, score_item  # noqa: E402
from aggregator.run import rotation_before  # noqa: E402
from aggregator.snapshot import read_json, stage_snapshot  # noqa: E402
from ops.build_publication_site import stage_site  # noqa: E402

PIN = "025d51a8354fd564922d449ba80ce28ff3530582"
START = dt.date(2026, 12, 29)
PROPOSED = dt.date(2026, 12, 31)
NAMES = ("Production v3", "Broader windows only", "Revised v4")


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def doc(rev, path):
    return json.loads(git("show", f"{rev}:data/{path}.json"))


def versions():
    return [(stamp(date), rev) for rev, date in (line.split() for line in git(
        "log", "--format=%H %cI", PIN, "--", "data/items.json", "data/ingestion-state.json"
    ).decode().splitlines())]


def view(rev, day, now):
    rows = doc(rev, "items")["items"]
    # Proven by Git snapshot AND item discovery timestamp (never infer first
    # availability from a recent publication timestamp).
    return ([row for row in rows if stamp(row.get("first_seen_at")) and stamp(row["first_seen_at"]) <= now
             and (not row.get("published_at") or stamp(row["published_at"]) < paris_six_am(day))],
            doc(rev, "ingestion-state"))


def copy_snapshot(rev, target):
    for raw in git("ls-tree", "-r", "--name-only", rev, "data").decode().splitlines():
        path = target / Path(raw).relative_to("data")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(git("show", f"{rev}:{raw}"))


def at(day):
    return paris_six_am(day) + dt.timedelta(minutes=17)


def history_at(rev, day, rows):
    with tempfile.TemporaryDirectory() as temp:
        data = Path(temp)
        for raw in git("ls-tree", "-r", "--name-only", rev, "data/editions").decode().splitlines():
            path = data / Path(raw).relative_to("data")
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(git("show", f"{rev}:{raw}"))
        return rotation_before(doc(rev, "selection-history"), data, {row["id"]: row for row in rows}, day.isoformat(), days=180)


def choose(mode, rows, history, state, day, sources, profile, policy):
    now = at(day)
    if mode == 2:
        return compose(rows, history, now, profile, policy, verified_issues(sources, state, now, policy))
    old_history = {**history, "last_featured_items": {key: value for key, value in history["last_featured_items"].items()
                                                       if repeat_gap(history, key, day) <= 21}}
    window = {"culture": policy["culture_days"], "literature": policy["literature_days"],
              "politics": policy["politics_analysis_days"]} if mode else None
    old = select_edition(rows, old_history, now, current_issues=current_literary_issues(sources, state, now),
                         interest_profile=profile, replay_windows=window)
    return old, {}, {}, {}


def remember(history, edition, rows):
    by_id = {row["id"]: row for row in rows}
    for key in edition["selected_ids"]:
        row = by_id[key]
        history["last_featured_items"][key] = edition["edition_id"]
        history["last_featured"].setdefault(row["section"], {})[row["source_id"]] = edition["edition_id"]


def label(row):
    return f"{row['source']} — [{row['title'].replace('|', '¦')}]({row['url']})"


def explain(candidate, detail, day):
    ev = candidate.evidence
    route = (candidate.issue['label'] + ', undated article' if candidate.issue else
             f"{(day - paris_local(stamp(candidate.row['published_at'])).date()).days} days since Paris publication day")
    evidence_text = ", ".join(dict.fromkeys((*ev.matches, *ev.cues)))
    text = f"{detail['role']}; {route}; {ev.editorial}"
    if evidence_text:
        text += f"; metadata signals: {evidence_text}"
    if ev.rooted >= 1.5 and detail["role"] == "collective":
        text += "; collective actors/actions in publisher metadata"
    if ev.development and detail["role"] == "development":
        text += "; current-event cues"
    return text


def replay(start, n, revs, sources, profile, policy, lines):
    vocab = compile_profile(profile)
    histories = [None] * 3
    results = [[[] for _ in SECTIONS] for _ in NAMES]
    lines.extend([f"## Seven-day comparison starting {start}", "", "Selection annotations: Paris calendar age (not discovery age), followed by the same v4 metadata-form proxy in all columns. Undated means issue-backed, not zero days old.", ""])
    for offset in range(n):
        day = start + dt.timedelta(days=offset)
        rev = next((rev for instant, rev in revs if instant <= at(day)), None)
        lines.extend([f"### {day} · {'snapshot `' + rev[:8] + '`' if rev else 'no verified pre-cutoff snapshot'}", ""])
        if not rev:
            lines.append("No evidence-backed recommendations in any configuration (no backfilling from later discovery).\n")
            continue
        rows, state = view(rev, day, at(day))
        by_id = {row["id"]: row for row in rows}
        editions = []
        for mode, name in enumerate(NAMES):
            if histories[mode] is None:
                histories[mode] = history_at(rev, day, rows)
            edition, _, _, _ = choose(mode, rows, histories[mode], state, day, sources, profile, policy)
            editions.append(edition)
            for i, section in enumerate(SECTIONS):
                daily = []
                for key in edition["selected_by_section"][section]:
                    row = by_id[key]
                    ev = evidence(row, profile, vocab)
                    pub = stamp(row.get("published_at"))
                    age = (day - paris_local(pub).date()).days if pub else None
                    daily.append((key, row["source_id"], age, ev, repeat_gap(histories[mode], key, day)))
                results[mode][i].append(daily)
            remember(histories[mode], edition, rows)
        lines.extend(["| Slot | " + " | ".join(NAMES) + " |", "|---|---|---|---|"])
        for i, section in enumerate(SECTIONS):
            for place in range(4):
                cells = []
                for mode in range(3):
                    picks = results[mode][i][-1]
                    if place >= len(picks):
                        cells.append("—")
                        continue
                    key, _, age, ev, gap = picks[place]
                    mark = f", repeated after {gap}d" if gap is not None else ""
                    cells.append(f"{label(by_id[key])} ({str(age) + 'd' if age is not None else 'undated'}; {ev.editorial}{mark})")
                lines.append(f"| {section.title()} {place+1} | " + " | ".join(cells) + " |")
        lines.append("")
    lines.extend(["### Metrics", "", "Families use the same metadata evidence model for all configurations; no matches are inferred from unlabelled literature. Repeats include known archival exposure and earlier simulated picks. Source count is unique over the run, then mean per evidence-backed day (including empty sections). Age is median / maximum among dated picks.", "",
                  "| Configuration / section | Filled / possible | Sources run / daily | Families run / daily; top family | Repeats | Dated age; undated count | Forms |", "|---|---:|---|---|---:|---|---|"])
    for mode, name in enumerate(NAMES):
        for j, section in enumerate(SECTIONS):
            days = results[mode][j]
            picks = [row for day in days for row in day]
            ages = [age for _, _, age, _, _ in picks if age is not None]
            topics = Counter(t for _, _, _, ev, _ in picks for t in ev.families)
            forms = Counter(ev.editorial for _, _, _, ev, _ in picks)
            common = ', '.join(f'{key} ({value})' for key, value in topics.most_common(2)) or 'none verified'
            sources_per_day = sum(len({x[1] for x in day}) for day in days) / max(1, len(days))
            topics_per_day = sum(len({t for x in day for t in x[3].families}) for day in days) / max(1, len(days))
            repeat = sum(gap is not None for *_, gap in picks)
            age_str = f'{statistics.median(ages):g} / {max(ages)}d' if ages else '—'
            lines.append(f"| {name} / {section} | {len(picks)}/{n*4} | {len({x[1] for x in picks})} / {sources_per_day:.1f} | {len(topics)} / {topics_per_day:.1f}; {common} | {repeat} | {age_str}; {len(picks)-len(ages)} undated | " + (', '.join(f'{key}: {value}' for key, value in sorted(forms.items())) or '—') + ' |')
    lines.append("")
    return results


def main(output, site):
    cfg = read_json(ROOT / "aggregator/sources.json")
    sources = cfg["sources"]
    profile = read_json(ROOT / "aggregator/interest-profile.json")
    policy = validate_policy(read_json(ROOT / "aggregator/editorial-policy.json"), {s["id"] for s in sources})
    revs = versions()
    day = PROPOSED
    rows, state = view(PIN, day, at(day))
    by_id = {row["id"]: row for row in rows}
    history = history_at(PIN, day, rows)
    runs = [choose(mode, rows, history, state, day, sources, profile, policy) for mode in range(3)]
    edited, candidates, excluded, details = runs[2]
    lines = ["# Editorial calibration: review candidate, not deployed", "",
             f"Pinned durable input `{PIN}`. Actual prior archive exposure retained. The next-edition proposal is for **{day}, 06:17 Paris** on the last verified snapshot, without assuming any future poll succeeds. No external content fetch, no inferred article dates and no publication changes.", "",
             "## Proposed next edition", "", "The three columns share exactly the same known input and historical exposure. The windows-only control widens dated pools to Culture 90 / Literature 150 / Politics 30 days, keeps production's score, selection stages, 21-day exclusions and literary TOC logic, and does not add the new verified Culture TOCs or strong-only older fallback. This isolates widening dates from the additional ranking and issue-policy changes.", "",
             "| Slot | Production v3 | Broader dates only | Revised candidate (with rationale) |", "|---|---|---|---|"]
    for section in SECTIONS:
        for i in range(4):
            cells = []
            for mode, (edition, _, _, _) in enumerate(runs):
                picks = edition["selected_by_section"][section]
                key = picks[i] if i < len(picks) else None
                text = label(by_id[key]) if key else "—"
                if mode == 2 and key:
                    text += " — " + explain(candidates[key], details[key], day)
                cells.append(text)
            lines.append(f"| {section.title()} {i+1} | " + " | ".join(cells) + " |")
    lines.extend(["", "## Calibration fixture ranks", "", "Baseline rank is v3 thematic + old form prior, among eligible Culture works before the sequencing stages. Revised rank is base intellectual rank (including the modest publisher/access priors) before rotation, slot bonuses and diversity. The merit column excludes recency, access and source bias and can be compared even for undated, excluded examples. Ranks are not claims about the article body.", "",
                  "| Feedback / title | v3 score / rank | Broad score / rank | v4 merit / rank | Evidence or exclusion |", "|---|---|---|---|---|"])
    vocab = compile_profile(profile)
    culture = [row for row in rows if row.get("section") == "culture"]
    old_scores = {r["id"]: editorial_fit(r, score_item(r, profile, compiled=vocab)).value for r in culture}
    ranks = []
    for days in (7, policy["culture_days"]):
        start = paris_six_am(day - dt.timedelta(days=days))
        ranked = sorted((r["id"] for r in culture if stamp(r.get("published_at")) and stamp(r["published_at"]) >= start
                         and repeat_gap(history, r["id"], day) is None), key=lambda k: (-old_scores[k], k))
        ranks.append({key: f"{rank}/{len(ranked)}" for rank, key in enumerate(ranked, 1)})
    ordered = sorted((key for key, item in candidates.items() if item.row["section"] == "culture"
                      and repeat_gap(history, key, day) is None), key=lambda k: (-base_rank(candidates[k], "intellectual"), k))
    new_ranks = {key: f"{rank}/{len(ordered)}" for rank, key in enumerate(ordered, 1)}
    fixtures = read_json(ROOT / "ops/editorial-fixtures.json")
    for feedback, key in fixtures:
        row = by_id[key]
        ev = evidence(row, profile, vocab)
        reason = excluded.get(key, "eligible but not selected in this edition" if key not in edited["selected_ids"] else "SELECTED")
        if ev.matches or ev.cues:
            reason += "; " + ", ".join((*ev.matches, *ev.cues))
        elif ev.penalty:
            reason += f"; {ev.editorial} penalty −{ev.penalty:g}"
        else:
            reason += "; insufficient specific metadata"
        lines.append(f"| {feedback}: {label(row)} | {old_scores[key]:g} / {ranks[0].get(key, 'ineligible')} | {old_scores[key]:g} / {ranks[1].get(key, 'ineligible')} | {ev.merit:g} / {new_ranks.get(key, 'ineligible')} | {reason} |")
    lines.extend(["", "The Brooklyn Rail listing preserved both examples without exact dates or independently verified TOC membership. A URL path alone does not establish a release date or issue check. Grey Room's verified latest numbered TOC does establish eligibility, but supplies no calendar publication age.", "",
                  "## Availability limits", "", "The durable branch begins on 28 December; its prior snapshots carry no usable evidence for the 06:17 runs on 24–28 December. The first run below is strictly retrospective. The second runs over seven evidence-backed days starting 29 December: 29–30 use commits available by that morning; later days are rolling frozen-catalogue projections, not seven days of observed live experience. At each step each selector updates **its own** rotation history; it does not borrow a competing selector's future exposures. The proposed next edition instead starts from the actual 28/30 archived exposures. Dates are screened at 06:00 Paris and first observation at 06:17 Paris; the latest available commit provides metadata as it existed then, including TOC state.", ""])
    replay(dt.date(2026, 12, 24), 7, revs, sources, profile, policy, lines)
    results = replay(START, 7, revs, sources, profile, policy, lines)
    lines.extend(["### Calibration reach over the evidence-backed run", "", "| Fixture | Production | Broader dates | Revised |", "|---|---:|---:|---:|"])
    for _, key in fixtures:
        counts = [sum(pick[0] == key for daily in mode[1] for pick in daily) for mode in results]
        lines.append(f"| {label(by_id[key])} | " + " | ".join(map(str, counts)) + " |")
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if site:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            seed = root / "seed"
            copy_snapshot(PIN, seed)
            staged = root / "candidate"
            stage_snapshot(seed, staged, cfg, at(day), offline=True, scheduled=False, editorial_policy=policy)
            stage = read_json(staged / "latest-edition.json")
            if stage["selected_ids"] != edited["selected_ids"]:
                raise ValueError("staged site does not match the reviewed replay")
            print(stage_site(staged, site))
    print(f"Wrote {output}; proposed slots: {len(edited['selected_ids'])}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--site", type=Path, help="optional new offline public site directory")
    args = parser.parse_args()
    main(args.output, args.site)
