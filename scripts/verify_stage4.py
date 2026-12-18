"""Check a Stage 3 -> 4 upgrade, refinement release or reinstall. Only emit table names and counts."""

import hashlib
import re
import subprocess
import sys
from collections import Counter

META = {"django_content_type", "django_migrations", "auth_permission"}
MODELS = {"asset", "attachment", "backup", "label", "event", "warranty"}
INCREMENTS = {
    "django_content_type_id_seq": 6,
    "auth_permission_id_seq": 24,
    "django_migrations_id_seq": 1,
}


def require(ok, detail):
    if not ok:
        raise SystemExit("STOP: " + detail)


IDENTITIES = {"files_blob", "files_revision", "files_link", "files_event"}


ADDITIONS = {
    "customers_customer": {b"acquisition": b"Unrecorded", b"referrer_id": b"\\N"},
    "equipment_asset": {
        b"category": b"General equipment",
        b"placement": b"",
        b"notes": b"",
        b"inventory": b"[]",
    },
}
ACCEPTANCE = {("customers", "0003_acceptance"), ("equipment", "0002_acceptance")}


def acceptance_needed(old):
    migrations = {(r[1], r[2]) for r in old[0]["django_migrations"]}
    return "foundation_audit" in old[0] and not (migrations & ACCEPTANCE)


def snapshot(command, legacy=False, acceptance=False):
    rows, sequences = {}, {}
    current = None
    with subprocess.Popen(command, stdout=subprocess.PIPE) as p:
        for raw in p.stdout:
            line = raw.rstrip(b"\n")
            if current:
                if line == b"\\.":
                    current = None
                elif current in META:
                    rows[current][tuple(line.decode().split("\t"))] += 1
                else:
                    if acceptance and current in ADDITIONS:
                        fields = line.split(b"\t")
                        require(len(fields) == len(columns), "unexpected column count")
                        for key, default in ADDITIONS[current].items():
                            require(
                                fields[columns.index(key)] == default,
                                "unexpected default in " + current,
                            )
                        line = b"\t".join(
                            x
                            for key, x in zip(columns, fields)
                            if key not in ADDITIONS[current]
                        )
                    if legacy and current in IDENTITIES and appended:
                        line, identity = line.rsplit(b"\t", 1)
                        require(
                            bool(re.fullmatch(rb"[0-9a-f-]{36}", identity)),
                            "missing permanent identity",
                        )
                    rows[current][hashlib.sha256(line).digest()] += 1
            elif match := re.match(rb"COPY public\.(\w+) ", line):
                current = match[1].decode()
                rows[current] = Counter()
                if acceptance and current in ADDITIONS:
                    columns = line.split(b"(", 1)[1].split(b")", 1)[0].split(b", ")
                    require(
                        ADDITIONS[current].keys() <= set(columns),
                        "missing acceptance fields",
                    )
                appended = b", identity) FROM stdin;" in line
            elif match := re.match(
                rb"SELECT pg_catalog.setval\('public\.(\w+)', (\d+), (true|false)\);",
                line,
            ):
                sequences[match[1].decode()] = (int(match[2]), match[3] == b"true")
        require(p.wait() == 0 and current is None, "unreadable database snapshot")
    require(
        META | {"auth_user", "customers_customer", "files_node", "core_event"}
        <= rows.keys(),
        "missing baseline tables",
    )
    require(INCREMENTS.keys() <= sequences.keys(), "missing metadata sequences")
    return rows, sequences


def verify(old, live):
    before, seq = old
    after, now = live
    if acceptance_needed(old) and "foundation_audit" in after:
        new = after["django_migrations"] - before["django_migrations"]
        require(
            sum(new.values()) == len(ACCEPTANCE)
            and {(r[1], r[2]) for r in new} == ACCEPTANCE,
            "unexpected migrations",
        )
        before["django_migrations"].update(new)
        key = "django_migrations_id_seq"
        seq[key] = (seq[key][0] + len(ACCEPTANCE), True)
        print("Verified acceptance defaults and migrations.")
    refinement = "equipment_asset" in before and "foundation_audit" in after
    module = "foundation" if refinement else "equipment"
    models = {"audit", "business"} if refinement else MODELS
    migrations = [(module, "0001_initial")]
    if refinement:
        migrations.extend([("files", "0002_identities"), (module, "0002_integrity")])
    upgrade = module + ("_audit" if refinement else "_asset") not in before
    extra = {module + "_" + name for name in models} if upgrade else set()
    require(after.keys() == before.keys() | extra, "unexpected schema changes")
    require(all(not after[t] for t in extra), "unexpected new ledger or module data")
    for t in sorted(before):
        if t in {"django_session", "core_attempt"}:
            continue  # transient sessions and throttle windows
        if upgrade and t in META:
            require(not (before[t] - after[t]), "previous metadata changed in " + t)
        else:
            require(before[t] == after[t], "record mismatch in " + t)
    if upgrade:

        def added(t):
            return list((after[t] - before[t]).elements())

        types = {
            row[0]: row[2] for row in added("django_content_type") if row[1] == module
        }
        require(
            len(added("django_content_type")) == len(models)
            and set(types.values()) == models,
            "unexpected content types",
        )
        expected = {
            (pk, verb + "_" + model)
            for pk, model in types.items()
            for verb in ("add", "change", "delete", "view")
        }
        permissions = added("auth_permission")
        require(
            len(permissions) == len(expected)
            and {(r[2], r[3]) for r in permissions} == expected,
            "unexpected permission changes",
        )
        require(
            sorted(r[1:3] for r in added("django_migrations")) == sorted(migrations),
            "unexpected migration changes",
        )
        if not refinement:
            seq = dict(seq, equipment_number_seq=(1, False))
        increments = dict(
            zip(INCREMENTS, (len(models), len(expected), len(migrations)), strict=True)
        )
        for name, delta in increments.items():
            seq[name] = (seq[name][0] + delta, True)
    require(
        now == seq,
        "sequence mismatch "
        + ", ".join(
            n for n in sorted(now.keys() | seq.keys()) if now.get(n) != seq.get(n)
        ),
    )
    print(
        "Verified existing rows, grants metadata and sequences.",
        "Only expected module registrations, permissions and migrations added."
        if upgrade
        else "No additions.",
    )


if __name__ == "__main__":
    baseline = snapshot(["sudo", "pg_restore", "--data-only", "-f", "-", sys.argv[1]])
    current = snapshot(
        ["sudo", "-u", "postgres", "pg_dump", "--no-owner", "jasperone"],
        legacy="foundation_audit" not in baseline[0],
        acceptance=acceptance_needed(baseline),
    )
    verify(baseline, current)
