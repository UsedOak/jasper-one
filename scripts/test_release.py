"""Disposable release and service-drain failure tests. No host services or remote access."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, call

import independent
import release

PIN = "a" * 40


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.app = Path(root.name)

    def test_migrated_dev4_forward_repair(self):
        (self.app / "VERSION").write_text("0.9.0-dev.4")
        prior = dict(phase="migrated", build=release.DEV4, version="0.9.0-dev.4")
        (self.app / "installation.json").write_text(json.dumps(prior))
        marker = self.app / "activation.json"
        for phase in ("paused", "migrating", "activating"):
            marker.write_text(json.dumps(dict(prior, phase=phase)))
            with self.assertRaises(SystemExit):
                release.phase(self.app, PIN, "prepared")
        marker.write_text(json.dumps(prior))
        with patch.object(release, "source_version", return_value="0.9.0-dev.5"):
            for phase in release.PHASES:
                release.phase(self.app, PIN, phase)
        self.assertEqual(json.loads(marker.read_text())["resumed_from"], release.DEV4)

    def test_source(self):
        replies = [PIN, "", "main", "https://github.com/UsedOak/jasper-one.git"]
        with patch.object(
            release, "git", side_effect=[*replies, PIN + " refs/heads/main"]
        ):
            self.assertEqual(release.source(PIN)["main"], PIN)
        with patch.object(release, "git", side_effect=[*replies, OSError("offline")]):
            with self.assertRaises(OSError):
                release.source(PIN)
        with patch.object(
            release, "git", side_effect=[*replies, "b" * 40 + " refs/heads/main"]
        ):
            with self.assertRaises(SystemExit):
                release.source(PIN)
        with patch.object(release, "git", return_value="b" * 40):
            with self.assertRaises(SystemExit):
                release.source(PIN)

    def test_bundle_requires_matching_pin_version_and_built_assets(self):
        path = self.app / "publication.json"
        path.write_text(json.dumps(dict(build=PIN, version=release.source_version())))
        with self.assertRaises(SystemExit):
            release.package(PIN, self.app)
        (self.app / "frontend/dist/assets").mkdir(parents=True)
        (self.app / "frontend/dist/index.html").touch()
        self.assertEqual(release.package(PIN, self.app)["build"], PIN)
        with self.assertRaises(SystemExit):
            release.package("b" * 40, self.app)
        path.write_text(json.dumps(dict(build=PIN, version="0.0.0")))
        with self.assertRaises(SystemExit):
            release.package(PIN, self.app)

    def test_capacity_and_unsupported_prior(self):
        with self.assertRaises(SystemExit):
            release.preflight(self.app, 1)
        (self.app / "VERSION").write_text("0.10.0")
        with self.assertRaises(SystemExit):
            release.preflight(self.app, 10**10)
        (self.app / "VERSION").write_text("0.8.0-dev.17")
        release.preflight(self.app, 10**10)

    def test_adaptive_release_upgrade_and_retry(self):
        for prior in ("0.9.0-dev.7", "0.9.0-dev.8"):
            (self.app / "VERSION").write_text(prior)
            release.preflight(self.app, 10**10)
        (self.app / "VERSION").write_text("0.9.0-dev.9")
        with self.assertRaises(SystemExit):
            release.preflight(self.app, 10**10)

    def test_qualification_reinstall(self):
        release.preflight(self.app, 10**10)
        (self.app / "VERSION").write_text(release.source_version())
        release.preflight(self.app, 10**10)
        for prior in ("1.0.0-rc.1", "1.0.0-rc.2", "1.0.0-rc.3", "1.0.0", "1.0.1", "1.0.2", "1.0.3", "1.1.0", "1.2.0", "1.2.1", "1.2.2", "1.2.3", "1.2.4", "1.3.0", "1.4.0", "1.5.0", "1.5.1", "1.5.2", "1.5.3"):
            (self.app / "VERSION").write_text(prior)
            release.preflight(self.app, 10**10)
        for version in ("1.0.4", "1.0.0-rc.4", "0.10.0-dev.99", "1.0.0-rc.999"):
            (self.app / "VERSION").write_text(version)
            with self.assertRaises(SystemExit):
                release.preflight(self.app, 10**10)

    def test_interrupt_and_resume_same_build_only(self):
        for stop in ["paused", "migrating", "migrated", "activating"]:
            for step in release.PHASES:
                release.phase(self.app, PIN, step)
                if step == stop:
                    break
            with self.assertRaises(SystemExit):
                release.phase(self.app, "b" * 40, "prepared")
            self.assertEqual(
                json.loads((self.app / "activation.json").read_text())["phase"], stop
            )
            for step in release.PHASES:
                release.phase(self.app, PIN, step)

    def test_failed_activation_write_preserves_phase(self):
        release.phase(self.app, PIN, "prepared")
        with (
            patch.object(release.os, "replace", side_effect=OSError),
            self.assertRaises(OSError),
        ):
            release.phase(self.app, PIN, "paused")
        self.assertEqual(
            json.loads((self.app / "activation.json").read_text())["phase"], "prepared"
        )

    def test_interrupted_capture_preserves_inactive_timer(self):
        with (
            patch.object(
                independent,
                "active",
                side_effect=[
                    "active",
                    "inactive",
                    "inactive",
                    "inactive",
                    "inactive",
                    "active",
                ],
            ),
            patch.object(independent, "run") as run,
            patch.object(independent, "bridge", side_effect=ValueError),
        ):
            with self.assertRaises(ValueError):
                independent.capture(self.app)
            self.assertEqual(
                run.call_args_list,
                [call("systemctl", v, "jasper-one.service") for v in ("stop", "start")],
            )

    def test_failed_web_restart_still_resumes_timer(self):
        with (
            patch.object(
                independent,
                "active",
                side_effect=[
                    "active",
                    "active",
                    "inactive",
                    "inactive",
                    "inactive",
                    "inactive",
                    "active",
                ],
            ),
            patch.object(independent, "run") as run,
            patch.object(independent, "bridge", side_effect=ValueError),
        ):
            with self.assertRaises(ValueError):
                independent.capture(self.app)
            run.assert_called_with("systemctl", "start", "jasper-workflows.timer")


if __name__ == "__main__":
    unittest.main()
