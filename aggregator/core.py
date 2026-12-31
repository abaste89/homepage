"""Small, dependency-free ingestion primitives for the static aggregator.

Only publisher URLs and metadata are stored. Each source fails independently;
previously known records survive transport or parse failures.
"""
from __future__ import annotations

import calendar
import datetime as dt
import hashlib
import html
import json
import re
import time
import urllib.error
import urllib.robotparser
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable

from aggregator.relevance import compile_profile, editorial_fit, score_item, words

UTC = dt.timezone.utc
MAX_RESPONSE = 2_000_000
USER_AGENT = "homepage-publication-aggregator/1.0 (+static personal reading index)"


def clean_text(value: Any, limit: int = 500) -> str:
    """Strip markup/control characters and bound untrusted publisher metadata."""
    text = html.unescape(str(value or ""))
    text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", text)
    text = re.sub(r"<[^>]*>", " ", text)
    text = re.sub(r"[\x00-\x1f\x7f]", " ", text)
    return re.sub(r"\s+", " ", text).strip()[:limit]


def parse_date(value: Any) -> str | None:
    if not value:
        return None
    raw = str(value).strip()
    try:
        parsed = dt.datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        parsed = None
        for fmt in ("%a, %d %b %Y %H:%M:%S %z", "%a, %d %b %Y %H:%M:%S GMT", "%Y-%m-%d %H:%M:%S UTC", "%Y-%m-%d %H:%M:%S %Z", "%Y-%m-%d"):
            try:
                parsed = dt.datetime.strptime(raw, fmt)
                break
            except ValueError:
                continue
        if parsed is None:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def canonical_url(url: str) -> str:
    parts = urllib.parse.urlsplit(url.strip())
    if parts.scheme not in ("http", "https") or not parts.hostname:
        return ""
    host = parts.hostname.lower().encode("idna").decode("ascii")
    port = f":{parts.port}" if parts.port and parts.port not in (80, 443) else ""
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    query = urllib.parse.parse_qsl(parts.query, keep_blank_values=True)
    query = [(k, v) for k, v in query if not k.lower().startswith("utm_") and k.lower() not in {"fbclid", "gclid"}]
    return urllib.parse.urlunsplit((parts.scheme.lower(), host + port, path, urllib.parse.urlencode(query), ""))


def stable_id(source_id: str, url: str, title: str = "", author: str = "") -> str:
    canonical = canonical_url(url)
    identity = canonical or "|".join((clean_text(source_id, 100).lower(), clean_text(title, 300).casefold(), clean_text(author, 200).casefold()))
    return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower()


def permitted_section(source: dict[str, Any], section: str | None) -> str | None:
    """Publication provenance is a hard boundary, not a classification hint."""
    return section if section in ("politics", "culture", "literature", "music") and section in source.get("permitted_sections", []) else None


def classify_feed_item(source: dict[str, Any], title: str, publisher_categories: list[str]) -> tuple[str | None, str | None]:
    categories = {value.casefold() for value in publisher_categories}
    if source.get("exclude_title_regex") and re.search(source["exclude_title_regex"], title, re.I):
        return None, None
    rules = source.get("section_rules", {})
    matches = {rules[c] for c in categories if c in rules}
    matched_sections = {section for match in matches if (section := permitted_section(source, match))}
    section = permitted_section(source, source.get("default_section"))
    if len(matched_sections) == 1:
        section = next(iter(matched_sections))
    elif matched_sections == {"culture", "music"}:
        # A reviewed publisher music tag is more precise than its broad
        # culture/essay label. Politics or literature conflicts stay ambiguous.
        section = "music"
    elif len(matched_sections) > 1:
        section = None
    for rule in source.get("title_rules", []):
        reviewed = permitted_section(source, rule.get("section"))
        if reviewed and re.search(rule.get("pattern", r"(?!)"), title, re.I):
            return reviewed, rule.get("kind")
    genre_rules = source.get("kind_rules", {})
    genres = {genre_rules[c] for c in categories if c in genre_rules}
    kind = next(iter(genres)) if len(genres) == 1 else (None if genres else source.get("default_kind"))
    return section, kind


def feed_item_permitted(source: dict[str, Any], url: str, categories: list[str]) -> bool:
    path = urllib.parse.urlsplit(url).path
    include, exclude = source.get("entry_url_include"), source.get("entry_url_exclude")
    if include and not re.search(include, path, re.I):
        return False
    if exclude and re.search(exclude, path, re.I):
        return False
    excluded = {value.casefold() for value in source.get("exclude_categories", [])}
    return not excluded.intersection(value.casefold() for value in categories)


def apply_publication_policy(items: Iterable[dict[str, Any]], sources: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Apply current eligibility to retained records even on 304s or outages."""
    catalog = {source["id"]: source for source in sources}
    result = []
    for old in items:
        source = catalog.get(old.get("source_id"), {})
        row = dict(old)
        if not source.get("enabled"):
            row["section"] = None  # keep archived metadata, not in the visible feeds
        elif "publisher_categories" in row and source.get("adapter", "rss") == "rss":
            if not feed_item_permitted(source, row.get("url", ""), row["publisher_categories"]):
                row["section"] = None
            else:
                row["section"], row["kind"] = classify_feed_item(source, row["title"], row["publisher_categories"])
        elif (row.get("section") == "culture" and source.get("id") in {"wire", "quietus"}
              and source.get("default_section") == "music" and permitted_section(source, "music")):
            # Older publisher records lacked RSS tag metadata; these two
            # reviewed editorial music publications supply the provenance.
            row["section"] = "music"
        elif row.get("section") and not permitted_section(source, row["section"]):
            row["section"] = None
        result.append(row)
    # Multiple endpoints may expose the same canonical item. Retain all IDs for
    # archival/local-state continuity but publish only one section assignment.
    seen_urls: set[str] = set()
    classified = sorted((row for row in result if row.get("section")),
                        key=lambda row: (not bool(row.get("published_at")), row.get("first_seen_at") or "", row["id"]))
    for row in classified:
        url = canonical_url(row.get("url", ""))
        if url and url in seen_urls:
            row["section"] = None
        elif url:
            seen_urls.add(url)
    return result


def parse_feed(payload: bytes, source: dict[str, Any], fetched_at: str | None = None) -> list[dict[str, Any]]:
    """Parse RSS 2/1 or Atom into metadata-only normalized records."""
    if len(payload) > MAX_RESPONSE:
        raise ValueError("response exceeds size limit")
    root = ET.fromstring(payload)
    entries = [node for node in root.iter() if _local_name(node.tag) in ("item", "entry")]
    results: list[dict[str, Any]] = []
    for node in entries:
        fields: dict[str, list[str]] = {}
        links: list[tuple[str, str]] = []
        for child in node:
            key = _local_name(child.tag)
            value = (child.text or "").strip()
            if key == "category" and child.attrib.get("term"):
                value = child.attrib["term"]
            if key == "author" and not value:
                value = next((x.text or "" for x in child if _local_name(x.tag) == "name"), "")
            fields.setdefault(key, []).append(value)
            if key == "link":
                href = child.attrib.get("href") or value
                rel = child.attrib.get("rel", "alternate")
                if href and rel in ("alternate", "self"):
                    links.append((rel, href))
        def first(*keys: str) -> str:
            for key in keys:
                vals = fields.get(key, [])
                if vals and vals[0]:
                    return vals[0]
            return ""
        title = clean_text(first("title"), 300)
        url = next((href for rel, href in links if rel == "alternate"), "")
        if not url:
            url = first("guid", "id")
        url = canonical_url(urllib.parse.urljoin(source["homepage"], url)) if url else ""
        if not title or not url or not allowed_host(url, source):
            continue
        # Item update timestamps are not publication timestamps. Use only fields
        # whose publisher semantics identify publication time; leave the item
        # undated when no such field is present.
        published = parse_date(first("published", "pubdate", "date"))
        author = clean_text(first("creator", "author", "name"), 160)
        publisher_categories = [clean_text(value, 100) for value in fields.get("category", []) if clean_text(value, 100)]
        # Only publisher-supplied short metadata, never feed content:encoded or
        # article bodies. Reject long descriptions rather than truncating an
        # article into an accidental stored excerpt.
        description = clean_text(first("description", "summary", "subtitle"), 501)
        if len(description) > 500:
            description = ""
        if not feed_item_permitted(source, url, publisher_categories):
            continue
        section, kind = classify_feed_item(source, title, publisher_categories)
        access = "unknown"
        raw_access = first("isaccessibleforfree", "access")
        if raw_access.lower() in ("false", "0"):
            access = "restricted"
        elif raw_access.lower() in ("true", "1"):
            access = "free"
        results.append({
            "id": stable_id(source["id"], url, title, author), "source_id": source["id"],
            "source": source["name"], "title": title, "url": url, "author": author or None,
            "published_at": published, "first_seen_at": fetched_at or dt.datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "section": section, "kind": kind, "publisher_categories": publisher_categories, "access": access,
            **({"description": description} if description else {}),
        })
    return results


def allowed_host(url: str, source: dict[str, Any]) -> bool:
    host = (urllib.parse.urlsplit(url).hostname or "").lower()
    allowed = {urllib.parse.urlsplit(u).hostname.lower() for u in [source.get("homepage", ""), *source.get("allowed_hosts", [])] if urllib.parse.urlsplit(u).hostname}
    return host in allowed


_VOID_TAGS = set("area base br col embed hr img input link meta param source track wbr".split())


def _matches_selector(tag: str, attrs: dict[str, str | None], selector: str) -> bool:
    """Match a tag, .class, #id, or tag.class. Not an arbitrary CSS engine."""
    if selector.startswith("#"):
        return attrs.get("id") == selector[1:]
    name, _, cl = selector.partition(".")
    return (not name or tag == name) and (not cl or cl in (attrs.get("class") or "").split())


class _Links(HTMLParser):
    def __init__(self, rules: dict[str, Any] | None = None) -> None:
        super().__init__(convert_charrefs=True)
        rules = rules or {}
        self.links: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []
        self._stack: list[tuple[str, dict[str, str | None]]] = []
        self._title = rules.get("title_selector")
        self._scope = rules.get("scope_selector")
        self._anchor = rules.get("anchor_selector")
        self._skip_title = rules.get("skip_title_selector")
        self._title_depth: int | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attrs_map = dict(attrs)
        if tag not in _VOID_TAGS:
            self._stack.append((tag, attrs_map))
        if tag == "a":
            scoped = not self._scope or any(_matches_selector(t, a, self._scope) for t, a in self._stack)
            anchor = not self._anchor or _matches_selector(tag, attrs_map, self._anchor)
            self._href = attrs_map.get("href") if scoped and anchor else None
            self._text = []
            self._title_depth = None
        if (self._href is not None and tag not in _VOID_TAGS and self._title and
                self._title_depth is None and not self._text and _matches_selector(tag, attrs_map, self._title)):
            self._title_depth = len(self._stack)

    def handle_data(self, data: str) -> None:
        if (self._href is not None and (not self._title or self._title_depth is not None) and
                not (self._skip_title and any(_matches_selector(t, a, self._skip_title) for t, a in self._stack))):
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            self.links.append((self._href, clean_text(" ".join(self._text), 300)))
            self._href = None
            self._title_depth = None
        for idx in range(len(self._stack) - 1, -1, -1):
            if self._stack[idx][0] == tag:
                del self._stack[idx:]
                if self._title_depth is not None and self._title_depth > len(self._stack):
                    self._title_depth = None
                break


def _record(source: dict[str, Any], title: str, url: str, fetched_at: str | None, section: str | None = None, kind: str | None = None) -> dict[str, Any]:
    return {"id": stable_id(source["id"], url, title), "source_id": source["id"], "source": source["name"], "title": clean_text(title, 300), "url": canonical_url(url), "author": None, "published_at": None, "first_seen_at": fetched_at or dt.datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"), "section": permitted_section(source, section), "kind": kind or source.get("default_kind"), "access": "unknown"}


def parse_issue_index(payload: bytes, source: dict[str, Any], fetched_at: str | None = None) -> list[dict[str, Any]]:
    """Monitor numbered issues without pretending an issue is a dated article."""
    parser = _Links()
    parser.feed(payload.decode("utf-8", errors="replace"))
    rules = source.get("listing", {})
    pattern = rules.get("issue_regex", r"(?<!\d)\d{1,2}[_.]\d{1,2}(?!\d)")
    rows = []
    for href, title in parser.links:
        url = canonical_url(urllib.parse.urljoin(source["homepage"], href))
        match = re.search(pattern, href + " " + title, re.I)
        if not match or not allowed_host(url, source):
            continue
        number = clean_text(match.group(0).replace("_", "."), 80)
        label = title if title and re.search(r"\\d", title) else number
        rows.append(_record(source, f"{source['name']} issue {label}", url, fetched_at, source.get("default_section"), "issue"))
    unique = {row["id"]: row for row in rows}
    issue_rows = list(unique.values())
    if not issue_rows:
        return []
    def issue_number(row: dict[str, Any]) -> tuple[int, int]:
        match = re.search(pattern, row["title"], re.I)
        if not match:
            match = re.search(pattern, row["url"], re.I)
        nums = [int(n) for n in re.findall(r"\d+", match.group(0))] if match else [0, 0]
        return (nums[0], nums[1] if len(nums) > 1 else 0)
    return [max(issue_rows, key=issue_number)]


def parse_collection_index(payload: bytes, source: dict[str, Any], fetched_at: str | None = None) -> list[dict[str, Any]]:
    """Read an archive index using configured stable URL/title filters only."""
    rows = parse_listing(payload, source, fetched_at)
    id_pattern = source.get("listing", {}).get("collection_regex")
    if id_pattern:
        rows = [row for row in rows if re.search(id_pattern, row["url"] + " " + row["title"], re.I)]
    return sorted({row["id"]: row for row in rows}.values(), key=lambda row: row["id"])


def parse_listing(payload: bytes, source: dict[str, Any], fetched_at: str | None = None, *, page_url: str | None = None) -> list[dict[str, Any]]:
    """Generic publisher-owned listing with reviewed title and path selectors."""
    rules = source.get("listing", {})
    parser = _Links(rules)
    parser.feed(payload.decode("utf-8", errors="replace"))
    prefix = rules.get("path_prefix", "")
    exclude = tuple(rules.get("exclude_prefixes", []))
    records = []
    for href, title in parser.links:
        url = canonical_url(urllib.parse.urljoin(page_url or source["homepage"], href))
        parts = urllib.parse.urlsplit(url)
        if not title or title.casefold().strip(" »›→.") in {"read more", "read on", "continue reading", "learn more", "click here"} or not url or not allowed_host(url, source):
            continue
        if prefix and not parts.path.startswith(prefix):
            continue
        include_pattern = rules.get("include_regex")
        exclude_pattern = rules.get("exclude_regex")
        if include_pattern and not re.search(include_pattern, parts.path + " " + title, re.I):
            continue
        if exclude_pattern and re.search(exclude_pattern, parts.path + " " + title, re.I):
            continue
        if any(parts.path.startswith(p) for p in exclude) or url == canonical_url(source["homepage"]):
            continue
        section, kind = source.get("default_section"), source.get("default_kind")
        for rule in rules.get("path_rules", []):
            if re.search(rule["pattern"], parts.path, re.I):
                section, kind = rule.get("section"), rule.get("kind")
                break
        records.append(_record(source, title, url, fetched_at, section, kind))
    # Preserve publisher order for bounded detail requests and prefer the
    # first matching headline over later repeated/utility anchors.
    unique: dict[str, dict[str, Any]] = {}
    for row in records:
        unique.setdefault(row["id"], row)
    limit = max(1, min(int(rules.get("max_items", 200)), 250))
    return list(unique.values())[:limit]


class _ArticleMetadata(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.meta: dict[str, str] = {}
        self.documents: list[Any] = []
        self._json: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = dict(attrs)
        if tag == "meta" and (key := a.get("property") or a.get("name") or a.get("itemprop")) and a.get("content"):
            self.meta.setdefault(key.casefold(), a["content"])
        if tag == "time" and a.get("itemprop") == "datePublished" and a.get("datetime"):
            self.meta.setdefault("datepublished", a["datetime"])
        if tag == "script" and a.get("type") == "application/ld+json":
            self._json = []

    def handle_data(self, data: str) -> None:
        if self._json is not None:
            self._json.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._json is not None:
            try:
                self.documents.append(json.loads("".join(self._json)))
            except (ValueError, RecursionError):
                pass
            self._json = None


def parse_article_metadata(payload: bytes) -> dict[str, Any]:
    """Read only explicit publication metadata (never modified or first-seen dates)."""
    p = _ArticleMetadata()
    p.feed(payload.decode("utf-8", errors="replace"))
    stack = list(p.documents)
    primary: dict[str, Any] = {}
    while stack:
        candidate = stack.pop(0)
        if isinstance(candidate, list):
            stack.extend(candidate)
        if isinstance(candidate, dict):
            if graph := candidate.get("@graph"):
                stack.append(graph)
            types = candidate.get("@type", "")
            if isinstance(types, str):
                types = [types]
            if isinstance(types, list) and any(t in ("Article", "BlogPosting", "NewsArticle", "ScholarlyArticle", "Report", "Review", "Poem") for t in types):
                primary = candidate
                break
    raw_date = p.meta.get("article:published_time") or primary.get("datePublished") or p.meta.get("datepublished") or p.meta.get("citation_publication_date")
    author = primary.get("author") or p.meta.get("author")
    if isinstance(author, list):
        author = ", ".join(clean_text(a.get("name"), 80) for a in author if isinstance(a, dict) and a.get("name"))
    elif isinstance(author, dict):
        author = author.get("name")
    accessible = primary.get("isAccessibleForFree")
    if isinstance(accessible, str):
        accessible = {"true": True, "false": False}.get(accessible.lower())
    return {
        "published_at": parse_date(raw_date), "author": clean_text(author, 160) or None,
        "access": "free" if accessible is True else ("restricted" if accessible is False else "unknown"),
        "headline": clean_text(primary.get("headline") or p.meta.get("citation_title") or p.meta.get("og:title"), 300),
    }


@dataclass
class FetchResult:
    status: str
    final_url: str
    body: bytes | None
    etag: str | None
    modified: str | None
    error: str | None = None


class _PublisherRedirect(urllib.request.HTTPRedirectHandler):
    def __init__(self, source: dict[str, Any], *, verify_robots: bool) -> None:
        self.source = source
        self.verify_robots = verify_robots

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not allowed_host(newurl, self.source) or not canonical_url(newurl):
            raise ValueError(f"redirect left publisher allowlist: {newurl}")
        if self.verify_robots:
            permitted, error = _robots_permits(newurl, self.source)
            if not permitted:
                raise ValueError(error or f"robots.txt disallows redirect target: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _robots_permits(url: str, source: dict[str, Any]) -> tuple[bool, str | None]:
    parts = urllib.parse.urlsplit(url)
    robots_url = urllib.parse.urlunsplit((parts.scheme, parts.netloc, "/robots.txt", "", ""))
    try:
        opener = urllib.request.build_opener(_PublisherRedirect(source, verify_robots=False))
        with opener.open(urllib.request.Request(robots_url, headers={"User-Agent": USER_AGENT}), timeout=10) as response:
            if not allowed_host(response.geturl(), source):
                return False, "robots.txt redirected outside publisher host"
            body = response.read(256_000).decode("utf-8", errors="replace")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return True, None
        if exc.code in (401, 403):
            return False, f"robots.txt denies access (HTTP {exc.code})"
        return False, f"robots.txt HTTP {exc.code}"
    except Exception as exc:
        return False, f"robots.txt unavailable: {type(exc).__name__}"
    parser = urllib.robotparser.RobotFileParser()
    parser.set_url(robots_url)
    parser.parse(body.splitlines())
    return parser.can_fetch(USER_AGENT, url), None


def fetch(url: str, source: dict[str, Any], cache: dict[str, Any]) -> FetchResult:
    """Bounded conditional GET honoring robots and publisher-host boundaries."""
    if not allowed_host(url, source):
        return FetchResult("error", url, None, None, None, "URL host is not allowlisted")
    permitted, robots_error = _robots_permits(url, source)
    if not permitted:
        return FetchResult("error", url, None, None, None, robots_error or "robots.txt disallows this URL")
    headers = {"User-Agent": USER_AGENT, "Accept": "application/atom+xml, application/rss+xml, application/xml, text/xml, text/html;q=0.8"}
    if cache.get("etag"):
        headers["If-None-Match"] = cache["etag"]
    if cache.get("last_modified"):
        headers["If-Modified-Since"] = cache["last_modified"]
    req = urllib.request.Request(url, headers=headers)
    opener = urllib.request.build_opener(_PublisherRedirect(source, verify_robots=True))
    for attempt in range(2):  # one bounded retry, only for transient transport failures
        try:
            with opener.open(req, timeout=18) as response:
                final_url = response.geturl()
                if not allowed_host(final_url, source):
                    return FetchResult("error", final_url, None, None, None, "redirect left publisher allowlist")
                body = response.read(MAX_RESPONSE + 1)
                if len(body) > MAX_RESPONSE:
                    return FetchResult("error", final_url, None, None, None, "response exceeds size limit")
                return FetchResult("ok", final_url, body, response.headers.get("ETag"), response.headers.get("Last-Modified"))
        except urllib.error.HTTPError as exc:
            if exc.code == 304:
                return FetchResult("not_modified", url, None, cache.get("etag"), cache.get("last_modified"))
            if attempt == 0 and exc.code in (429, 502, 503, 504):
                time.sleep(2)
                continue
            return FetchResult("error", url, None, None, None, f"HTTP {exc.code}")
        except (urllib.error.URLError, TimeoutError) as exc:
            if attempt == 0:
                time.sleep(1)
                continue
            return FetchResult("error", url, None, None, None, f"{type(exc).__name__}: {exc}")
        except Exception as exc:  # source errors must not abort batch
            return FetchResult("error", url, None, None, None, f"{type(exc).__name__}: {exc}")
    raise AssertionError("bounded fetch attempts exhausted")


def retrieve_items(result: FetchResult, source: dict[str, Any], observed: str | None = None,
                   cached_items: Iterable[dict[str, Any]] = ()) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Parse a verified endpoint and perform bounded, robots-honoring follow-ups."""
    payload = result.body
    if payload is None:
        return [], []
    adapter = source.get("adapter", "rss")
    followups = []
    if adapter == "rss":
        return parse_feed(payload, source, observed), followups
    if adapter == "issue_index":
        return parse_issue_index(payload, source, observed), followups
    if adapter == "collection_index":
        return parse_collection_index(payload, source, observed), followups
    if adapter == "issue_contents":
        parser = _Links()
        parser.feed(payload.decode("utf-8", errors="replace"))
        config = source["issue"]
        candidates = {}
        for href, _ in parser.links:
            url = canonical_url(urllib.parse.urljoin(result.final_url, href))
            match = re.fullmatch(config["path_regex"], urllib.parse.urlsplit(url).path)
            if match and allowed_host(url, source):
                candidates[url] = tuple(int(part) for part in match.groups())
        rows = []
        for url in sorted(candidates, key=lambda u: (candidates[u], u), reverse=True)[:max(1, min(config.get("count", 1), 2))]:
            issue = fetch(url, source, {})
            followups.append({"url": url, "result": issue.status, "detail": issue.error or "issue table of contents"})
            if issue.body is not None:
                contents = parse_listing(issue.body, source, observed, page_url=issue.final_url)
                for row in contents:
                    row["issue_url"] = issue.final_url
                rows.extend(contents)
    else:
        rows = parse_listing(payload, source, observed, page_url=result.final_url)
    detail = source.get("article_metadata", {})
    limit = max(0, min(detail.get("max_new_items", 0), 16))
    cached = {r["id"]: r for r in cached_items if r.get("source_id") == source["id"] and r.get("metadata_checked")}
    for row in rows:
        if old := cached.get(row["id"]):
            for field in ("published_at", "author", "access", "metadata_checked"):
                row[field] = old.get(field)
            if detail.get("use_headline"):
                row["title"] = old["title"]
        elif limit:
            limit -= 1
            page = fetch(row["url"], source, {})
            followups.append({"url": row["url"], "result": page.status, "detail": page.error or "article metadata"})
            if page.body is not None:
                fields = parse_article_metadata(page.body)
                if detail.get("use_headline") and fields["headline"]:
                    row["title"] = fields["headline"]
                if detail.get("use_access"):
                    row["access"] = fields["access"]
                row.update(published_at=fields["published_at"], author=fields["author"], metadata_checked=observed or True)
    return rows, followups


def merge_source(old: list[dict[str, Any]], fresh: list[dict[str, Any]], source_id: str) -> list[dict[str, Any]]:
    by_id = {r["id"]: r for r in old}
    for row in fresh:
        if row.get("source_id") == source_id:
            previous = by_id.get(row["id"], {})
            preserved = {k: v for k, v in previous.items() if k not in row or row.get(k) is None}
            if previous.get("first_seen_at"):
                preserved["first_seen_at"] = previous["first_seen_at"]
            by_id[row["id"]] = {**preserved, **row}
            if previous.get("first_seen_at"):
                by_id[row["id"]]["first_seen_at"] = previous["first_seen_at"]
    return sorted(by_id.values(), key=lambda r: (r.get("published_at") or "", r.get("id", "")), reverse=True)


def due_for_refresh(source: dict[str, Any], previous: dict[str, Any], now: dt.datetime) -> bool:
    checked = parse_date(previous.get("checked_at"))
    if not checked:
        return True
    hours = max(6, int(source.get("poll_hours", 24)))
    if previous.get("status") == "error":
        hours = min(hours, 12)
    return now >= _date_dt(checked) + dt.timedelta(hours=hours)


def ingest(config: dict[str, Any], data_dir: Path, now: dt.datetime | None = None, *,
           only_sources: set[str] | None = None, due_only: bool = False) -> dict[str, Any]:
    data_dir.mkdir(parents=True, exist_ok=True)
    data_path, state_path = data_dir / "items.json", data_dir / "ingestion-state.json"
    old_data = json.loads(data_path.read_text(encoding="utf-8")) if data_path.exists() else {"schema_version": 1, "items": []}
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"sources": {}}
    existing = old_data.get("items", [])
    statuses = state.setdefault("sources", {})
    instant = now or dt.datetime.now(UTC)
    instant = instant.replace(tzinfo=UTC) if instant.tzinfo is None else instant.astimezone(UTC)
    observed = instant.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    attempted = []
    for source in config.get("sources", []):
        source_id = source["id"]
        if not source.get("enabled") or (only_sources is not None and source_id not in only_sources):
            continue
        if due_only and not due_for_refresh(source, statuses.get(source_id, {}), instant):
            continue
        attempted.append(source_id)
        urls = source.get("feed_urls", []) if source.get("adapter", "rss") == "rss" else [source.get("listing_url", "")]
        source_rows: list[dict[str, Any]] = []
        success: FetchResult | None = None
        errors = []
        followups = None
        for url in urls:
            if not url:
                continue
            prior = statuses.get(source_id, {}).get("cache", {}).get(url, {})
            result = fetch(url, source, prior)
            if result.status == "not_modified":
                success = result
                source_rows = [r for r in existing if r.get("source_id") == source_id]
                cache = statuses.setdefault(source_id, {}).setdefault("cache", {})
                cache[url] = {"etag": result.etag, "last_modified": result.modified, "checked_at": observed, "final_url": result.final_url}
                break
            if result.status != "ok" or result.body is None:
                errors.append(result.error or result.status)
                continue
            try:
                parsed, followups = retrieve_items(result, source, observed, existing)
                if not parsed:
                    errors.append("valid response but no eligible items")
                    continue
                source_rows.extend(parsed)
                success = result
                cache = statuses.setdefault(source_id, {}).setdefault("cache", {})
                cache[url] = {"etag": result.etag, "last_modified": result.modified, "checked_at": observed, "final_url": result.final_url}
                break
            except Exception as exc:
                errors.append(f"parse: {type(exc).__name__}: {exc}")
        if success:
            existing = merge_source(existing, source_rows, source_id)
            statuses[source_id].update({"status": "ok", "checked_at": observed, "error": None, "items": len(source_rows), "verified_url": success.final_url})
            if followups is not None:
                statuses[source_id]["followups"] = followups
                statuses[source_id]["followups_checked_at"] = observed
        else:
            statuses[source_id] = {**statuses.get(source_id, {}), "status": "error", "checked_at": observed, "error": "; ".join(errors) or "no endpoint configured", "items": sum(1 for r in existing if r.get("source_id") == source_id)}
    existing = apply_publication_policy(existing, config.get("sources", []))
    doc = {"schema_version": 1, "generated_at": observed, "items": existing}
    _atomic_json(data_path, doc)
    _atomic_json(state_path, state)
    return {"items": len(existing), "sources": statuses, "attempted": attempted}


def _atomic_json(path: Path, value: Any) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temp.replace(path)


def _paris_offset(instant_utc: dt.datetime) -> dt.timedelta:
    """Europe/Paris civil offset without an OS tzdata dependency (EU DST rule)."""
    year = instant_utc.year
    march = calendar.monthcalendar(year, 3)
    october = calendar.monthcalendar(year, 10)
    last_march = max(week[calendar.SUNDAY] for week in march)
    last_october = max(week[calendar.SUNDAY] for week in october)
    summer_from = dt.datetime(year, 3, last_march, 1, tzinfo=UTC)
    summer_until = dt.datetime(year, 10, last_october, 1, tzinfo=UTC)
    return dt.timedelta(hours=2 if summer_from <= instant_utc < summer_until else 1)


def paris_local(now: dt.datetime) -> dt.datetime:
    instant = now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)
    return instant.astimezone(dt.timezone(_paris_offset(instant)))


def paris_monday(now: dt.datetime) -> dt.date:
    day = paris_local(now).date()
    return day - dt.timedelta(days=day.weekday())


def _monday_midnight(day: dt.date) -> dt.datetime:
    # At Monday 00:00 Paris the Sunday's clock transition has already happened.
    midnight = dt.datetime.combine(day, dt.time.min, tzinfo=UTC)
    return midnight - _paris_offset(midnight)


def monday_start(now: dt.datetime) -> dt.datetime:
    """Current Monday 00:00 Europe/Paris as the equivalent UTC instant."""
    return _monday_midnight(paris_monday(now))


def monday_id(now: dt.datetime) -> str:
    """Legacy weekly archive key (retained to validate historical editions)."""
    return paris_monday(now).isoformat()


def paris_six_am(day: dt.date) -> dt.datetime:
    """UTC instant corresponding to 06:00 Europe/Paris on this civil day."""
    approximate = dt.datetime.combine(day, dt.time(6), tzinfo=UTC)
    return approximate - _paris_offset(approximate)


def edition_day(now: dt.datetime) -> dt.date:
    """Date of the latest eligible 06:00 Paris edition, including delayed runs."""
    local = paris_local(now)
    return local.date() if local.hour >= 6 else local.date() - dt.timedelta(days=1)


def source_scope_signature(sources: Iterable[dict[str, Any]]) -> str:
    """Stable fingerprint for fetch and classification config affecting edition candidates."""
    fields = ("id", "enabled", "adapter", "feed_urls", "homepage", "listing_url", "listing", "permitted_sections", "default_section", "section_rules", "title_rules", "kind_rules", "exclude_title_regex", "exclude_categories", "entry_url_include", "entry_url_exclude", "issue", "article_metadata")
    normalized = [{field: source.get(field) for field in fields} for source in sources if source.get("enabled")]
    normalized.sort(key=lambda source: str(source.get("id", "")))
    payload = json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def current_literary_issues(sources: Iterable[dict[str, Any]], state: dict[str, Any], now: dt.datetime) -> dict[str, dict[str, str]]:
    """Return only verified latest TOCs with a publisher-supplied month/year.

    A period is not converted to an article publication date. The 12-month
    ceiling limits stale issues; an unverified pointer or failed TOC is excluded.
    """
    issues = {}
    local_month = paris_local(now).year * 12 + paris_local(now).month
    for source in sources:
        if not source.get("enabled") or "literature" not in source.get("permitted_sections", []):
            continue
        spec = source.get("issue", {})
        pattern = spec.get("period_regex")
        status = state.get("sources", {}).get(source["id"], {})
        if source.get("adapter") != "issue_contents" or not pattern or status.get("status") != "ok":
            continue
        checks = [x for x in status.get("followups", []) if x.get("detail") == "issue table of contents"]
        # The first attempted TOC is numerically newest; never promote an older
        # successful issue when the newest failed verification.
        if not checks or checks[0].get("result") != "ok":
            continue
        url = checks[0].get("url", "")
        match = re.search(pattern, urllib.parse.urlsplit(url).path, re.I)
        if not match or not allowed_host(url, source):
            continue
        try:
            month = list(calendar.month_name).index(match.group("month").capitalize())
            year = int(match.group("year"))
            distance = local_month - (year * 12 + month)
        except (ValueError, IndexError):
            continue
        if not 0 <= distance <= 12:
            continue
        verified = status.get("followups_checked_at") or status.get("checked_at")
        if not parse_date(verified) or not dt.timedelta(0) <= now.astimezone(UTC) - _date_dt(verified) <= dt.timedelta(days=45):
            continue
        issues[source["id"]] = {"url": url, "period": f"{year:04d}-{month:02d}", "verified_at": verified}
    return issues


def select_edition(items: Iterable[dict[str, Any]], history: dict[str, Any], now: dt.datetime, slots: int = 4,
                   *, current_issues: dict[str, dict[str, str]] | None = None,
                   interest_profile: dict[str, Any] | None = None,
                   replay_windows: dict[str, int] | None = None) -> dict[str, Any]:
    """Choose four distinct-publication articles for a fixed Paris 06:00 day."""
    if not 3 <= slots <= 5:
        raise ValueError("slots must be between 3 and 5")
    instant = now.replace(tzinfo=UTC) if now.tzinfo is None else now.astimezone(UTC)
    day = edition_day(instant)
    window_end = paris_six_am(day)
    primary_start = paris_six_am(day - dt.timedelta(days=7))
    literature_start = paris_six_am(day - dt.timedelta(days=28))
    edition_id = day.isoformat()
    # A source may expose the same canonical item through more than one path.
    by_id = {item["id"]: item for item in items if item.get("id")}
    vocabulary = compile_profile(interest_profile) if interest_profile else None
    fit = ({item_id: editorial_fit(item, score_item(item, interest_profile, compiled=vocabulary))
            for item_id, item in by_id.items() if item.get("section") in ("politics", "culture", "literature")}
           if interest_profile else {})
    relevance = {item_id: result.value for item_id, result in fit.items()}
    last = history.get("last_featured", {})
    featured_items = history.get("last_featured_items", {})
    current_issues = current_issues or {}
    issue_eligible: dict[str, dict[str, Any]] = {}
    for item in by_id.values():
        issue = current_issues.get(item.get("source_id"), {})
        published = parse_date(item.get("published_at"))
        if (item.get("section") == "literature" and issue.get("url") and item.get("issue_url") == issue["url"]
                and (not published or _date_dt(published) < window_end) and item["id"] not in featured_items):
            issue_eligible[item["id"]] = item
    selected_by_section: dict[str, list[str]] = {}
    reserves_by_section: dict[str, list[str]] = {}
    used_ids: set[str] = set()
    sections = ("politics", "culture", "literature")

    def recent_key(item: dict[str, Any]) -> tuple[int, int, float, str]:
        access = {"free": 0, "restricted": 2}.get(item.get("access"), 1)
        if not item.get("published_at"):
            return (0, access, 0, item["id"])
        published = _date_dt(item["published_at"])
        return (-paris_local(published).date().toordinal(), access, -published.timestamp(), item["id"])

    def rotation_key(section: str, item: dict[str, Any]) -> tuple[str, int, int, float, str]:
        return (last.get(section, {}).get(item.get("source_id", ""), "0000-00-00"), *recent_key(item))

    def form(item: dict[str, Any]) -> str:
        label = (item.get("kind") or "").casefold()
        for name in ("poetry", "fiction", "hybrid"):
            if name in label or (name == "poetry" and "poem" in label):
                return name
        return ""

    for section in sections:
        dated = [item for item in by_id.values()
                 if item.get("section") == section and parse_date(item.get("published_at"))
                 and _date_dt(item["published_at"]) < window_end and item["id"] not in featured_items]
        section_start = (paris_six_am(day - dt.timedelta(days=replay_windows[section]))
                         if replay_windows else primary_start)
        primary = [item for item in dated if _date_dt(item["published_at"]) >= section_start]
        primary.sort(key=recent_key)
        selected: list[dict[str, Any]] = []
        chosen_sources: set[str] = set()

        def pick(pool: list[dict[str, Any]]) -> bool:
            for row in pool:
                if row.get("source_id", "") not in chosen_sources and row["id"] not in used_ids:
                    selected.append(row)
                    chosen_sources.add(row.get("source_id", ""))
                    return True
            return False

        def safe(row: dict[str, Any]) -> bool:
            return not fit.get(row["id"]) or fit[row["id"]].announcement_penalty == 0

        def topical(row: dict[str, Any]) -> float:
            return relevance.get(row["id"], 0)

        def rooted(row: dict[str, Any]) -> bool:
            # Explicit people/collective-action language, not a publisher-name
            # whitelist or an assumption that all political news is grassroots.
            tokens = set(words(f"{row.get('title') or ''} {row.get('description') or ''}"))
            return bool(tokens & {"workers", "ouvriers", "ouvrieres", "residents", "habitants", "protesters",
                                  "manifestants", "syndicats", "unions", "collective", "collectif", "organisons"})

        def discovery_key(row: dict[str, Any]) -> tuple:
            seed = f"{edition_id}:{section}:{row['id']}".encode("utf-8")
            lottery = hashlib.sha256(seed).hexdigest()
            # Culture explores a weakly adjacent interest; politics reserves an
            # exploratory route for reports with explicit collective actors.
            score = topical(row)
            return (not safe(row), section == "politics" and not rooted(row), not 0.5 <= score < 5,
                    {"free": 0, "restricted": 2}.get(row.get("access"), 1),
                    last.get(section, {}).get(row.get("source_id", ""), "0000-00-00"), lottery)

        if section in ("culture", "literature") and interest_profile:
            # Three interest-led choices when publisher evidence actually exists;
            # thinly described works still enter through freshness, form and
            # verified current issues, not invented thematic matches.
            relevant = sorted((row for row in primary if topical(row) >= 2.5 and safe(row)),
                              key=lambda row: (-topical(row), *rotation_key(section, row)))
            for _ in range(min(3, slots - 1)):
                if not pick(relevant):
                    break
            if len(selected) < slots - 1:
                pick(sorted(primary, key=lambda row: (not safe(row), *recent_key(row))))
            if len(selected) < slots:
                pick(sorted(primary, key=discovery_key))
        else:
            # Politics keeps intellectual analysis, current developments and a
            # locally rooted perspective in tension; no title is categorically
            # excluded and recent unfeatured sources still rotate fairly.
            strong = sorted((row for row in primary if topical(row) >= 5 and safe(row)),
                            key=lambda row: (-topical(row), *rotation_key(section, row)))
            for _ in range(min(2, slots)):
                if not pick(strong):
                    break
            if len(selected) < slots:
                pick(sorted(primary, key=lambda row: (not safe(row), *recent_key(row))))
            if len(selected) < slots:
                pick(sorted(primary, key=discovery_key))
        # Fill sparse slots through rotated, eligible publications.
        while len(selected) < slots and pick(sorted(primary, key=lambda row: (not safe(row), *rotation_key(section, row)))):
            pass

        older_literature: list[dict[str, Any]] = []
        if section == "literature" and len(selected) < slots:
            older_literature = [item for item in dated
                                if literature_start <= _date_dt(item["published_at"]) < section_start
                                and item["id"] not in featured_items]
            for item in sorted(older_literature, key=lambda row: rotation_key(section, row)):
                source_id = item.get("source_id", "")
                if len(selected) >= slots:
                    break
                if source_id in chosen_sources or item["id"] in used_ids:
                    continue
                selected.append(item)
                chosen_sources.add(source_id)

        if section == "literature":
            pool = [item for item in issue_eligible.values() if item["id"] not in used_ids]
            while len(selected) < slots:
                forms = {form(item) for item in selected if form(item)}
                choices = [item for item in pool if item.get("source_id", "") not in chosen_sources]
                if not choices:
                    break
                choices.sort(key=lambda row: (last.get(section, {}).get(row.get("source_id", ""), "0000-00-00"),
                                               0 if form(row) and form(row) not in forms else 1,
                                               {"free": 0, "restricted": 2}.get(row.get("access"), 1), row["id"]))
                row = choices[0]
                selected.append(row)
                chosen_sources.add(row.get("source_id", ""))
            if len(selected) >= slots:
                forms = [form(item) for item in selected]
                missing = [item for item in pool if form(item) and form(item) not in forms
                           and item.get("source_id", "") not in chosen_sources]
                replaceable = [i for i in range(2, len(selected))
                               if forms[i] and forms.count(forms[i]) > 1]
                if missing and replaceable:
                    missing.sort(key=lambda row: (last.get(section, {}).get(row.get("source_id", ""), "0000-00-00"),
                                                  {"free": 0, "restricted": 2}.get(row.get("access"), 1), row["id"]))
                    selected[replaceable[-1]] = missing[0]
                    chosen_sources = {item.get("source_id", "") for item in selected}

        # Only when every eligible distinct publisher is exhausted, allow a
        # second unfeatured piece per publisher rather than fake a fourth source.
        # Prefer a different literary form when its verified genre is known.
        fallback = primary + (older_literature if section == "literature" else [])
        while len(selected) < slots:
            counts = {source: sum(row.get("source_id") == source for row in selected)
                      for source in {row.get("source_id") for row in fallback}}
            forms = {form(row) for row in selected if form(row)}
            options = [row for row in fallback if row["id"] not in used_ids
                       and row["id"] not in {picked["id"] for picked in selected}
                       and counts.get(row.get("source_id"), 0) < 2]
            if not options:
                break
            options.sort(key=lambda row: (counts.get(row.get("source_id"), 0),
                                          not safe(row),
                                          0 if section == "literature" and form(row) and form(row) not in forms else 1,
                                          0 if section == "culture" and len(selected) == slots - 1
                                               and sum(topical(picked) >= 2.5 for picked in selected) >= 3
                                               and 0.5 <= topical(row) < 2.5 else 1,
                                          -topical(row), *recent_key(row)))
            selected.append(options[0])

        selected_ids = [item["id"] for item in selected]
        selected_by_section[section] = selected_ids
        used_ids.update(selected_ids)
        reserve_pool = [item for item in dated
                        if item["id"] not in used_ids and
                        (section != "literature" or _date_dt(item["published_at"]) >= primary_start
                         or (_date_dt(item["published_at"]) >= literature_start and item["id"] not in featured_items))]
        reserves_by_section[section] = [item["id"] for item in sorted(reserve_pool, key=lambda row: rotation_key(section, row))]
        if section == "literature":
            existing_reserves = set(reserves_by_section[section])
            reserves_by_section[section].extend(sorted(item_id for item_id in issue_eligible
                                                        if item_id not in used_ids and item_id not in existing_reserves))

    selected_flat = [item_id for section in sections for item_id in selected_by_section[section]]
    reserve_flat = [item_id for section in sections for item_id in reserves_by_section[section]
                    if item_id not in used_ids]
    return {
        "schema_version": 2,
        "edition_id": edition_id,
        "generated_at": instant.replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "window_start": primary_start.isoformat().replace("+00:00", "Z"),
        "window_end": window_end.isoformat().replace("+00:00", "Z"),
        "selected_by_section": selected_by_section,
        "reserves_by_section": reserves_by_section,
        "selected_ids": selected_flat,
        "reserve_ids": reserve_flat,
        "selection_version": "section-day-v3",
        "missing_sections": [section for section in sections if not selected_by_section[section]],
        "status": "generated" if selected_flat else "not_generated",
    }


def _date_dt(value: str) -> dt.datetime:
    parsed = parse_date(value)
    return dt.datetime.fromisoformat(parsed.replace("Z", "+00:00")) if parsed else dt.datetime.min.replace(tzinfo=UTC)
