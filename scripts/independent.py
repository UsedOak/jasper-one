"""Dedicated root oneshot, gated by local configuration. Accepts no CLI or web arguments."""

import os, json, subprocess, tempfile, shutil, sys
from pathlib import Path
from repository import Repository, exclusive, require

APP = Path("/opt/jasper-one")
ETC = Path("/etc/jasper-one")
MOUNT = Path("/mnt/jasper-recovery")
UNITS = ("jasper-one.service", "jasper-workflows.timer")


def run(*cmd, **kw):
    return subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=kw.pop("timeout", 90),
        check=True,
        **kw,
    ).stdout


def bridge(mode, **data):
    return run(
        "/usr/sbin/runuser",
        "-u",
        "jasperone",
        "--preserve-environment",
        "--",
        str(APP / "venv/bin/python"),
        str(APP / "backend/manage.py"),
        "backup_bridge",
        mode,
        input=json.dumps(data).encode(),
    )


def active(unit):
    return (
        run("systemctl", "show", "-p", "ActiveState", "--value", unit).strip().decode()
    )


def capture(stage):
    states = {unit: active(unit) for unit in UNITS}
    require(set(states.values()) <= {"inactive", "active"})
    stopped = []
    try:
        for unit in reversed(UNITS):
            if states[unit] == "active":
                stopped.append(unit)
                run("systemctl", "stop", unit)
        require(
            active("jasper-workflows.service") == "inactive"
            and all(active(u) == "inactive" for u in UNITS)
        )
        checkpoint = json.loads(bridge("checkpoint"))
        with (stage / "database.dump").open("xb") as dump:
            subprocess.run(
                ["runuser", "-u", "postgres", "--", "pg_dump", "-Fc", "jasperone"],
                stdout=dump,
                stderr=subprocess.PIPE,
                timeout=1200,
                check=True,
            )
        run("pg_restore", "-f", "/dev/null", stage / "database.dump", timeout=1200)
        run(
            "tar",
            "-C",
            "/",
            "-cf",
            stage / "runtime.tar",
            "etc/jasper-one",
            "opt/jasper-one",
            "var/lib/jasper-one",
            *[
                "etc/systemd/system/" + name
                for name in (
                    *UNITS,
                    "jasper-workflows.service",
                    "jasper-recovery.service",
                )
            ],
            "etc/systemd/journald.conf.d/jasper-one.conf",
            timeout=1200,
        )
        return checkpoint
    finally:
        failed = False
        for unit in reversed(stopped):
            try:
                run("systemctl", "start", unit)
                require(active(unit) == "active")
            except (OSError, subprocess.SubprocessError, ValueError):
                failed = True
        require(not failed)


def main():
    require(os.geteuid() == 0 and len(sys.argv) == 1)
    os.umask(0o077)
    with exclusive(Path("/run/jasper-maintenance.lock")):
        job = json.loads(bridge("claim"))
        if not job:
            return
        state = "failed"
        try:
            require(MOUNT.is_mount() and MOUNT.stat().st_dev != APP.stat().st_dev)
            identity = (ETC / "repository.id").read_text().strip()
            for name in (
                "secret",
                "vault.key",
                "push.key",
                "tls.key",
                "tls.crt",
                "development.env",
            ):
                require((ETC / name).stat().st_size > 0)
            with Repository(
                MOUNT / "repository", Path("/etc/jasper-recovery/password"), identity
            ) as repo:
                require(os.stat(MOUNT).st_dev == os.fstat(repo.fd).st_dev)
                size = sum(
                    int(run("du", "-sb", path).split()[0])
                    for path in (APP, "/var/lib/jasper-one", ETC)
                )
                size += int(
                    run(
                        "runuser",
                        "-u",
                        "postgres",
                        "--",
                        "psql",
                        "-XAt",
                        "jasperone",
                        "-c",
                        "SELECT pg_database_size(current_database())",
                    )
                )
                require(
                    shutil.disk_usage("/var/cache/jasper-stage").free > size * 3
                    and shutil.disk_usage(repo.fd).free > size
                )
                state = "uncertain"
                with tempfile.TemporaryDirectory(
                    prefix="capture-", dir="/var/cache/jasper-stage"
                ) as tmp:
                    stage = Path(tmp)
                    checkpoint = capture(stage)
                    point = repo.transfer(stage, checkpoint, checkpoint["weekly"])
            bridge("record", id=job, point=point)
        except Exception:
            bridge("record", id=job, state=state)
            raise SystemExit(
                "Backup incomplete. Check service state and reconcile locally."
            ) from None


if __name__ == "__main__":
    main()
