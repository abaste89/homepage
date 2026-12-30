"""Deterministic, metadata-only bilingual interest matching for homepage editions.

This never inspects clicked links or reads an article body. Nothing in this
module affects the unranked, complete reader feeds.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

FIELDS = {"title", "description", "publisher_categories", "kind", "issue_period"}
COMMON = {"art", "arts", "history", "histoire", "technology", "technologie", "culture", "politics", "politique"}


def words(text: str) -> tuple[str, ...]:
    folded = unicodedata.normalize("NFKD", str(text).casefold())
    plain = "".join(char for char in folded if not unicodedata.combining(char))
    return tuple(re.findall(r"[^\W_]+", plain, flags=re.UNICODE))


@dataclass(frozen=True)
class Score:
    value: float
    families: tuple[str, ...]
    matches: tuple[str, ...]


def compile_profile(profile: dict[str, Any]) -> dict[str, list[tuple[tuple[str, ...], float, bool]]]:
    """Compile human-editable lists; reject unintended body-text or empty rules."""
    if profile.get("version") != 1 or not isinstance(profile.get("families"), dict):
        raise ValueError("unsupported interest-profile format")
    result = {}
    for family, spec in profile["families"].items():
        if not isinstance(spec, dict):
            raise ValueError(f"invalid interest family: {family}")
        rules: dict[tuple[tuple[str, ...], bool], float] = {}
        for name in ("phrases_en", "phrases_fr", "terms_en", "terms_fr", "tags_en", "tags_fr"):
            entries = spec.get(name, [])
            if not isinstance(entries, list) or not all(isinstance(s, str) for s in entries):
                raise ValueError(f"invalid interest vocabulary: {family}.{name}")
            for entry in entries:
                token = words(entry)
                if not token:
                    raise ValueError(f"empty interest keyword: {family}.{name}")
                only_tags = name.startswith("tags_")
                weight = (5.0 if len(token) > 1 and not only_tags else
                          3.4 if only_tags and len(token) > 1 else
                          1.4 if only_tags else 1.3)
                if token == ("art",) or (len(token) == 1 and token[0] in COMMON):
                    weight = 0.35
                key = (token, only_tags)
                rules[key] = max(weight, rules.get(key, 0))
        result[family] = [(token, weight, tags) for (token, tags), weight in rules.items()]
    return result


def score_item(item: dict[str, Any], profile: dict[str, Any], *,
               compiled: dict | None = None) -> Score:
    """One capped contribution per keyword/family, never per occurrence.

    Literature titles are weak thematic evidence; absent descriptions have no
    penalty. Publisher category/genre labels may still be strong evidence.
    """
    vocabulary = compiled if compiled is not None else compile_profile(profile)
    literary = item.get("section") == "literature"
    fields = {
        "title": words(item.get("title") or ""),
        "description": words(item.get("description") or ""),
        "publisher_categories": [words(label) for label in item.get("publisher_categories") or []],
        "kind": words(item.get("kind") or ""),
        "issue_period": words(item.get("issue_period") or ""),
    }
    # Genre and issue periods are weak context; no evidence is manufactured for
    # an undated poem with only a metaphorical title.
    multipliers = {"title": 0.65 if literary else 2.0,
                   "description": 1.35, "publisher_categories": 1.6,
                   "kind": 1.1, "issue_period": 0.3}
    per_family = []
    all_matches = []
    claimed_phrases: set[tuple[str, ...]] = set()
    for family, rules in vocabulary.items():
        evidence: dict[tuple[str, ...], float] = {}
        for phrase, weight, only_tags in rules:
            if phrase in claimed_phrases:
                continue
            candidates = ("publisher_categories",) if only_tags else ("title", "description", "publisher_categories", "kind", "issue_period")
            best = 0.0
            for field in candidates:
                texts = fields[field] if field == "publisher_categories" else [fields[field]]
                for tokens in texts:
                    if any(tokens[n:n + len(phrase)] == phrase for n in range(len(tokens) - len(phrase) + 1)):
                        best = max(best, weight * multipliers[field])
            if best:
                evidence[phrase] = max(evidence.get(phrase, 0.0), best)
        if evidence:
            claimed_phrases.update(evidence)
            points = min(16.0, sum(evidence.values()))
            per_family.append((family, points))
            all_matches.extend(" ".join(phrase) for phrase in evidence)
    total = sum(value for _, value in per_family)
    # A generic term on its own does not produce an inter-theme bonus.
    connected = sum(value >= 2.0 for _, value in per_family)
    total += min(5.0, 1.5 * (connected - 1)) if connected > 1 else 0
    if literary and not fields["description"] and not fields["publisher_categories"] and not fields["kind"]:
        total = min(3.0, total)
    return Score(round(total, 2), tuple(name for name, _ in per_family), tuple(sorted(set(all_matches))))
