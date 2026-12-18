import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("verify_setup_tree", ROOT / "verify-setup-tree.py")
verify_setup_tree = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(verify_setup_tree)


class VerifySetupTreeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.reference = Path(tmp.name) / "reference"
        self.retained = Path(tmp.name) / "retained"
        for root in (self.reference, self.retained):
            (root / "lib").mkdir(parents=True)
            (root / "lib" / "module.py").write_text("VALUE = 1\n")
        self.cache = self.retained / "lib" / "__pycache__"
        self.cache.mkdir()

    def test_bytecode_renamed_during_scan_is_skipped(self):
        vanished = self.cache / "module.cpython-313.pyc.140211927261904"
        vanished.write_bytes(b"temporary")
        lstat = Path.lstat

        def rename_first(path):
            if path == vanished and vanished.exists():
                vanished.unlink()
            return lstat(path)

        with mock.patch.object(Path, "lstat", rename_first):
            verify_setup_tree.verify(self.reference, self.retained)

    def test_cache_repopulated_during_update_is_kept(self):
        (self.cache / "module.cpython-313.pyc").write_bytes(b"old")
        rmdir = Path.rmdir

        def repopulate(path):
            (path / "module.cpython-313.pyc").write_bytes(b"regenerated")
            return rmdir(path)

        with mock.patch.object(Path, "rmdir", repopulate):
            verify_setup_tree.verify(self.reference, self.retained)
        self.assertEqual((self.cache / "module.cpython-313.pyc").read_bytes(), b"regenerated")

    def test_source_outside_cache_is_still_rejected(self):
        (self.retained / "lib" / "extra.py").write_text("unexpected\n")
        with self.assertRaises(ValueError):
            verify_setup_tree.verify(self.reference, self.retained)

    @unittest.skipIf(os.name == "nt", "symlinks need privileges on Windows")
    def test_link_in_cache_is_still_rejected(self):
        (self.cache / "module.cpython-313.pyc").symlink_to(self.retained / "lib" / "module.py")
        with self.assertRaises(ValueError):
            verify_setup_tree.verify(self.reference, self.retained)


if __name__ == "__main__":
    unittest.main()
