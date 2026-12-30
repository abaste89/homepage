"""Stage only reviewed public site assets and validated publication JSON for Pages."""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from aggregator.snapshot import validate_snapshot

ROOT = Path(__file__).resolve().parent.parent
PUBLIC_FILES = (
    "index.html", "reading.html", "editor.html", "site-search.html",
    "sites.js", "publication-home.js", "publication-order.js",
    "publication-state.js", "publication-view.js", "reading.js", "publication.css",
    "archway.jpg", "flowergif.gif",
)
PUBLIC_DATA = ("items.json", "latest-edition.json")


def stage_site(snapshot: Path, output: Path, root: Path = ROOT) -> dict:
    snapshot, output, root = snapshot.resolve(), output.resolve(), root.resolve()
    if output.exists() or output.is_relative_to(root / "aggregator" / "data") or output.is_relative_to(snapshot):
        raise ValueError("destination must be new and outside the source snapshot")
    config = json.loads((root / "aggregator" / "sources.json").read_text(encoding="utf-8"))
    result = validate_snapshot(snapshot, config)
    output.mkdir(parents=True)
    try:
        for name in PUBLIC_FILES:
            source = root / name
            if not source.is_file() or source.is_symlink():
                raise ValueError(f"missing or linked site asset: {name}")
            shutil.copy2(source, output / name)
        data = output / "aggregator" / "data"
        data.mkdir(parents=True)
        for name in PUBLIC_DATA:
            source = snapshot / name
            if not source.is_file() or source.is_symlink():
                raise ValueError(f"missing or linked public snapshot: {name}")
            if name == "items.json":
                document = json.loads(source.read_text(encoding="utf-8"))
                # Short publisher descriptions inform selection, but do not
                # become displayed excerpts or public artifact metadata.
                for item in document["items"]:
                    item.pop("description", None)
                (data / name).write_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            else:
                shutil.copy2(source, data / name)
        (output / ".nojekyll").touch()
    except Exception:
        shutil.rmtree(output)
        raise
    return {**result, "site_files": len(PUBLIC_FILES) + len(PUBLIC_DATA) + 1}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="snapshot", type=Path, default=ROOT / "aggregator" / "data")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(stage_site(args.snapshot, args.output)))
