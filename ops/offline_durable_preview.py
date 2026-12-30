"""Build a sanitized, offline preview from a pinned, validated durable Git snapshot.

Does not contact publishers, checkout/modify the durable branch or write private
publisher descriptions into the public preview directory.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from aggregator.snapshot import stage_snapshot  # noqa: E402
from ops.build_publication_site import stage_site  # noqa: E402

REVISION = "3bf42db7ea5df2f978431df90f1986c16ae3667b"
FILES = ("editions/2026-12-28.json", "editions/2026-12-30.json",
         "ingestion-state.json", "items.json", "latest-edition.json", "selection-history.json")


def main(output: Path):
    with tempfile.TemporaryDirectory(prefix="publication-durable-preview-") as temporary:
        seed = Path(temporary) / "seed"
        seed.mkdir()
        for file in FILES:
            path = seed / file
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(subprocess.check_output(["git", "show", f"{REVISION}:data/{file}"], cwd=ROOT))
        config = json.loads((ROOT / "aggregator/sources.json").read_text(encoding="utf-8"))
        original = json.loads((seed / "latest-edition.json").read_text(encoding="utf-8"))
        instant = dt.datetime.fromisoformat(original["generated_at"].replace("Z", "+00:00"))
        candidate = Path(temporary) / "candidate"
        checked = stage_snapshot(seed, candidate, config, instant, offline=True, scheduled=False)
        public = stage_site(candidate, output, ROOT)
        edition = json.loads((candidate / "latest-edition.json").read_text(encoding="utf-8"))
        if set(edition["selected_ids"]) & set(json.loads((seed / "editions/2026-12-28.json").read_text(encoding="utf-8"))["selected_ids"]):
            raise ValueError("a previously featured ID returned")
        print(json.dumps({"snapshot": checked, "public": public, "edition": edition["edition_id"],
                          "version": edition["selection_version"], "selected_ids": edition["selected_ids"]}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    main(args.output)
