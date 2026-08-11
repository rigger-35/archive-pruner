import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import archive_pruner as ap


def make_archive(directory, name, age_days):
    path = Path(directory) / name
    path.write_bytes(b"archive-bytes")
    stamp = time.time() - age_days * 86400
    os.utime(path, (stamp, stamp))
    return path


class DurationTests(unittest.TestCase):
    def test_units(self):
        self.assertEqual(ap.parse_duration("30d"), 30 * 86400)
        self.assertEqual(ap.parse_duration("12h"), 12 * 3600)
        self.assertEqual(ap.parse_duration(" 90M "), 90 * 60)
        self.assertEqual(ap.parse_duration("2w"), 14 * 86400)

    def test_junk_is_rejected(self):
        with self.assertRaises(ap.PruneError):
            ap.parse_duration("thirty days")

    def test_zero_is_rejected(self):
        with self.assertRaises(ap.PruneError):
            ap.parse_duration("0d")


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_only_archives_are_collected(self):
        make_archive(self.root, "configs-a.tar.gz", 4)
        make_archive(self.root, "configs-b.zip", 9)
        (self.root / "notes.txt").write_text("not an archive", encoding="utf-8")
        (self.root / "nested").mkdir()
        found = ap.collect(self.root)
        self.assertEqual([path.name for path in found], ["configs-a.tar.gz", "configs-b.zip"])

    def test_missing_directory_raises(self):
        with self.assertRaises(ap.PruneError):
            ap.collect(self.root / "nope")


class SelectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.paths = [
            make_archive(self.root, "configs-1.tar.gz", 90),
            make_archive(self.root, "configs-2.tar.gz", 60),
            make_archive(self.root, "configs-3.tar.gz", 40),
            make_archive(self.root, "configs-4.tar.gz", 5),
        ]
        self.candidates = ap.build_candidates(self.paths)

    def tearDown(self):
        self.tmp.cleanup()

    def test_newest_files_are_protected(self):
        doomed = ap.select(self.candidates, 30 * 86400, keep=2)
        self.assertEqual(sorted(item.path.name for item in doomed), ["configs-1.tar.gz", "configs-2.tar.gz"])

    def test_keep_covers_old_but_newest(self):
        doomed = ap.select(self.candidates, 30 * 86400, keep=4)
        self.assertEqual(doomed, [])

    def test_negative_keep_raises(self):
        with self.assertRaises(ap.PruneError):
            ap.select(self.candidates, 30 * 86400, keep=-1)


class PruneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.old = make_archive(self.root, "configs-old.tar.gz", 50)
        self.new = make_archive(self.root, "configs-new.tar.gz", 1)

    def tearDown(self):
        self.tmp.cleanup()

    def test_dry_run_touches_nothing(self):
        report = ap.prune(self.root, "30d", keep=1, dry_run=True)
        self.assertEqual(report["matched"], 1)
        self.assertTrue(report["dry_run"])
        self.assertTrue(self.old.exists())
        self.assertTrue(self.new.exists())

    def test_real_run_unlinks_old_archives(self):
        report = ap.prune(self.root, "30d", keep=1)
        self.assertFalse(self.old.exists())
        self.assertTrue(self.new.exists())
        self.assertEqual(report["bytes"], len(b"archive-bytes"))
