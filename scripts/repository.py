"""Fixed-purpose Restic transport. All initialization and key custody stay outside the application."""

import os
import tempfile
import re
import json
import hashlib
import shutil
import subprocess
from datetime import datetime, UTC
from contextlib import contextmanager
import fcntl

HEX = re.compile("[0-9a-f]{64}")


def require(test):
    if not test:
        raise ValueError("Recovery precondition failed")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@contextmanager
def exclusive(path):
    with path.open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def manifest(folder, checkpoint):
    files = {}
    for p in sorted(folder.rglob("*")):
        require(not p.is_symlink())
        if not p.is_dir():
            require(p.is_file())
            files[str(p.relative_to(folder))] = digest(p)
    require("database.dump" in files and "runtime.tar" in files)
    meta = dict(format=1, checkpoint=checkpoint, files=files)
    path = folder / "manifest.json"
    path.write_text(json.dumps(meta, sort_keys=True))
    return digest(path)


def verify(folder, expected, version):
    path = folder / "manifest.json"
    require(digest(path) == expected)
    meta = json.loads(path.read_text())
    require(meta["format"] == 1 and meta["checkpoint"]["version"] == version)
    require(set(meta["files"]) == {"database.dump", "runtime.tar"})
    for key, value in meta["files"].items():
        require(digest(folder / key) == value)
    return meta["checkpoint"]


class Repository:
    def __init__(self, location, password, expected):
        self.location, self.password, self.expected = location, password, expected

    def __enter__(self):
        require(HEX.fullmatch(self.expected) and self.password.is_file())
        self.fd = os.open(self.location, os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            require(json.loads(self.run("cat", "config"))["id"] == self.expected)
            require(not self.run("list", "locks").strip())
        except BaseException:
            os.close(self.fd)
            raise
        return self

    def __exit__(self, *args):
        os.close(self.fd)

    def run(self, *args, cwd=None, stdout=subprocess.PIPE):
        return subprocess.run(
            [
                "/usr/bin/restic",
                "--no-cache",
                "--repo",
                f"/proc/self/fd/{self.fd}",
                "--password-file",
                str(self.password),
                *args,
            ],
            pass_fds=(self.fd,),
            cwd=cwd,
            env={"PATH": "/usr/bin:/bin", "GOMAXPROCS": "2"},
            check=True,
            stdout=stdout,
            stderr=subprocess.PIPE,
            timeout=1800,
        ).stdout

    def check_space(self, minimum):
        require(shutil.disk_usage(self.fd).free > minimum)

    def transfer(self, folder, checkpoint, weekly, fingerprint=None):
        fingerprint = fingerprint or manifest(folder, checkpoint)
        size = sum(p.stat().st_size for p in folder.iterdir())
        self.check_space(size + 64 * 1024**2)
        result = self.run("backup", "--json", "--tag", "jasper-one", ".", cwd=folder)
        snap = json.loads(result.splitlines()[-1])["snapshot_id"]
        require(HEX.fullmatch(snap))
        require(
            hashlib.sha256(self.run("dump", snap, "/manifest.json")).hexdigest()
            == fingerprint
        )
        for name in ("runtime.tar", "database.dump"):
            with tempfile.TemporaryFile(
                dir=getattr(self, "scratch", folder.parent)
            ) as out:
                self.run("dump", snap, "/" + name, stdout=out)
                out.seek(0)
                require(
                    hashlib.file_digest(out, "sha256").hexdigest()
                    == digest(folder / name)
                )
        if weekly:
            self.run("check", "--read-data")
        return dict(
            snapshot=snap,
            repository=self.expected,
            manifest=fingerprint,
            size=size,
            cutoff=checkpoint["cutoff"],
            verified=datetime.now(UTC).isoformat() if weekly else None,
        )

    def restore(self, point, target, version):
        snap = point["snapshot"]
        require(
            HEX.fullmatch(snap)
            and point["repository"] == self.expected
            and not target.exists()
        )
        require(shutil.disk_usage(target.parent).free > point["size"] * 2)
        self.run("check", "--read-data")
        nodes = [
            json.loads(row) for row in self.run("ls", "--json", snap).splitlines()
        ][1:]
        require(
            len(nodes) == 3
            and all(
                n["type"] == "file"
                and n["path"] in ("/database.dump", "/runtime.tar", "/manifest.json")
                for n in nodes
            )
        )
        self.run("restore", snap, "--target", str(target), "--verify")
        return verify(target, point["manifest"], version)
