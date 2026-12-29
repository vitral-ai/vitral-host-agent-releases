"""Connect VM renderer and personal CSL pin (v0.4.63)."""
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "connect"))
import cloud_init  # noqa: E402
import personal_csl  # noqa: E402

URL = ("https://github.com/vitral-ai/vitral-host-agent-releases/releases/download/"
       "connect-vm-publish-v0.4.63/vitral-connect-linux-arm64.tar")


def render(provider, **extra):
    return cloud_init.render(
        owner="vitral", organization="0" * 24, origin="https://api-dev.vitralai.com", provider=provider,
        cluster="dev", method="join_token", credential="/run/vitral/token", transcripts="/home/vitral/.agent",
        url=URL, sha256="a" * 64, size=1024, install_agent=True, **extra)


def wrapper_unit(document):
    files = json.loads(document.removeprefix("#cloud-config\n"))["write_files"]
    return next(f["content"] for f in files if f["path"].endswith("vitral-connect-wrapper.service"))


class ConnectRendererTests(unittest.TestCase):
    def test_each_agent_gets_its_own_session_hook(self):
        for provider, other in (("codex", "claude"), ("claude", "codex")):
            unit = wrapper_unit(render(provider))
            self.assertIn(f"/opt/vitral-connect/bin/vitral-host install-session-hook {provider}\n", unit)
            self.assertNotIn(f"install-session-hook {other}", unit)

    def test_a_paired_machine_links_both_agents(self):
        unit = wrapper_unit(render("codex", claude_transcripts="/home/vitral/.claude-src"))
        self.assertIn("install-session-hook codex\n", unit)
        self.assertIn("install-session-hook claude\n", unit)

    def test_the_v0_4_63_release_asset_is_accepted(self):
        self.assertIn("#cloud-config", render("codex"))
        with self.assertRaises(ValueError):
            cloud_init.render(
                owner="vitral", organization="0" * 24, origin="https://api-dev.vitralai.com", provider="codex",
                cluster="dev", method="join_token", credential="/run/vitral/token",
                transcripts="/home/vitral/.agent", url=URL.replace("connect-vm-publish", "host-agent-publish"),
                sha256="a" * 64, size=1024)


class PersonalCSLPinTests(unittest.TestCase):
    def test_the_pin_is_the_setup_pin_and_never_codeload(self):
        row = next(line.split("\t") for line in (ROOT / "setup-dependencies.tsv").read_text().splitlines()
                   if line.split("\t")[:2] == ["all", "csl"])
        self.assertEqual((row[2], int(row[3]), row[4]),
                         (personal_csl.SHA256, personal_csl.SIZE, personal_csl.URL))
        self.assertNotIn("codeload", personal_csl.URL)
        self.assertIn(personal_csl.SOURCE, personal_csl.URL)

    def archive(self):
        top = "context-session-librarian-" + personal_csl.SOURCE
        data = io.BytesIO()
        with tarfile.open(fileobj=data, mode="w:gz") as archive:
            for name, body in (("csl", b"#!/bin/sh\n"), ("csl-resume-action", b"#!/bin/sh\n"), ("VERSION", b"0.5.28\n")):
                info = tarfile.TarInfo(f"{top}/{name}")
                info.size, info.mode = len(body), 0o755
                archive.addfile(info, io.BytesIO(body))
        return data.getvalue()

    def test_install_checks_the_digest_and_links_both_commands(self):
        payload = self.archive()
        saved = personal_csl.SHA256, personal_csl.SIZE
        self.addCleanup(lambda: setattr(personal_csl, "SHA256", saved[0]) or setattr(personal_csl, "SIZE", saved[1]))
        with tempfile.TemporaryDirectory() as root:
            bin_dir = Path(root) / "bin"
            bin_dir.mkdir()
            personal_csl.SHA256, personal_csl.SIZE = hashlib.sha256(b"other").hexdigest(), len(payload)
            with self.assertRaises(ValueError):
                personal_csl.install(Path(root) / "csl-a", bin_dir, fetch=lambda: payload)
            personal_csl.SHA256 = hashlib.sha256(payload).hexdigest()
            personal_csl.install(Path(root) / "csl-b", bin_dir, fetch=lambda: payload)
            for command in personal_csl.COMMANDS:
                self.assertEqual((bin_dir / command).readlink(), Path(root) / "csl-b" / command)


if __name__ == "__main__":
    unittest.main()
