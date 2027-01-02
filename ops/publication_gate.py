"""Cheap public-edition gate before any publisher requests or artifact build."""
from __future__ import annotations

import argparse
import datetime as dt
import os
from pathlib import Path

from ops.homepage_watchdog import CheckError, HTTP, current_date, is_live


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--force", action="store_true", help="explicit code/profile release, not ordinary daily catch-up")
    args = parser.parse_args()
    now = dt.datetime.now(dt.timezone.utc)
    needed = True
    if not args.force:
        try:
            needed = not is_live(HTTP().live(now), current_date(now))
        except CheckError:
            # Public unavailable is not proof of publication; durable reuse
            # still prevents polling/regeneration on a failed-deploy retry.
            print("Cannot confirm live edition; continue via validated durable snapshot")
    print("Publish required:", str(needed).lower())
    if output := os.environ.get("GITHUB_OUTPUT"):
        with Path(output).open("a", encoding="utf-8") as handle:
            handle.write(f"publish={str(needed).lower()}\n")


if __name__ == "__main__":
    main()
