"""Synthetic-only. Never contact the installed service or use its credentials."""

import hashlib, json, os, secrets, subprocess, sys, tarfile, tempfile, time, uuid
from datetime import timedelta, datetime, UTC
from pathlib import Path
from repository import Repository, require, digest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def fixture(seed, base):
    # Refuse network sockets in the fixture process before importing application modules.
    calls = []

    def guard(event, args):
        if event == "socket.connect" and not isinstance(args[1], (str, bytes)):
            calls.append(event)
            raise RuntimeError("Network forbidden")

    sys.addaudithook(guard)
    import django

    django.setup()
    from core.models import Account, InboxStream, BillingSync
    from credentials import crypto
    from credentials.models import Entry
    from configuration.models import SettingsRevision
    from customers.models import Customer, Opportunity
    from core.provider_sync import eligible, ReviewRequired
    from django.contrib.auth.models import User
    from django.utils.timezone import now
    from django.conf import settings
    from equipment import vault
    from equipment.models import Asset, Backup
    from files.models import Blob, Revision, Node
    from files.storage import usage
    from foundation import ledger
    from notifications.models import PushSubscription, PushDelivery, Notification
    from notifications.push import seal_subscription_fields, unseal_subscription
    from projects.models import Project
    from service.intake import receive
    from service.tests import synthetic
    from workflows.models import Task, Signal, Recipe
    from workflows.test_rules import spec, outcome
    from unittest.mock import patch
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute("SHOW data_directory")
        require(cur.fetchone()[0].startswith("/tmp/pg_virtualenv."))
    event = synthetic(uuid.UUID(int=8899))
    if seed:
        actor = User.objects.create_superuser("FixtureOwner")
        if not SettingsRevision.objects.exists():
            SettingsRevision.objects.create(
                actor=actor,
                version=1,
                document={"fixture": True},
                reason="Fixture",
                source="seed",
            )
        for name, access in [("Granted", True), ("Revoked", False)]:
            Account.objects.create(
                user=User.objects.create_user(name),
                display=name,
                vault_access=access,
                generation=2,
            )
        c = Customer.objects.create(
            name="Example Studio", kind="Business", status="Client"
        )
        Customer.objects.create(name="Example Lab", kind="Business", status="Client")
        Opportunity.objects.create(
            customer=c, stage="Agreement Pending", name="Site", value="400.00"
        )
        asset = Asset.objects.create(customer=c, name="Example router")
        node = Node.objects.create(name="Plan", current=2)
        for n in (1, 2):
            content = f"example-{n}".encode()
            sha = hashlib.sha256(content).hexdigest()
            (Path(settings.JASPER_STORAGE) / sha).write_bytes(content)
            blob = Blob.objects.create(
                digest=sha, size=len(content), kind="text", pages=1
            )
            Revision.objects.create(
                number=n, node=node, blob=blob, actor=actor, original="example.txt"
            )
            b = Backup(customer=c, asset=asset, actor=actor, revision=n)
            iv = os.urandom(12)
            b.encrypted = iv + vault.cipher().encrypt(
                iv,
                json.dumps(dict(sha256=sha)).encode() + b"\n" + content,
                vault.context(b),
            )
            b.save()
        e = Entry(customer=c, actor=actor, version=2)
        e.sealed = crypto.seal(
            e.pk, 2, 1, {"title": "Synthetic", "fields": [{"value": "fixture"}]}
        )
        e.save()
        project = Project.objects.create(
            customer=c, name="Synthetic", kind="Infrastructure", status="Planning"
        )
        recipe = Recipe.objects.create(
            actor=actor, series=uuid.uuid4(), version=1, spec=spec(outcome("Example"))
        )
        signal = Signal.objects.create(
            token="fixture",
            project=project,
            actor=actor,
            occurred=now(),
            context={},
            recipes=[],
            chain=[],
            processed=now(),
        )
        for slot, state in enumerate(["Held", "Ready"]):
            Task.objects.create(
                project=project,
                recipe=recipe,
                signal=signal,
                slot=slot,
                config={},
                state=state,
                deadline=now() - timedelta(days=1),
            )
        stream = InboxStream.objects.create(
            provider="inkvoice", account=uuid.uuid4(), activation=now()
        )
        BillingSync.objects.create(stream=stream, customer=c, pending="uncertain")
        sub = PushSubscription(
            account=actor.account, label="Fixture", endpoint_hash="a" * 64, generation=1
        )
        seal_subscription_fields(
            sub, "https://example.invalid/test", os.urandom(65), os.urandom(16)
        )
        sub.save()
        notice = Notification.objects.create(
            account=actor.account,
            kind="test",
            priority="Standard",
            source_type="test",
            source_id=uuid.uuid4(),
            subject="Fixture",
            dedupe_key="fixture",
        )
        PushDelivery.objects.create(
            subscription=sub, notification=notice, not_before=now()
        )
        receive(event, actor)
    actor = User.objects.get(is_superuser=True, is_active=True)
    require(
        Account.objects.get(user__username="Granted").vault_access
        and not Account.objects.get(user__username="Revoked").vault_access
    )
    require(usage(verify=True)["objects"] == 2)
    require(crypto.unseal(Entry.objects.get())["title"] == "Synthetic")
    require(all(vault.unpack(b)[1] for b in Backup.objects.all()))
    require(
        unseal_subscription(PushSubscription.objects.get())[0].startswith(
            "https://example.invalid/"
        )
    )

    def state():
        return json.dumps(
            dict(
                head=ledger.verify(),
                opportunities=list(Opportunity.objects.values("id", "value", "stage")),
                customers=list(
                    Customer.objects.order_by("pk").values_list("pk", flat=True)
                ),
                tasks=list(
                    Task.objects.order_by("pk").values(
                        "id", "deadline", "state", "recipe_id"
                    )
                ),
                balances=list(
                    BillingSync.objects.values("id", "pending", "customer_id")
                ),
                floors=list(InboxStream.objects.values("id", "activation")),
                files=list(
                    Revision.objects.order_by("number").values_list(
                        "blob_id", flat=True
                    )
                ),
                settings=list(
                    SettingsRevision.objects.order_by("version").values_list(
                        "id", flat=True
                    )
                ),
                notices=Notification.objects.count(),
                deliveries=PushDelivery.objects.count(),
            ),
            default=str,
            sort_keys=True,
        )

    expected = base / "expected"
    if seed:
        expected.write_text(state())
    else:
        require(state() == expected.read_text())
        from unittest import TestCase

        with (
            patch.object(ledger, "signature", return_value="0" * 64),
            TestCase().assertRaises(ValueError),
        ):
            ledger.verify()
        obj = Path(os.environ["JASPER_STORAGE"]) / Blob.objects.first().digest
        original = obj.read_bytes()
        obj.write_bytes(b"corrupt")
        try:
            with TestCase().assertRaises((OSError, ValueError)):
                usage(verify=True)
        finally:
            obj.write_bytes(original)
        require(usage(verify=True)["objects"] == 2)
        with patch.dict(os.environ, {"CREDENTIALS_DIRECTORY": str(base / "missing")}):
            try:
                crypto.unseal(Entry.objects.get())
            except crypto.VaultKeyUnavailable:
                pass
            else:
                raise AssertionError()
        stream = InboxStream.objects.get(provider="inkvoice")
        try:
            eligible(
                {"created_at": (stream.activation - timedelta(days=1)).isoformat()},
                stream,
                True,
            )
        except ReviewRequired:
            pass
        else:
            raise AssertionError("Historical record accepted")
        (base / "wrong").mkdir()
        (base / "wrong/vault.key").write_bytes(os.urandom(32))
        with patch.dict(os.environ, {"CREDENTIALS_DIRECTORY": str(base / "wrong")}):
            try:
                crypto.unseal(Entry.objects.get())
            except crypto.VaultIntegrityError:
                pass
            else:
                raise AssertionError()
        PushDelivery.objects.filter(status="queued").update(status="cancelled")
        before = state()
        require(receive(event, actor) == receive(event, actor))
        require(
            state() == before
            and not calls
            and not PushDelivery.objects.filter(status="queued").exists()
        )
        require(BillingSync.objects.exclude(pending="").count() == 1)
        print(
            "Restored protected identities, revisions, queue, deadlines, activation and audit. Duplicate intake unchanged. No external connections."
        )


def run(base):
    start = time.monotonic()
    runtime = base / "runtime"
    runtime.mkdir()
    (runtime / "objects").mkdir(mode=0o700)
    (runtime / "vault.key").write_bytes(os.urandom(32))
    (runtime / "push.key").write_bytes(os.urandom(32))
    (runtime / "secret").write_text(secrets.token_hex(36))
    os.environ.update(
        DJANGO_SETTINGS_MODULE="core.settings",
        JASPER_MODE="development",
        JASPER_HOSTS="localhost",
    )

    def setup(path):
        os.environ.update(
            JASPER_SECRET=(path / "secret").read_text(),
            JASPER_STORAGE=str(path / "objects"),
            CREDENTIALS_DIRECTORY=str(path),
        )

    setup(runtime)

    def cmd(*args):
        return subprocess.check_output(args, timeout=120)

    require(
        cmd("psql", "-At", "-d", "postgres", "-c", "SHOW data_directory").startswith(
            b"/tmp/pg_virtualenv."
        )
    )
    for item in (
        "VERSION",
        "scripts/jasper-workflows.timer",
        "scripts/jasper-one.service",
        "scripts/jasper-workflows.service",
        "scripts/jasper-recovery.service",
    ):
        (runtime / Path(item).name).write_bytes((ROOT / item).read_bytes())
    cmd(
        "openssl",
        "req",
        "-nodes",
        "-newkey",
        "ec",
        "-pkeyopt",
        "ec_paramgen_curve:P-256",
        "-x509",
        "-days",
        "1",
        "-subj",
        "/CN=localhost",
        "-keyout",
        runtime / "tls.key",
        "-out",
        runtime / "tls.crt",
    )
    cmd("createdb", "jasperone")
    cmd(sys.executable, "backend/manage.py", "migrate", "--noinput")
    subprocess.run([sys.executable, __file__, "seed", base], check=True)
    s = base / "stage"
    s.mkdir()
    cutoff = datetime.now(UTC)
    cmd("pg_dump", "-Fc", "-f", s / "database.dump", "jasperone")
    with tarfile.open(s / "runtime.tar", "w") as tar:
        tar.add(runtime, arcname="runtime")
    r = base / "repo"
    pw = base / "independent"
    pw.write_text(secrets.token_hex(32))

    def restic(*args):
        return cmd("restic", "-r", r, "--password-file", pw, *args)

    restic("init")
    version = (ROOT / "VERSION").read_text().strip()
    identity = json.loads(restic("cat", "config"))["id"]
    with Repository(r, pw, identity) as repo:
        point = repo.transfer(
            s,
            dict(
                version=version,
                cutoff=cutoff.isoformat(),
                expected=digest(base / "expected"),
            ),
            True,
        )
        from unittest import TestCase
        from unittest.mock import patch
        from repository import exclusive, verify

        tc = TestCase()
        with tc.assertRaises(ValueError):
            with Repository(r, pw, "0" * 64):
                raise AssertionError()
        with tc.assertRaises(FileNotFoundError):
            with Repository(base / "absent", pw, identity):
                raise AssertionError()
        with (
            exclusive(base / "lock"),
            tc.assertRaises(BlockingIOError),
            exclusive(base / "lock"),
        ):
            raise AssertionError()
        with tc.assertRaises(ValueError):
            repo.restore(dict(point, repository="wrong"), base / "wrong-repo", version)
        with patch("repository.shutil.disk_usage") as usage:
            usage.return_value.free = 0
            with tc.assertRaises(ValueError):
                repo.restore(point, base / "no-space", version)
        with tc.assertRaises(ValueError):
            verify(s, point["manifest"], "wrong")
        (s / "database.dump").write_bytes(b"invalid")
        with tc.assertRaises(ValueError):
            verify(s, point["manifest"], version)
        with tc.assertRaises(subprocess.CalledProcessError):
            cmd("pg_restore", "-l", s / "database.dump")
        with (
            patch.object(
                repo, "run", side_effect=subprocess.TimeoutExpired("restic", 1)
            ),
            tc.assertRaises(subprocess.TimeoutExpired),
        ):
            repo.restore(point, base / "interrupted", version)
        out = base / "restored"
        checkpoint = repo.restore(point, out, version)
        require(checkpoint["expected"] == digest(base / "expected"))
        with tarfile.open(out / "runtime.tar") as tar:
            require(all(m.isfile() or m.isdir() for m in tar))
            tar.extractall(out, filter="data")
        for f in runtime.iterdir():
            if f.is_file():
                require(digest(f) == digest(out / "runtime" / f.name))
        setup(out / "runtime")
        cmd(
            "psql",
            "-d",
            "postgres",
            "-c",
            "ALTER DATABASE jasperone RENAME TO original",
        )
        cmd("createdb", "jasperone")
        cmd(
            "pg_restore",
            "-e",
            "--no-owner",
            "--no-privileges",
            "-d",
            "jasperone",
            out / "database.dump",
        )
        subprocess.run([sys.executable, __file__, "verify", base], check=True)
        # Only the newly initialized temporary repository is eligible for this destructive exercise.
        extra = json.loads(
            restic("backup", "--json", s / "database.dump").splitlines()[-1]
        )["snapshot_id"]
        require(extra != point["snapshot"] and r.parent == base)
        restic("forget", extra, "--prune")
        restic("check", "--read-data")
        require(
            hashlib.sha256(
                restic("dump", point["snapshot"], "/manifest.json")
            ).hexdigest()
            == point["manifest"]
        )
        print(
            "Elapsed",
            round(time.monotonic() - start, 1),
            "seconds. Cutoff age",
            round((datetime.now(UTC) - cutoff).total_seconds(), 1),
            "seconds.",
        )


if __name__ == "__main__":
    if len(sys.argv) > 1:
        fixture(sys.argv[1] == "seed", Path(sys.argv[2]))
    else:
        os.umask(0o077)
        with tempfile.TemporaryDirectory() as root:
            run(Path(root))
