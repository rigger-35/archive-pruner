import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import archive_pruner as ap


def seed(directory, name, age_days):
    path = Path(directory) / name
    path.write_bytes(b"0123456789")
    stamp = time.time() - age_days * 86400
    os.utime(path, (stamp, stamp))
    return path


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        seed(self.root, "configs-old.tar.gz", 80)
        seed(self.root, "configs-mid.tar.gz", 45)
        seed(self.root, "configs-new.tar.gz", 2)

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, argv):
        out = io.StringIO()
        err = io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = ap.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_dry_run_report_text(self):
        code, out, _ = self.run_cli([str(self.root), "--older-than", "30d", "--keep", "1", "--dry-run"])
        self.assertEqual(code, ap.EXIT_OK)
        self.assertIn("scanned 3 archive(s), matched 2", out)
        self.assertIn("dry run, nothing was deleted", out)
        self.assertEqual(len(list(self.root.glob("*.tar.gz"))), 3)

    def test_json_report_is_parseable(self):
        code, out, _ = self.run_cli([str(self.root), "--older-than", "30d", "--keep", "1", "--json"])
        self.assertEqual(code, ap.EXIT_OK)
        payload = json.loads(out)
        self.assertEqual(payload["matched"], 2)
        self.assertFalse(payload["dry_run"])
        self.assertEqual(len(payload["removed"]), 2)

    def test_missing_directory_returns_usage_error(self):
        code, _, err = self.run_cli([str(self.root / "gone"), "--older-than", "30d"])
        self.assertEqual(code, ap.EXIT_USAGE)
        self.assertIn("is not a directory", err)

    def test_bad_duration_returns_usage_error(self):
        code, _, err = self.run_cli([str(self.root), "--older-than", "soon"])
        self.assertEqual(code, ap.EXIT_USAGE)
        self.assertIn("cannot read duration", err)
