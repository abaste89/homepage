"""Regression checks for the Pages artifact's strict public-asset allowlist."""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from ops.build_publication_site import PUBLIC_DATA, PUBLIC_FILES, ROOT, stage_site
from ops.persist_publication_state import persist


class SiteStagingTests(unittest.TestCase):
    def test_valid_seed_produces_only_public_assets(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "site"
            report = stage_site(ROOT / "aggregator" / "data", target)
            self.assertEqual(report["selected"], {"politics": 4, "culture": 4, "literature": 4})
            files = {path.relative_to(target).as_posix() for path in target.rglob("*") if path.is_file()}
            self.assertEqual(files, set(PUBLIC_FILES) | {"aggregator/data/" + name for name in PUBLIC_DATA} | {".nojekyll"})
            self.assertIn('href="reading.html"', (target / "index.html").read_text(encoding="utf-8"))
            self.assertIn('href="index.html"', (target / "reading.html").read_text(encoding="utf-8"))
            self.assertNotIn("CHECKPOINT.md", files)
            self.assertNotIn("aggregator/data/ingestion-state.json", files)

    def test_interest_descriptions_remain_only_in_durable_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            durable = base / "durable"
            shutil.copytree(ROOT / "aggregator" / "data", durable)
            record = durable / "items.json"
            doc = json.loads(record.read_text(encoding="utf-8"))
            doc["items"][0]["description"] = "Short publisher-supplied metadata only."
            record.write_text(json.dumps(doc), encoding="utf-8")
            stage_site(durable, base / "public")
            public = json.loads((base / "public" / "aggregator" / "data" / "items.json").read_text(encoding="utf-8"))
            self.assertNotIn("description", public["items"][0])
            self.assertIn("description", doc["items"][0])

    def test_persist_preserves_full_history_and_rejects_regression(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            worktree = base / "worktree"
            worktree.mkdir()
            (worktree / ".git").write_text("gitdir: mock", encoding="utf-8")
            durable = worktree / "data"
            shutil.copytree(ROOT / "aggregator" / "data", durable)
            candidate = base / "candidate"
            shutil.copytree(durable, candidate)
            doc_path = candidate / "items.json"
            doc = json.loads(doc_path.read_text(encoding="utf-8"))
            doc["generated_at"] = "2026-12-28T21:00:00Z"
            doc_path.write_text(json.dumps(doc), encoding="utf-8")
            (durable / "unrelated.txt").write_text("keep", encoding="utf-8")
            self.assertEqual(persist(candidate, worktree)["items"], 659)
            self.assertEqual(json.loads((durable / "items.json").read_text(encoding="utf-8"))["generated_at"], doc["generated_at"])
            self.assertEqual((durable / "unrelated.txt").read_text(encoding="utf-8"), "keep")
            doc["items"].pop()
            doc_path.write_text(json.dumps(doc), encoding="utf-8")
            previous = (durable / "items.json").read_bytes()
            with self.assertRaisesRegex(ValueError, "removed 1 archived item"):
                persist(candidate, worktree)
            self.assertEqual((durable / "items.json").read_bytes(), previous)

    def test_invalid_snapshot_leaves_no_site(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "invalid"
            source.mkdir()
            target = Path(tmp) / "site"
            with self.assertRaises(FileNotFoundError):
                stage_site(source, target)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
