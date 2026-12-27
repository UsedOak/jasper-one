"""Synthetic destination checks. No daemon, listening port, real target or recovery."""

import json
import os
from pathlib import Path
import secrets
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import destination as d
from repository import manifest


class Destination(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.addCleanup(os.umask, os.umask(0o077))
        self.enterContext(
            patch.multiple(
                d,
                BASE=self.base,
                DRAFT=self.base / "draft",
                ACTIVE=self.base / "active",
                MOUNT=self.base / "missing",
            )
        )
        self.enterContext(patch.object(d.Transport, "scratch", self.base / "scratch"))
        self.secret = secrets.token_urlsafe(32)
        self.target = dict(
            kind="sftp", user="test", host="backup.invalid", port=2222, path="/test"
        )

    def test_reject_inputs(self):
        for k, v in [
            ("host", "-bad"),
            ("user", "a b"),
            ("port", 0),
            ("port", 65536),
            ("path", "/../data"),
            ("path", "/tmp\n"),
        ]:
            with self.assertRaises(ValueError):
                d.validate({**self.target, k: v})
        with self.assertRaises(ValueError):
            with d.Transport(self.base, dict(kind="mount")):
                pass

    def test_key_and_confirmation(self):
        actual = d.run

        def scan(*args, **kwargs):
            if args[0] == "ssh-keyscan":
                return b"backup.invalid " + b" ".join(
                    (self.base / "fixture.pub").read_bytes().split()[:2]
                )
            return actual(*args, **kwargs)

        actual(
            "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", self.base / "fixture"
        )
        for imported in (False, True):
            key = (self.base / "fixture").read_text() if imported else ""
            with patch.object(d, "run", side_effect=scan):
                profile = d.setup(dict(self.target, action="prepare", key=key))
            self.assertTrue(profile["fingerprint"].startswith("SHA256:"))
            self.assertEqual(
                profile["public"] in (self.base / "fixture.pub").read_text(), imported
            )
            self.assertNotIn("key", profile)
            self.assertEqual((d.DRAFT / "identity").stat().st_mode & 0o077, 0)
            self.assertIn(
                "-oStrictHostKeyChecking=yes", d.Transport(d.DRAFT, profile).ssh
            )
            with self.assertRaises(ValueError):
                d.setup(
                    dict(
                        action="test", revision=profile["revision"], fingerprint="other"
                    )
                )
            with self.assertRaises(ValueError):
                d.setup(dict(action="discard", revision="old"))
            d.setup(dict(action="discard", revision=profile["revision"]))

    @unittest.skipUnless(
        Path("/usr/lib/openssh/sftp-server").exists(), "local SFTP fixture unavailable"
    )
    def test_restic_sftp_subsystem(self):
        # Substitute only SSH transport with OpenSSH's local pipe subsystem.
        folder = self.base / "repository"
        folder.mkdir()
        self.target["path"] = str(folder)
        real = d.run

        def local(*args, **kwargs):
            if args[0] == "/usr/bin/sftp":
                args = [
                    "/usr/bin/sftp",
                    "-D",
                    "/usr/lib/openssh/sftp-server",
                    "-b",
                    "-",
                    "dummy",
                ]
            else:
                assert args[0] == "/usr/bin/restic"
                args = list(args)
                i = args.index("-o") + 1
                assert args[i].startswith("sftp.command=/usr/bin/ssh ")
                args[i] = "sftp.command=/usr/lib/openssh/sftp-server"
            return real(*args, **kwargs)

        d.DRAFT.mkdir()
        d.save(dict(self.target, revision="first", fingerprint="test"))
        with patch.object(d, "run", side_effect=local):
            request = dict(
                action="initialize",
                revision="first",
                secret=self.secret,
                fingerprint="test",
            )
            p = d.setup(request)
            self.assertNotIn(self.secret, json.dumps(p))
            self.assertFalse(d.ACTIVE.exists())
            with self.assertRaises(ValueError):
                d.setup(dict(action="enable", revision="first", independent=True))
            d.setup(dict(action="enable", revision=p["revision"], independent=True))
            self.assertEqual(d.dispatch({"size": 1024}), {})
            stage = self.base / "capture"
            stage.mkdir()
            for name in ("database.dump", "runtime.tar"):
                (stage / name).write_bytes(os.urandom(100))
            checkpoint = {"cutoff": "2026-12-27T02:00:00Z", "weekly": True}
            result = d.dispatch(
                dict(
                    size=1024,
                    stage=str(stage),
                    checkpoint=checkpoint,
                    fingerprint=manifest(stage, checkpoint),
                )
            )
            self.assertEqual(result["repository"], p["repository"])
            self.assertTrue(result["verified"])
            with self.assertRaises(ValueError):
                with d.Transport(d.ACTIVE, dict(p, repository="0" * 64)) as repo:
                    repo.verify_target(1)

    def test_mount(self):
        with TemporaryDirectory(dir="/dev/shm") as tmp:
            mount = Path(tmp)
            (mount / "repository").mkdir()
            with (
                patch.object(d, "MOUNT", mount),
                patch.object(Path, "is_mount", return_value=True),
            ):
                p = d.setup(dict(action="prepare", kind="mount"))
                request = dict(
                    action="test", revision=p["revision"], secret=self.secret
                )
                with self.assertRaises(subprocess.CalledProcessError):
                    d.setup(request)
                self.assertFalse((d.DRAFT / "password").exists())
                self.assertFalse((mount / "repository/config").exists())
                p = d.setup(dict(request, action="initialize"))
                self.assertTrue(p["repository"])
                d.setup(dict(action="discard", revision=p["revision"]))
                p = d.setup(dict(action="prepare", kind="mount"))
                self.assertTrue(
                    d.setup(dict(request, revision=p["revision"]))["repository"]
                )

    def test_readiness(self):
        (self.base / "curl").write_text("""#!/bin/bash
n=$(cat count 2>/dev/null || echo 0)
echo $((n+1)) > count
case $n in
0) exit 7 ;;
1) echo '{"ready":false}' ;;
*) echo '{"ready":true}' ;;
esac
""")
        (self.base / "curl").chmod(0o700)
        (self.base / "sleep").symlink_to("/usr/bin/true")

        def check():
            return subprocess.run(
                [
                    "bash",
                    Path(__file__).resolve().with_name("ready.sh"),
                    "localhost",
                    "fixture",
                ],
                cwd=self.base,
                env={"PATH": str(self.base) + ":/usr/bin"},
                capture_output=True,
            )

        result = check()
        self.assertEqual(result.returncode, 0)
        self.assertEqual(result.stdout + result.stderr, b"")
        self.assertEqual((self.base / "count").read_text().strip(), "3")
        (self.base / "curl").write_text("#!/bin/bash\nexit 7\n")
        result = check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"Readiness check failed", result.stderr)


if __name__ == "__main__":
    unittest.main()
