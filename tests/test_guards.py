import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import archive_pruner as ap


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_negative_keep_stops_before_deleting(self):
        target = self.root / "configs-old.tar.gz"
        target.write_bytes(b"payload")
        with self.assertRaises(ap.PruneError):
            ap.prune(self.root, "1d", keep=-2)
        self.assertTrue(target.exists())

    def test_symlinked_archives_are_skipped(self):
        real = self.root / "configs-real.tar.gz"
        real.write_bytes(b"payload")
        link = self.root / "configs-link.tar.gz"
        os.symlink(real, link)
        found = ap.collect(self.root)
        self.assertEqual([path.name for path in found], ["configs-real.tar.gz"])
