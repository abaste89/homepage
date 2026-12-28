"""Regression checks for the Pages artifact's strict public-asset allowlist."""
import tempfile
import unittest
from pathlib import Path

from ops.build_publication_site import PUBLIC_DATA, PUBLIC_FILES, ROOT, stage_site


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
