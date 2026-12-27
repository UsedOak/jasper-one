"""Local setup socket and fixed backup transport, both run as jasperbackup."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile

from repository import HEX, Repository, exclusive, require

BASE = Path("/var/lib/jasper-destination")
ACTIVE = BASE / "active"
DRAFT = BASE / "draft"
MOUNT = Path("/mnt/jasper-recovery")
ENV = {"PATH": "/usr/bin:/bin", "GOMAXPROCS": "2"}


def run(*cmd, data=None, timeout=8, stdout=subprocess.PIPE, **kwargs):
    return subprocess.run(
        cmd,
        input=data,
        check=True,
        env=ENV,
        timeout=timeout,
        stdout=stdout,
        stderr=subprocess.PIPE,
        **kwargs,
    ).stdout


def validate(p):
    require(p["kind"] in ("mount", "sftp"))
    if p["kind"] == "mount":
        return
    require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]{0,252}", p["host"]))
    require(re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_-]{0,63}", p["user"]))
    require(type(p["port"]) is int and 1 <= p["port"] <= 65535)
    require(
        len(p["path"]) <= 256
        and re.fullmatch(r"(/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*)+", p["path"])
    )


def prepare(req, folder):
    p = dict(kind=req["kind"], revision=secrets.token_hex(16))
    if p["kind"] == "sftp":
        p.update({k: req[k] for k in ("host", "port", "user", "path")})
    validate(p)
    if p["kind"] == "sftp":
        key = folder / "identity"
        if req.get("key"):
            key.write_text(req["key"].strip() + "\n")
        else:
            run("ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", key)
        typ, value, *_ = run("ssh-keygen", "-y", "-P", "", "-f", key).decode().split()
        require(typ == "ssh-ed25519")
        p["public"] = typ + " " + value
        scan = run(
            "ssh-keyscan", "-T", "4", "-t", "ed25519", "-p", str(p["port"]), p["host"]
        )
        keys = {
            line.split()[2]
            for line in scan.decode().splitlines()
            if len(line.split()) == 3 and line.split()[1] == "ssh-ed25519"
        }
        require(len(keys) == 1)
        hostkey = keys.pop()
        p["fingerprint"] = "SHA256:" + base64.b64encode(
            hashlib.sha256(base64.b64decode(hostkey, validate=True)).digest()
        ).decode().rstrip("=")
        (folder / "hosts").write_text(
            "jasper-destination ssh-ed25519 " + hostkey + "\n"
        )
    (folder / "profile").write_text(json.dumps(p))
    return p


class Transport(Repository):
    scratch = BASE / "scratch"

    def __init__(self, folder, p):
        validate(p)
        self.folder, self.profile = folder, p
        self.expected = p.get("repository")
        self.password = folder / "password"
        self.fd = None
        self.options = []
        if p["kind"] == "sftp":
            self.ssh = [
                "-F",
                "/dev/null",
                "-oBatchMode=yes",
                "-oConnectTimeout=6",
                "-oServerAliveInterval=15",
                "-oServerAliveCountMax=2",
                "-oIdentitiesOnly=yes",
                "-oStrictHostKeyChecking=yes",
                "-oGlobalKnownHostsFile=/dev/null",
                "-oHostKeyAlias=jasper-destination",
                "-oHostKeyAlgorithms=ssh-ed25519",
                "-oUserKnownHostsFile=" + str(folder / "hosts"),
                "-i",
                str(folder / "identity"),
                "-oPort=" + str(p["port"]),
            ]
            self.address = p["user"] + "@" + p["host"]
            self.location = "sftp:" + self.address + ":" + p["path"]
            self.options = [
                "-o",
                "sftp.command="
                + " ".join(["/usr/bin/ssh", *self.ssh, "-s", self.address, "sftp"]),
            ]

    def __enter__(self):
        if self.profile["kind"] == "mount":
            require(MOUNT.is_mount() and not MOUNT.is_symlink())
            self.fd = os.open(MOUNT / "repository", os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                require(
                    os.fstat(self.fd).st_dev
                    == MOUNT.stat().st_dev
                    != BASE.stat().st_dev
                )
                self.location = f"/proc/self/fd/{self.fd}"
            except BaseException:
                os.close(self.fd)
                raise
        return self

    def __exit__(self, *exc):
        if self.fd is not None:
            os.close(self.fd)

    def run(self, *args, cwd=None, stdout=subprocess.PIPE, data=None):
        return run(
            "/usr/bin/restic",
            "--no-cache",
            "--repo",
            self.location,
            "--password-file",
            self.password,
            *self.options,
            *args,
            cwd=cwd,
            data=data,
            stdout=stdout,
            pass_fds=() if self.fd is None else (self.fd,),
            timeout=1800 if self.folder == ACTIVE else 15,
        )

    def check_space(self, minimum):
        if self.fd is not None:
            return super().check_space(minimum)
        output = run(
            "/usr/bin/sftp",
            *self.ssh,
            "-b",
            "-",
            self.address,
            data=("df " + self.profile["path"] + "\n").encode(),
        )
        row = output.splitlines()[-1].split()
        require(len(row) == 5 and int(row[2]) * 1024 > minimum)

    def probe(self):
        sample = secrets.token_bytes(32)
        output = self.run(
            "backup",
            "--json",
            "--tag",
            "jasper-test",
            "--stdin",
            "--stdin-filename",
            "probe",
            data=sample,
        )
        snapshot = json.loads(output.splitlines()[-1])["snapshot_id"]
        require(HEX.fullmatch(snapshot))
        require(self.run("dump", snapshot, "/probe") == sample)

    def verify_target(self, minimum):
        self.check_space(minimum)
        identity = json.loads(self.run("cat", "config"))["id"]
        require(
            HEX.fullmatch(identity)
            and (self.expected is None or self.expected == identity)
        )
        require(not self.run("list", "locks").strip())
        return identity


def save(p):
    (DRAFT / "next").write_text(json.dumps(p))
    (DRAFT / "next").replace(DRAFT / "profile")


def setup(req):
    action = req["action"]
    folder = ACTIVE if ACTIVE.exists() else DRAFT
    p = json.loads((folder / "profile").read_text()) if folder.exists() else {}
    if action == "status":
        return dict(p, enabled=folder == ACTIVE)
    require(folder != ACTIVE and req.get("revision") == p.get("revision"))
    if action == "prepare":
        require(not p)
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            p = prepare(req, Path(tmp))
            Path(tmp).rename(DRAFT)
        return p
    require(p)
    if action == "discard":
        shutil.rmtree(DRAFT)
        return {}
    if action in ("test", "initialize"):
        require(not p.get("repository"))
        if p["kind"] == "sftp":
            require(req["fingerprint"] == p["fingerprint"])
        secret = req["secret"]
        require(
            isinstance(secret, str)
            and 12 <= len(secret) <= 512
            and secret == secret.strip()
            and not any(c in secret for c in "\r\n\0")
        )
        path = DRAFT / "password"
        path.write_text(secret)
        try:
            with Transport(DRAFT, p) as repo:
                if action == "initialize":
                    repo.check_space(64 * 1024**2)
                    repo.run("init")
                p["repository"] = repo.verify_target(64 * 1024**2)
                repo.probe()
            p["revision"] = secrets.token_hex(16)
            save(p)
        except BaseException:
            path.unlink(missing_ok=True)
            raise
        return p
    require(
        action == "enable"
        and req.get("independent") is True
        and HEX.fullmatch(p["repository"])
    )
    with Transport(DRAFT, p) as repo:
        repo.verify_target(64 * 1024**2)
    os.utime(DRAFT)
    DRAFT.rename(ACTIVE)
    return dict(p, enabled=True)


def dispatch(req):
    p = json.loads((ACTIVE / "profile").read_text())
    require(HEX.fullmatch(p["repository"]))
    with Transport(ACTIVE, p) as repo:
        repo.verify_target(req["size"])
        if not repo.scratch.is_dir():
            repo.scratch.mkdir(mode=0o700)
        require(shutil.disk_usage(repo.scratch).free > req["size"])
        if "stage" in req:
            return repo.transfer(
                Path(req["stage"]),
                req["checkpoint"],
                req["checkpoint"]["weekly"],
                req["fingerprint"],
            )
        return {}


if __name__ == "__main__":
    os.umask(0o077)
    try:
        require(os.geteuid() != 0)
        if sys.argv[1:] == ["transfer"]:
            result = dispatch(json.load(sys.stdin))
        else:
            require(len(sys.argv) == 1)
            with exclusive(BASE / "setup.lock"):
                result = setup(json.loads(sys.stdin.buffer.read(8193)))
        print(json.dumps(result))
    except Exception:
        print('{"error":true}')
        sys.exit(1)
