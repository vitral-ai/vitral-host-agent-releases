import io
import pathlib
import subprocess
import sys
import tarfile
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "scripts" / "check-csl-archive.py"


def archive(path, files):
    with tarfile.open(path, "w:gz") as out:
        for name, data in files.items():
            info = tarfile.TarInfo("context-session-librarian-x/" + name)
            info.size = len(data)
            out.addfile(info, io.BytesIO(data))


class SyntheticIdTests(unittest.TestCase):
    def check(self, data):
        with tempfile.TemporaryDirectory() as tmp:
            base, new = pathlib.Path(tmp, "base.tar.gz"), pathlib.Path(tmp, "new.tar.gz")
            archive(base, {"README.md": b"public\n"})
            archive(new, {"README.md": b"public\n", "tests/fixture.jsonl": data})
            return subprocess.run([sys.executable, "-I", str(SCRIPT), str(new), str(base)],
                                  capture_output=True, text=True)

    def test_synthetic_session_ids_are_accepted(self):
        run = self.check(b'{"id": "00000000-0000-4000-8000-000000000001"}\n'
                         b'{"id": "00000000-0000-4000-8000-0000000000AB"}\n')
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_any_other_uuid_is_refused(self):
        for other in (b"00000000-0000-4000-8001-000000000001",
                      b"10000000-0000-4000-8000-000000000001", b"3f2a9c1e-7b4d-4e8a-9c2f-1a2b3c4d5e6f"):
            with self.subTest(other=other):
                run = self.check(b'{"id": "' + other + b'"}\n')
                self.assertEqual(run.returncode, 1, run.stdout)
                self.assertIn("new, names", run.stderr)


if __name__ == "__main__":
    unittest.main()
