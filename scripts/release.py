"""Evidence and compatibility checks shared by the installer and disposable rehearsals."""

import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime, UTC
from pathlib import Path

DEV4 = "bfea97d4304f62cb275e97b60827e048d661a917"
PHASES = ("prepared", "paused", "migrating", "migrated", "activating", "verified")


def require(value, message):
    if not value:
        raise SystemExit(message)


def git(*args):
    return subprocess.check_output(["git", *args], text=True, timeout=30).strip()


def source_version():
    return Path("VERSION").read_text().strip()


def source(build):
    require(
        re.fullmatch("[0-9a-f]{40}", build) and git("rev-parse", "HEAD") == build,
        "Select the pinned commit.",
    )
    require(
        not git("status", "--porcelain", "--untracked-files=no"),
        "Tracked changes present.",
    )
    branch = git("branch", "--show-current")
    require(
        branch in ("main", "codex/stage10-qualification"), "Unsupported release branch."
    )
    require(
        git("remote", "get-url", "origin").removesuffix(".git")
        in (
            "https://github.com/UsedOak/jasper-one",
            "git@github.com:UsedOak/jasper-one",
        ),
        "Unrecognized release source.",
    )
    refs = git("ls-remote", "origin", "refs/heads/main", "refs/heads/" + branch)
    remote = {
        ref.split("refs/heads/")[1]: sha
        for sha, ref in (r.split() for r in refs.splitlines())
    }
    require(remote.get(branch) == build, "Cannot confirm the remote revision.")
    return dict(
        build=build,
        branch=branch,
        main=remote.get("main"),
        version=source_version(),
        at=datetime.now(UTC).isoformat(),
    )


def package(build, root=Path(".")):
    manifest = json.loads((root / "publication.json").read_text())
    require(
        re.fullmatch("[0-9a-f]{40}", build)
        and manifest.get("build") == build
        and manifest.get("version") == source_version()
        and (root / "frontend/dist/index.html").is_file()
        and (root / "frontend/dist/assets").is_dir(),
        "Package does not match the requested release.",
    )
    return manifest


def preflight(app, free):
    require(free >= 2 * 1024**3, "Leave at least 2 GiB free.")
    require(not app.is_symlink(), "Invalid application root.")
    if (app / "VERSION").exists():
        prior = (app / "VERSION").read_text().strip()
        require(
            re.fullmatch(r"0\.8\.0-dev\.17|0\.9\.0-dev\.[1-8]|0\.10\.0-dev\.[1-4]|1\.0\.0(-rc\.[123])?|1\.0\.[123]|1\.1\.0|1\.2\.[01234]|1\.[34]\.0|1\.5\.[0123]", prior),
            "Unsupported upgrade or downgrade.",
        )


def phase(app, build, name):
    require(name in PHASES, "Unknown installation phase.")
    require(re.fullmatch("[0-9a-f]{40}", build), "Invalid source identity.")
    stamp = datetime.now(UTC).isoformat()
    record = dict(build=build, version=source_version(), at=stamp, phase=name)
    path = app / "activation.json"
    if path.exists():
        old = json.loads(path.read_text())
        if name == "prepared":
            # The owner can retry the specific post-migration dev.4 verification failure.
            repair = (
                old.get("phase") == "migrated"
                and old.get("build") == DEV4
                and old.get("version") == "0.9.0-dev.4"
                and record["version"] == "0.9.0-dev.5"
                and (app / "VERSION").read_text().strip() == old["version"]
                and json.loads((app / "installation.json").read_text()).get("build")
                == DEV4
            )
            if repair:
                record["resumed_from"] = DEV4
            require(
                old["phase"] == "verified" or old["build"] == build or repair,
                "Resume the interrupted build first.",
            )
        else:
            if old.get("resumed_from") == DEV4:
                record["resumed_from"] = DEV4
            require(
                old["build"] == build
                and PHASES.index(name) == PHASES.index(old["phase"]) + 1,
                "Out of order activation.",
            )
    else:
        require(name == "prepared", "Missing preflight.")
    temp = app / ".activation.tmp"
    with temp.open("w") as f:
        os.fchmod(f.fileno(), 0o644)
        json.dump(record, f)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp, path)
    fd = os.open(app, os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


if __name__ == "__main__":
    app = Path("/opt/jasper-one")
    if sys.argv[1] == "check":
        preflight(app, shutil.disk_usage("/opt").free)
        print(json.dumps(source(sys.argv[2])))
    elif sys.argv[1] == "package":
        preflight(app, shutil.disk_usage("/opt").free)
        print(json.dumps(package(sys.argv[2])))
    elif sys.argv[1] == "resume":
        old = json.loads((app / "activation.json").read_text())
        require(
            old["phase"] in ("paused", "migrating") and old["build"] == sys.argv[2],
            "Unrecognized prior schema.",
        )
    else:
        phase(app, sys.argv[2], sys.argv[1])
