"""Copy a validated candidate into the isolated Git publication-data worktree."""
from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

from aggregator.snapshot import read_json, validate_snapshot

ROOT = Path(__file__).resolve().parent.parent
STATE_FILES = ("items.json", "ingestion-state.json", "latest-edition.json", "selection-history.json")


def persist(candidate: Path, worktree: Path, root: Path = ROOT) -> dict:
    candidate, worktree, root = candidate.resolve(), worktree.resolve(), root.resolve()
    data = worktree / "data"
    if (not (worktree / ".git").is_file() or not data.is_dir() or data.is_symlink()
            or worktree == root or candidate == data or candidate.is_relative_to(worktree)):
        raise ValueError("destination must be an independent existing data worktree")
    config = read_json(root / "aggregator" / "sources.json")
    validate_snapshot(data, config, root / "aggregator" / "data")
    result = validate_snapshot(candidate, config, data)
    copies = [(candidate / name, data / name) for name in STATE_FILES]
    editions = candidate / "editions"
    if not editions.is_dir() or editions.is_symlink():
        raise ValueError("missing candidate edition archive")
    for folder in ("editions", "legacy-weekly"):
        archive = candidate / folder
        if not archive.exists():
            continue
        if not archive.is_dir() or archive.is_symlink() or (data / folder).is_symlink():
            raise ValueError("linked or invalid edition archive")
        (data / folder).mkdir(exist_ok=True)
        for source in archive.iterdir():
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}\.json", source.name):
                raise ValueError("unexpected candidate archive entry")
            copies.append((source, data / folder / source.name))
    if any(not source.is_file() or source.is_symlink() or dest.is_symlink() for source, dest in copies):
        raise ValueError("candidate has missing or linked data")
    for source, dest in copies:
        shutil.copy2(source, dest)
    validate_snapshot(data, config, root / "aggregator" / "data")
    return {**result, "copied": len(copies)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--from", dest="candidate", required=True, type=Path)
    parser.add_argument("--worktree", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(persist(args.candidate, args.worktree)))
