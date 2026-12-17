"""Check a Stage 3 -> 4 upgrade or a Stage 4 reinstall. Only emit table names and counts."""
import hashlib
import re
import subprocess
import sys
from collections import Counter

META = {"django_content_type", "django_migrations", "auth_permission"}
MODELS = {"asset", "attachment", "backup", "label", "event", "warranty"}
INCREMENTS = {"django_content_type_id_seq": 6, "auth_permission_id_seq": 24,
              "django_migrations_id_seq": 1}


def require(ok, detail):
    if not ok:
        raise SystemExit("STOP: " + detail)


def snapshot(command):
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
                    rows[current][hashlib.sha256(line).digest()] += 1
            elif match := re.match(rb"COPY public\.(\w+) ", line):
                current = match[1].decode()
                rows[current] = Counter()
            elif match := re.match(rb"SELECT pg_catalog.setval\('public\.(\w+)', (\d+), (true|false)\);", line):
                sequences[match[1].decode()] = (int(match[2]), match[3] == b"true")
        require(p.wait() == 0 and current is None, "unreadable database snapshot")
    require(META | {"auth_user", "customers_customer", "files_node", "core_event"} <= rows.keys(),
            "missing baseline tables")
    require(INCREMENTS.keys() <= sequences.keys(), "missing metadata sequences")
    return rows, sequences


def verify(old, live):
    before, seq = old
    after, now = live
    upgrade = "equipment_asset" not in before
    extra = {"equipment_" + name for name in MODELS} if upgrade else set()
    require(after.keys() == before.keys() | extra, "unexpected schema changes")
    require(all(not after[t] for t in extra), "unexpected equipment data")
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
        types = {row[0]: row[2] for row in added("django_content_type") if row[1] == "equipment"}
        require(len(added("django_content_type")) == 6 and set(types.values()) == MODELS,
                "unexpected content types")
        expected = {(pk, verb + "_" + model) for pk, model in types.items()
                    for verb in ("add", "change", "delete", "view")}
        permissions = added("auth_permission")
        require(len(permissions) == 24 and {(r[2], r[3]) for r in permissions} == expected,
                "unexpected permission changes")
        require([r[1:3] for r in added("django_migrations")] == [("equipment", "0001_initial")],
                "unexpected migration changes")
        seq = dict(seq, equipment_number_seq=(1, False))
        for name, delta in INCREMENTS.items():
            seq[name] = (seq[name][0] + delta, True)
    require(now == seq, "sequence mismatch " + ", ".join(
        n for n in sorted(now.keys() | seq.keys()) if now.get(n) != seq.get(n)))
    print("Verified existing rows, grants metadata and sequences.",
          "Expected additions: 6 types, 24 permissions, 1 migration." if upgrade else "No additions.")


if __name__ == "__main__":
    baseline = snapshot(["sudo", "pg_restore", "--data-only", "-f", "-", sys.argv[1]])
    current = snapshot(["sudo", "-u", "postgres", "pg_dump", "--no-owner", "jasperone"])
    verify(baseline, current)
