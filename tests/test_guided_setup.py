import hashlib
import io
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
TAG = "host-agent-publish-v0.4.0"
BINARIES = [
    "vitral-host-darwin-amd64", "vitral-host-darwin-arm64",
    "vitral-host-linux-amd64", "vitral-host-linux-arm64",
    "vitral-host-windows-amd64.exe", "vitral-host-windows-arm64.exe",
]


class GuidedSetupTests(unittest.TestCase):
    def setUp(self):
        if sys.platform != "linux" or os.geteuid() == 0:
            self.skipTest("The guided shell setup runs as a normal Linux user")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("setup.sh", "install.sh", "verify-setup-tree.py"):
            shutil.copyfile(ROOT / name, self.root / name)
        self.platform = "linux-arm64" if os.uname().machine == "aarch64" else "linux-amd64"
        self.pins = []
        self.assets = self.root / "release"
        self.assets.mkdir()
        self.bin = self.root / "test-bin"
        self.bin.mkdir()
        curl = self.bin / "curl"
        curl.write_text(
            f"#!{sys.executable}\n"
            "from pathlib import Path\n"
            "import os, shutil, sys\n"
            "args = sys.argv[1:]\n"
            "assert '--max-time' not in args\n"
            "assert args[args.index('--continue-at') + 1] == '-'\n"
            "assert all(flag in args for flag in ('--speed-limit', '--speed-time', '--retry'))\n"
            f"source = Path({str(self.root)!r}) / args[-1].rsplit('/', 1)[-1]\n"
            "target = Path(args[args.index('--output') + 1])\n"
            "failure = os.environ.get('VITRAL_TEST_CURL_FAILURE') if source.name == 'cosign' else ''\n"
            "if failure:\n"
            "    content = source.read_bytes()\n"
            "    if not target.exists():\n"
            "        target.write_bytes(content[:4])\n"
            "        sys.exit(28)\n"
            "    assert target.read_bytes() == content[:4]\n"
            "    if failure == 'timeout': sys.exit(28)\n"
            "    with target.open('ab') as resumed: resumed.write(content[4:])\n"
            "else: shutil.copyfile(source, target)\n"
        )
        curl.chmod(0o700)

    def add_dependency(self, name, data, platform=None):
        download = self.root / name
        download.write_bytes(data)
        self.pins.append("\t".join([
            platform or self.platform, name, hashlib.sha256(data).hexdigest(),
            str(len(data)), f"https://fixture.invalid/{name}",
        ]))
        return download

    def add_archive(self, name, path, content, platform=None):
        archive = io.BytesIO()
        with tarfile.open(fileobj=archive, mode="w:gz") as stream:
            info = tarfile.TarInfo(path)
            info.size = len(content)
            info.mode = 0o700
            stream.addfile(info, io.BytesIO(content))
        return self.add_dependency(name, archive.getvalue(), platform)

    def install_fixture(self):
        self.add_dependency("cosign", b"#!/bin/sh\nexit 0\n")
        runner = f'#!/bin/sh\nexec {shlex.quote(sys.executable)} "$@"\n'.encode()
        self.add_archive("python", "python/bin/python3", runner)
        self.add_archive("csl", "csl-pinned/csl_sync.py", b"# source fixture\n", "all")
        self.add_archive("tmux", "tmux", b"#!/bin/sh\nexit 0\n")
        host = b'''#!/bin/sh
if [ "$1" = setup ] && [ "$2" = --help ]; then exit 0; fi
printf '%s\n' "$@" > "$VITRAL_TEST_ARGUMENTS"
'''
        digest = hashlib.sha256(host).hexdigest()
        (self.assets / "SHA256SUMS").write_text(
            "".join(f"{digest}  {name}\n" for name in BINARIES))
        (self.assets / "SHA256SUMS.sigstore.json").write_text("{}")
        (self.assets / f"vitral-host-{self.platform}").write_bytes(host)

    def setup(self, failure=""):
        (self.root / "setup-dependencies.tsv").write_text("\n".join(self.pins) + "\n")
        return subprocess.run([
            "bash", str(self.root / "setup.sh"), "--tag", TAG,
            "--api", "https://api.example", "--registry", "https://registry.example",
            "--discovery-url", "https://sign-in.example", "--client-id", "fixture",
            "--data-dir", str(self.root / "data"), "--assets-dir", str(self.assets),
        ], check=False, text=True, capture_output=True, env={
            **os.environ, "PATH": f"{self.bin}:{os.environ['PATH']}",
            "VITRAL_TUNNEL_HOME": str(self.root / "host-state"),
            "VITRAL_TEST_ARGUMENTS": str(self.root / "arguments"),
            "VITRAL_TEST_CURL_FAILURE": failure,
        })

    def test_rootless_setup_uses_verified_dependency_paths(self):
        self.install_fixture()
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        # R9-17: the staged Host is not called installed before its setup switches to it.
        self.assertNotIn("installed", result.stdout)
        self.assertIn("Verified Vitral host " + TAG.removeprefix("host-agent-publish-") + "; setting it up now.", result.stdout)
        arguments = (self.root / "arguments").read_text().splitlines()
        python = Path(arguments[arguments.index("--collector-runtime") + 1])
        source = Path(arguments[arguments.index("--collector-source") + 1])
        self.assertTrue(python.is_file())
        self.assertTrue((source / "csl_sync.py").is_file())
        self.assertTrue((self.root / "host-state" / "tmux" / "bin" / "tmux").is_file())

    def test_rerun_selects_update_for_existing_guided_host(self):
        self.install_fixture()
        self.assertEqual(self.setup().returncode, 0)
        self.assertNotIn('--update', (self.root / 'arguments').read_text().splitlines())
        (self.root / 'host-state' / 'collector_setup.json').write_text('{}')
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--update', (self.root / 'arguments').read_text().splitlines())

    def test_stalled_dependency_resumes_from_the_partial_file(self):
        self.install_fixture()
        result = self.setup("resume")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "arguments").exists())

    def test_exhausted_stall_reports_a_timeout_before_verification(self):
        self.install_fixture()
        result = self.setup("timeout")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Download timed out for cosign", result.stderr)
        self.assertNotIn("Verification failed", result.stderr)
        self.assertFalse((self.root / "arguments").exists())

    def test_bad_dependency_is_rejected_before_host_setup(self):
        self.install_fixture()
        (self.root / "cosign").write_bytes(b"#!/bin/sh\nexit 1\n")
        result = self.setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Verification failed for cosign", result.stderr)
        self.assertFalse((self.root / "arguments").exists())
        self.assertFalse((self.root / "host-state").exists())

    def test_tampered_retained_cosign_is_rejected_before_running(self):
        self.install_fixture()
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        verifier, = (self.root / "data").glob("cosign-*/cosign")
        verifier.write_text('#!/bin/sh\nprintf "unsafe verifier" >&2\n')
        result = self.setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("The retained Cosign failed verification.", result.stderr)
        self.assertNotIn("unsafe verifier", result.stderr)

    def test_tampered_source_is_rejected_on_rerun(self):
        self.install_fixture()
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        module, = (self.root / "data").glob("csl-*/csl_sync.py")
        module.write_text("tampered")
        result = self.setup()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("The retained csl dependency failed verification.", result.stderr)

    def test_generated_bytecode_is_removed_before_reusing_source(self):
        self.install_fixture()
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        module, = (self.root / "data").glob("csl-*/csl_sync.py")
        bytecode = module.parent / "__pycache__" / "csl_sync.cpython-313.pyc"
        bytecode.parent.mkdir()
        bytecode.write_bytes(b"unverified file")
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(bytecode.exists())

    def test_running_interpreter_bytecode_does_not_block_update(self):
        self.install_fixture()
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        module, = (self.root / "data").glob("csl-*/csl_sync.py")
        cache = module.parent / "__pycache__"
        cache.mkdir()
        written = [
            cache / "csl_sync.cpython-313.pyc.140211927261904",
            cache / "csl_helper.cpython-313.pyc",
        ]
        for path in written:
            path.write_bytes(b"written by the running collector")
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any(path.exists() for path in written))

    def test_extra_cached_cosign_command_is_outside_path(self):
        self.install_fixture()
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        verifier, = (self.root / "data").glob("cosign-*/cosign")
        shadow = verifier.parent / "sha256sum"
        shadow.write_text('#!/bin/sh\nprintf "unsafe shadow command" >&2\nexit 13\n')
        shadow.chmod(0o700)
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertNotIn("unsafe shadow command", result.stderr)

    def test_rewritten_precompiled_bytecode_is_removed(self):
        self.install_fixture()
        archive = io.BytesIO()
        source = b"# pinned source\n"
        with tarfile.open(fileobj=archive, mode="w:gz") as stream:
            for name, payload in [
                ("csl-pinned/csl_sync.py", source),
                ("csl-pinned/__pycache__/csl_sync.cpython-313.pyc", b"compiled by producer"),
            ]:
                info = tarfile.TarInfo(name)
                info.size = len(payload)
                stream.addfile(info, io.BytesIO(payload))
        self.pins = [line for line in self.pins if not line.startswith("all\tcsl\t")]
        self.add_dependency("csl", archive.getvalue(), "all")
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        bytecode, = (self.root / "data").glob("csl-*/__pycache__/*.pyc")
        bytecode.write_bytes(b"rewritten locally after relocation")
        result = self.setup()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(bytecode.exists())
        self.assertEqual((bytecode.parent.parent / "csl_sync.py").read_bytes(), source)
