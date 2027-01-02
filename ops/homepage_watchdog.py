#!/usr/bin/env python3
"""One-shot, standard-library watchdog. No publishers, bodies, or persistent server."""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import json
import os
import random
import time
import urllib.error
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

REPO = "abaste89/homepage"
WORKFLOW = "publish-publications.yml"
LIVE = "https://abaste89.github.io/homepage/aggregator/data/latest-edition.json"
API = f"https://api.github.com/repos/{REPO}"
ACTIVE = {"queued", "in_progress", "waiting", "pending", "requested"}
UTC = dt.timezone.utc


class CheckError(Exception):
    """Safe-to-log error; never contains response bodies, headers or credentials."""


def current_date(now):
    return now.astimezone(ZoneInfo("Europe/Paris")).date().isoformat()


def is_live(document, today):
    """An actual published edition, not an HTTP 200/error page or workflow exit."""
    if not isinstance(document, dict) or document.get("edition_id") != today or document.get("status") != "generated":
        return False
    groups = document.get("selected_by_section")
    if not isinstance(groups, dict) or set(groups) != {"culture", "literature", "politics"}:
        return False
    if any(not isinstance(ids, list) or not ids or not all(isinstance(k, str) and k for k in ids) for ids in groups.values()):
        return False
    flattened = [key for section in ("politics", "culture", "literature") for key in groups[section]]
    if flattened != document.get("selected_ids") or len(flattened) != len(set(flattened)):
        return False
    try:
        generated = dt.datetime.fromisoformat(document["generated_at"].replace("Z", "+00:00"))
        return generated.tzinfo is not None and current_date(generated) == today
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # never forward Authorization to another host


class HTTP:
    def __init__(self, token=None, sleep=time.sleep):
        self.token, self.sleep = token, sleep
        self.opener = urllib.request.build_opener(NoRedirect())

    def request(self, url, *, post=None, authenticated=False):
        headers = {"User-Agent": "homepage-edition-watchdog/1", "Accept": "application/vnd.github+json",
                   "Cache-Control": "no-cache", "X-GitHub-Api-Version": "2022-11-28"}
        if authenticated:
            if not self.token:
                raise CheckError("dispatch credential not provisioned")
            if not url.startswith(API + "/"):
                raise CheckError("credential destination rejected")
            headers["Authorization"] = "Bearer " + self.token
        data = json.dumps(post).encode() if post is not None else None
        if data:
            headers["Content-Type"] = "application/json"
        # GETs are safely retried. A POST timeout/5xx has ambiguous acceptance:
        # do not automatically repeat it; persisted cooldown covers next check.
        attempts = 1 if data else 3
        for attempt in range(attempts):
            try:
                request = urllib.request.Request(url, data=data, headers=headers)
                with self.opener.open(request, timeout=15) as response:
                    raw = response.read(2_000_001)
                    if len(raw) > 2_000_000:
                        raise CheckError("response exceeds size limit")
                    return json.loads(raw) if raw else None
            except urllib.error.HTTPError as error:
                retryable = error.code in {429, 500, 502, 503, 504}
                if attempt + 1 == attempts or not retryable:
                    raise CheckError(f"HTTP {error.code}; no dispatch confirmation") from None
                retry_after = error.headers.get("Retry-After", "")
                try:
                    delay = float(retry_after)
                except ValueError:
                    try:
                        delay = (email.utils.parsedate_to_datetime(retry_after) - dt.datetime.now(UTC)).total_seconds()
                    except (ValueError, TypeError):
                        delay = 2 ** (attempt + 1)
                if delay > 30:
                    raise CheckError("server requested long backoff; defer to next timer") from None
                self.sleep(max(1, delay) + random.random())
            except (OSError, ValueError) as error:
                if attempt + 1 == attempts:
                    raise CheckError("network or JSON failure; defer to next timer") from None
                self.sleep(2 ** (attempt + 1) + random.random())
        raise CheckError("bounded retry exhausted")

    def live(self, now):
        return self.request(LIVE + "?watchdog=" + now.strftime("%Y%m%dT%H%M%SZ"))

    def active(self):
        # GET twice when dispatching: include every active status, not merely
        # in_progress, and do not assume completion success implies publication.
        result = self.request(API + f"/actions/workflows/{WORKFLOW}/runs?branch=main&per_page=100", authenticated=True)
        if not isinstance(result, dict) or not isinstance(result.get("workflow_runs"), list):
            raise CheckError("invalid workflow-list response")
        runs = result["workflow_runs"]
        if len(runs) == 100 and any(run.get("status") != "completed" for run in runs[-5:]):
            raise CheckError("cannot safely bound active workflow list")
        return any(run.get("status") in ACTIVE for run in runs)

    def dispatch(self):
        self.request(API + f"/actions/workflows/{WORKFLOW}/dispatches", authenticated=True,
                     post={"ref": "main", "inputs": {"due_only": True, "watchdog": True}})


def save(path, state):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state) + "\n", encoding="utf-8")
    tmp.replace(path)


def check(http, path, now, *, dry_run=False):
    today = current_date(now)
    state = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if state.get("confirmed_date") == today:
        return "confirmed earlier today; no requests"
    if now.astimezone(ZoneInfo("Europe/Paris")).hour < 6:
        return "before daily edition cutoff; no requests"
    if is_live(http.live(now), today):
        if not dry_run:
            save(path, {"confirmed_date": today})
        return "today confirmed live"
    if http.active():
        return "workflow queued/running/waiting; no duplicate"
    attempted = state.get("dispatch_attempt_at")
    if attempted:
        gap = (now - dt.datetime.fromisoformat(attempted)).total_seconds()
        if 0 <= gap < 1800:
            return "dispatch cooldown; wait for prior acceptance/deployment"
    limit = 5 if now.astimezone(ZoneInfo("Europe/Paris")).hour >= 12 else 4
    if state.get("dispatch_date") == today and state.get("attempts", 0) >= limit:
        raise CheckError("dispatch limit reached; next noon check or manual investigation required")
    # Recheck after the API roundtrip; a GitHub schedule may start meanwhile.
    if is_live(http.live(now), today):
        if not dry_run:
            save(path, {"confirmed_date": today})
        return "today confirmed live on recheck"
    if http.active():
        return "workflow appeared on recheck; no duplicate"
    if dry_run:
        return "stale and idle; WOULD dispatch (dry-run)"
    attempts = state.get("attempts", 0) if state.get("dispatch_date") == today else 0
    save(path, {"dispatch_date": today, "dispatch_attempt_at": now.isoformat(), "attempts": attempts + 1})
    http.dispatch()
    return "dispatch accepted; publication must be confirmed on next check"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path("/var/lib/homepage-watchdog/state.json"))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    # systemd credentials are optional until secure provisioning; public fresh
    # checks work without them. Never use environment variables for the token.
    credential = (Path(os.environ["CREDENTIALS_DIRECTORY"]) / "secrets" / "github-token"
                  if os.environ.get("CREDENTIALS_DIRECTORY") else Path("/etc/homepage-watchdog/credentials/github-token"))
    token = credential.read_text(encoding="utf-8").strip() if credential.exists() else None
    args.state.parent.mkdir(parents=True, exist_ok=True)
    # flock plus systemd oneshot serialization covers manual/overlapping starts.
    import fcntl
    with args.state.with_suffix(".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("homepage-watchdog: check already running")
            return
        try:
            print("homepage-watchdog:", check(HTTP(token), args.state, dt.datetime.now(UTC), dry_run=args.dry_run))
        except CheckError as error:
            print("homepage-watchdog:", str(error))
            raise SystemExit(1) from None
        except (OSError, ValueError):
            # Never let library tracebacks expose request internals or tokens.
            print("homepage-watchdog: local state/credential failure; no secrets logged")
            raise SystemExit(1) from None


if __name__ == "__main__":
    main()
