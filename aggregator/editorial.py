"""Homepage-only editorial eligibility, evidence and deterministic composition."""
from __future__ import annotations

import calendar
import datetime as dt
import hashlib
import math
import re
import urllib.parse
from collections import Counter
from dataclasses import dataclass

from aggregator.core import allowed_host, edition_day, paris_six_am, parse_date
from aggregator.relevance import (ANALYSIS_LABELS, GRASSROOTS, COMMON, compile_profile,
                                 editorial_fit, score_item, words)

VERSION = "section-day-v4"
SECTIONS = ("politics", "culture", "literature")
UTC = dt.timezone.utc
LIMITS = {"culture_days": (30, 120), "culture_fallback_days": (90, 180),
          "literature_days": (30, 180), "politics_news_days": (3, 14),
          "politics_analysis_days": (14, 30), "issue_months": (1, 6),
          "issue_verification_days": (7, 45), "avoid_repeat_days": (7, 30),
          "literature_min_repeat_days": (7, 21), "culture_fallback_merit": (3, 12)}


def validate_policy(policy, source_ids):
    if set(policy) != {*LIMITS, "publication_preferences"}:
        raise ValueError("unexpected editorial policy keys")
    for key, (low, high) in LIMITS.items():
        value = policy[key]
        if type(value) not in ((int, float) if key == "culture_fallback_merit" else (int,)) or not low <= value <= high:
            raise ValueError(f"editorial policy {key} must be in [{low}, {high}]")
    for low, high in (("culture_days", "culture_fallback_days"), ("politics_news_days", "politics_analysis_days"),
                      ("literature_min_repeat_days", "avoid_repeat_days")):
        if policy[low] > policy[high]:
            raise ValueError(f"{low} exceeds {high}")
    prefs = policy["publication_preferences"]
    if not isinstance(prefs, dict) or any(source not in source_ids or type(value) not in (int, float)
                                          or not 0 <= value <= 1 for source, value in prefs.items()):
        raise ValueError("publication preferences require registered source IDs and weights in [0, 1]")
    return policy


def stamp(value):
    normalized = parse_date(value)
    return dt.datetime.fromisoformat(normalized) if normalized else None


def iso(value):
    return value.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def verified_issues(sources, state, now, policy):
    """Use recorded, successful latest-TOC checks; never turn a period into an article date."""
    day = edition_day(now)
    result = {}
    for source in sources:
        sid = source["id"]
        spec = source.get("issue", {})
        if not source.get("enabled") or source.get("adapter") != "issue_contents":
            continue
        status = state.get("sources", {}).get(sid, {})
        checked = status.get("followups_checked_at") or status.get("checked_at")
        instant = stamp(checked)
        if status.get("status") != "ok" or not instant or not dt.timedelta(0) <= now - instant <= dt.timedelta(days=policy["issue_verification_days"]):
            continue
        route = spec.get("path_regex") or spec.get("period_regex") or r"(?!)"
        for check in status.get("followups", []):
            url = check.get("url", "")
            path = urllib.parse.urlsplit(url).path
            match = re.fullmatch(route, path, re.I)
            if not match or not allowed_host(url, source):
                continue
            # retrieve_items records TOC checks newest first, including failed
            # checks whose detail is an error message rather than the TOC label.
            if check.get("result") != "ok" or check.get("detail") != "issue table of contents":
                break
            if pattern := spec.get("period_regex"):
                period = re.fullmatch(pattern, path, re.I)
                if period:
                    try:
                        month = list(calendar.month_name).index(period.group("month").capitalize())
                        year = int(period.group("year"))
                    except (ValueError, IndexError):
                        break
                    if 0 <= (day.year - year) * 12 + day.month - month < policy["issue_months"]:
                        label = f"{year:04d}-{month:02d}"
                        result[sid] = {"url": url, "period": label, "label": label, "verified_at": checked}
            elif "culture" in source.get("permitted_sections", []) and match.groups() and all(
                part and part.isdecimal() for part in match.groups()
            ):
                result[sid] = {"url": url, "label": "Issue " + "/".join(match.groups()), "verified_at": checked}
            break
    return result


# Broad evidence axes, shared across sources; equal strength per axis. These are
# not an alternate interest dictionary: they recognize concrete editorial framing
# and bridge otherwise independent signals, e.g. ecology × technical systems.
AXES = {
    "ecology_elements": ("ecolog", "environment", "pollut", "geolog", "climat", "habitat", "extracti"),
    "media_technology": ("comput", "automat", "algorithm", "cyber", "digital", "informat", "simulat"),
    "experimental_arts": ("aesthet", "estheti", "cinema", "choreograph", "sculptur", "poetic", "artist", "experimenta"),
    "philosophy_theory": ("epistem", "ontolog", "philosoph", "metaphys", "kantian", "phenomenolog", "dialectic", "semioti"),
    "space_enclosure": ("urban", "architectur", "domestic", "spatial", "topolog", "territori"),
    "perception_experience": ("percept", "sensori", "embod", "sensoriel", "imagina", "affect"),
    "religion_ritual": ("afterlife", "ritual", "cosmolog", "mytholog", "theolog", "folklor"),
    "social_material_history": ("archaeolog", "archeolog", "ethnograph", "anthropolog", "medieval", "vernacular", "industrial"),
    "structural_politics": ("capitalis", "anticolon", "privatis", "privatiz", "austerit", "imperialis", "exploitat"),
}
WEAK_AXES = {"artist", "digital", "urban", "domestic", "industrial", "climat", "informat", "imagina"}
ANALYTIC = {"argument", "argues", "examines", "critique", "criticism", "analyse", "analysis", "enquete",
            "reconsidering", "rethinking", "epistemology", "aesthetics", "esthetique", "ontology", "ontologie", "dialectics"}
ACTION = set("strike strikes striking walkout picket rally march blockade organize organise organisent greve grevistes mobilisent manifestation protest protests protesting protestent eviction evictions expelled occupy occupation".split())
DEVELOPMENT = set("passes passed votes vote election elections court ruling rules judge bans ban law ceasefire raids arrests killed strike strikes attack attacks announced announces adopte loi tribunal greve scrutin frappe sanctions sanction bill resigns".split())


def genre(row):
    labels = [" ".join(words(x)) for x in [row.get("kind") or "", *(row.get("publisher_categories") or [])]]
    for label, names in (
        ("hybrid", {"hybrid", "hybrid writing", "hybride"}),
        ("creative nonfiction", {"creative nonfiction", "creative non fiction", "nonfiction", "non fiction", "memoir", "memoire"}),
        ("poetry", {"poetry", "poem", "poems", "poesie"}),
        ("fiction", {"fiction", "fiction drama", "fiction and drama", "short story", "short fiction", "nouvelle"}),
    ):
        if names.intersection(labels):
            return label
    return "unlabelled literary work"


@dataclass(frozen=True)
class Evidence:
    theme: float
    specificity: float
    form: float
    penalty: float
    families: tuple
    matches: tuple
    cues: tuple
    editorial: str
    rooted: float
    development: float

    @property
    def merit(self):
        return self.theme + self.specificity + self.form - self.penalty


def evidence(row, profile, vocabulary):
    title, synopsis = words(row.get("title") or ""), words(row.get("description") or "")
    body = set(title + synopsis)
    kind = set(words(row.get("kind") or ""))
    cats = {term for label in row.get("publisher_categories") or [] for term in words(label)}
    thematic = score_item(row, profile, compiled=vocabulary)
    # Compare tag-independent evidence so piles of broad publisher labels do
    # not simulate independent intellectual axes. Compress both long summaries
    # and long vocabularies, and make the marginal gain per repeated term small.
    independent = score_item({**row, "publisher_categories": []}, profile, compiled=vocabulary) if cats else thematic
    hits = {term for term in independent.matches if not (set(term.split()) <= COMMON)}
    concrete = {axis: {tok for tok in body if tok.startswith(prefixes)} for axis, prefixes in AXES.items()}
    concrete = {axis: terms for axis, terms in concrete.items() if terms}
    strong = {axis for axis, terms in concrete.items() if any(not any(t.startswith(p) for p in WEAK_AXES) for t in terms)}
    families = set(independent.families) | strong
    # Cross-field corroboration and independently named concepts; a single word
    # matching two families, or repeated text, is not an intersection.
    unique = set().union(*(terms for axis, terms in concrete.items() if axis in strong))
    intersections = min(max(0, len(families) - 1), max(0, len(hits | unique) - 1), 3)
    specificity = 0.65 * intersections + min(0.65, 0.2 * sum(" " in h for h in hits))
    theme = min(5.5, 1.65 * math.log1p(independent.value)) + min(0.55, max(0, thematic.value - independent.value) * .14)
    theme += min(2, 0.65 * len(strong) + 0.2 * len(concrete.keys() - strong))
    framing = body & ANALYTIC
    labelled = (kind | cats) & ANALYSIS_LABELS
    survey = bool(re.search(r"(?:^|:)\s*(?:an? |the |une? |l['’])?(?:brief |short |illustrated )?(?:history of|overview of|introduction to|histoire de|introduction a)\b",
                            " ".join(words(row.get("title") or "")) if ':' not in (row.get("title") or "")
                            else ':'.join(" ".join(words(part)) for part in row["title"].split(':'))))
    # A survey is neither banned nor presumed analysis solely because of its
    # framing. Specific independently evidenced criticism can offset the prior.
    survey_penalty = 1.8 if survey and not (framing or len(strong) >= 2 or len(hits) >= 2) else 0
    form = min(2.5, 0.65 * bool(framing) + 1.0 * bool(labelled) + 0.8 * (len(strong) >= 2)
               + 0.55 * (len(strong) >= 1 and len(title) >= 7) + 0.65 * (len(families) >= 2))
    fit = editorial_fit(row, thematic)
    penalty = fit.announcement_penalty * 1.4 + survey_penalty
    editorial = ("routine/promotion" if fit.announcement_penalty else "broad survey" if survey_penalty else
                 "criticism/analysis signals" if form >= 1.25 or labelled else "form unverified")
    rooted = (1.55 * bool(body & GRASSROOTS) + 1.35 * bool(set(title) & ACTION)
              + 0.65 * bool(set(synopsis) & ACTION))
    if row.get("section") == "literature":
        return Evidence(round(min(1.0, theme * 0.20), 2), 0, 0, 0, (), (*independent.matches,), (), genre(row), 0, 0)
    return Evidence(round(theme, 2), round(specificity, 2), round(form, 2), round(penalty, 2),
                    tuple(sorted(families)), (*independent.matches,), tuple(sorted(unique | framing | labelled)),
                    editorial, rooted, 1.35 * bool(set(title) & DEVELOPMENT) + .4 * bool(set(synopsis) & DEVELOPMENT))


@dataclass(frozen=True)
class Candidate:
    row: dict
    evidence: Evidence
    age: int | None
    issue: dict | None
    preference: float
    route: str


def pool_for(items, day, now, profile, issues, policy):
    vocabulary = compile_profile(profile)
    candidates, excluded = {}, {}
    end = paris_six_am(day)
    for row in items:
        item_id, section = row.get("id"), row.get("section")
        if not item_id or section not in SECTIONS:
            continue
        seen, published = stamp(row.get("first_seen_at")), stamp(row.get("published_at"))
        if (seen and seen > now) or (published and published >= end):
            excluded[item_id] = "not yet discovered or published before the cutoff"
            continue
        issue = issues.get(row.get("source_id")) if not published and section != "politics" else None
        if not published and not (issue and row.get("issue_url") == issue["url"] and seen and seen <= now):
            excluded[item_id] = "undated; no verified eligible table of contents"
            continue
        ev = evidence(row, profile, vocabulary)
        # Age is the smallest Paris calendar-window length that includes item.
        age = (day - edition_day(published)).days - 1 if published else None
        route = "verified issue" if issue else "primary"
        if section == "culture" and age is not None and age >= policy["culture_days"]:
            if age >= policy["culture_fallback_days"] or ev.merit < policy["culture_fallback_merit"]:
                excluded[item_id] = "outside primary Culture window; not a strong fallback within ceiling"
                continue
            route = "strong older fallback"
        if section == "literature" and age is not None and age >= policy["literature_days"]:
            excluded[item_id] = "outside extended Literature window"
            continue
        if section == "politics" and age >= policy["politics_news_days"]:
            if age >= policy["politics_analysis_days"] or not (ev.form >= 1.25 or ev.merit >= 5 or ev.rooted >= 2.8):
                excluded[item_id] = "outside current-news window without qualifying analysis/collective-action evidence"
                continue
            route = "extended analysis/collective-action window"
        candidates[item_id] = Candidate(row, ev, age, issue, policy["publication_preferences"].get(row.get("source_id"), 0), route)
    return candidates, excluded


def repeat_gap(history, item_id, day):
    date = history.get("last_featured_items", {}).get(item_id)
    return (day - dt.date.fromisoformat(date)).days if date else None


def base_rank(item, role):
    ev, age = item.evidence, item.age
    access = {"free": .55, "restricted": -.45}.get(item.row.get("access"), 0)
    score = ev.merit + item.preference + access
    if item.row["section"] == "literature":
        return score + (0.25 if age is None else .75 * max(0, 1 - age / 150))
    if item.row["section"] == "culture":
        recency = max(0, 1 - age / 30) if age is not None else 0
        return score + (3.4 if role == "recent" else .65) * recency - (.8 if item.route == "strong older fallback" else 0)
    recency = max(0, 1 - age / 12)
    if role == "development":
        return .25 * max(0, ev.merit) - ev.penalty + item.preference + access + 6.0 * recency + ev.development
    if role == "collective":
        return .45 * max(0, ev.merit) - ev.penalty + item.preference + access + 2.6 * recency + 1.55 * ev.rooted
    structural = {"structural_politics", "historical_radicalism", "social_material_history", "philosophy_theory"}
    orientation = (1.25 if role == "structural" else .65) * bool(structural.intersection(ev.families))
    return score + orientation + .55 * ev.form + 1.3 * recency


ROLES = {"culture": ("intellectual", "intellectual", "recent", "discovery"),
         "politics": ("analysis", "development", "collective", "structural"),
         "literature": ("literary breadth",) * 4}


def compose(items, history, now, profile, policy, issues, slots=4):
    day = edition_day(now)
    candidates, excluded = pool_for(items, day, now, profile, issues, policy)
    selected, reserves, details, proof, repeats = {}, {}, {}, {}, {}
    overall_families = Counter()
    for section in SECTIONS:
        pool = {key: item for key, item in candidates.items() if item.row["section"] == section}
        cool = policy["avoid_repeat_days"]
        gaps = {key: repeat_gap(history, key, day) for key in pool}
        safe = {key for key, gap in gaps.items() if gap is None or gap >= cool}
        picked = []
        sources, forms, issue_counts, families = Counter(), Counter(), Counter(), Counter()
        for role in (*ROLES[section], "open")[:slots]:
            def eligible(key):
                item = pool[key]
                return key not in picked and sources[item.row["source_id"]] < 2

            options = [key for key in safe if eligible(key)]
            adaptive = not options and section == "literature"
            if adaptive:
                # Explicit scarcity fallback, not a way to prefer familiar work
                # to a viable newer candidate or to fill at any cost.
                options = [key for key, gap in gaps.items() if gap is not None
                           and gap >= policy["literature_min_repeat_days"] and eligible(key)]
            if not options:
                break
            distinct = [key for key in options if not sources[pool[key].row["source_id"]]]
            options = distinct or options

            def ranking(key):
                item, sid = pool[key], pool[key].row["source_id"]
                previous = history.get("last_featured", {}).get(section, {}).get(sid)
                unused = 21 if not previous else max(0, (day - dt.date.fromisoformat(previous)).days)
                form, topics = item.evidence.editorial, item.evidence.families
                overlap = sum(families[t] + .25 * overall_families[t] for t in topics)
                overlap += .6 * families["death_mourning"] if "death_mourning" in topics else 0
                rank = base_rank(item, role) - min(5, 1.45 * overlap) + min(21, unused) * .035
                if section == "literature":
                    rank += (1.5 if form != "unlabelled literary work" and not forms[form] else 0) - .55 * forms[form]
                    if item.issue:
                        rank -= .8 * issue_counts[item.issue["url"]]
                seed = hashlib.sha256(f"{day}:{section}:{key}".encode()).hexdigest()
                rotation = int(seed[:8], 16) / 0xffffffff
                if role == "discovery":
                    rank += 1.5 * rotation + .5 * (not previous)
                if adaptive:
                    rank += .12 * gaps[key]
                elif gaps[key] is not None:
                    rank -= max(.25, 1.4 - (gaps[key] - cool) / 60)
                return (round(rank, 4), seed, key)

            winner = max(options, key=ranking)
            chosen_rank = ranking(winner)[0]
            item = pool[winner]
            picked.append(winner)
            sources[item.row["source_id"]] += 1
            forms[item.evidence.editorial] += 1
            families.update(item.evidence.families)
            overall_families.update(item.evidence.families)
            if item.issue:
                issue_counts[item.issue["url"]] += 1
                proof[winner] = item.issue
            if adaptive:
                repeats[winner] = {"days_since": gaps[winner], "reason": "literary pool exhausted after standard cooldown"}
            details[winner] = {"role": role, "rank": chosen_rank}
        selected[section] = picked
        reserves[section] = sorted(safe - set(picked), key=lambda k: (-base_rank(pool[k], ROLES[section][0]), k))
        for key in reserves[section]:
            if pool[key].issue:
                proof[key] = pool[key].issue
    selected_ids = [k for section in SECTIONS for k in selected[section]]
    reserve_ids = [k for section in SECTIONS for k in reserves[section]]
    return {"schema_version": 2, "selection_version": VERSION, "edition_id": day.isoformat(),
            "generated_at": iso(now), "window_start": iso(paris_six_am(day - dt.timedelta(days=max(policy["culture_fallback_days"], policy["literature_days"])))),
            "window_end": iso(paris_six_am(day)), "selected_by_section": selected, "reserves_by_section": reserves,
            "selected_ids": selected_ids, "reserve_ids": reserve_ids,
            "issue_evidence_by_item": proof,
            "issue_period_by_item": {k: proof[k]["period"] for k in selected_ids if k in proof and "period" in proof[k]},
            "adaptive_literature_repeats": repeats,
            "missing_sections": [s for s in SECTIONS if not selected[s]],
            "status": "generated" if selected_ids else "not_generated"}, candidates, excluded, details
