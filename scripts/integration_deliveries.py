"""Disposable mailbox experiment. No runtime imports this file or accepts its labels."""

import os
from base64 import urlsafe_b64encode
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from math import ceil
from random import Random
from statistics import median
from uuid import UUID

from core.provider_contracts import ReviewRequired, gmail_additions, gmail_fixture_bytes
from core.test_accounts import operator
from customers.models import Customer, Opportunity
from django.contrib.auth.models import User
from django.db import connection, transaction
from foundation.ledger import verify
from rest_framework.exceptions import ValidationError
from service.intake import receive
from service.models import Delivery, Record
from service.tests import synthetic
from workflows.models import Task
from workflows.rules import ZONE, due

SEED = 71219
POLICY = os.environ["ROUTING"]
N = int(os.environ["COHORTS"])
LABELS = (
    "project",
    "service",
    "qualified",
    "copy",
    "unqualified",
    "forward",
    "restricted",
    "shared",
    "conflict",
    "claimed",
    "archived",
    "invalid",
    "ordinary",
    "reply",
    "ignored",
    "spam",
    "bounce",
    "auto",
    "sent",
    "draft",
)
# Independent expected outcomes. One additional message carries the project request.
ACCEPT = {
    "current": {"project", "copy", "service", "qualified"},
    "phone": {"service"},
    "review": set(),
}
CHANNEL = {
    "project": "Project",
    "copy": "Project",
    "qualified": "Contact",
    "unqualified": "Contact",
}
START = datetime(2026, 3, 6, 9, tzinfo=ZONE)


def message_id(group, label):
    return str(100 * group + LABELS.index(label) + 1)


def fixture(group, label):
    key = message_id(group, "project" if label == "copy" else label)
    name = {
        "copy": "project",
        "qualified": "service",
        "unqualified": "service",
        "conflict": "service",
        "reply": "project",
    }.get(label, label)
    fields = {
        "business": f"Studio {name} {group}",
        "email": f"{name}{group}@fixture.test",
    }
    if label == "service":
        fields["phone"] = f"202555{group:04}"
    if label == "conflict":
        fields["phone"] = "3035551234"
    if label == "claimed":
        fields["existing"] = "Yes"
    raw = synthetic(
        UUID(int=int(key)),
        f"Request {key}",
        channel=CHANNEL.get(label, "Service"),
        **fields,
    )
    if label == "invalid":
        raw = b"Malformed fixture"
    # Simulated transport metadata is independent of the body.
    mid = message_id(group, label)
    return {
        "id": mid,
        "raw": urlsafe_b64encode(raw).decode().rstrip("="),
        "thread": message_id(group, "project") if label == "reply" else mid,
        "sender": fields["email"],
        "verified": label != "forward",
        "qualified": label == "qualified",
        "phone": fields.get("phone"),
        "traffic": label if label in LABELS[12:] else "form",
    }


def seed():
    with connection.cursor() as cur:
        cur.execute("SHOW data_directory")
        path = cur.fetchone()[0]
        if not (
            __debug__
            and path.startswith("/tmp/pg_virtualenv.")
            and path.endswith("/data/18/regress")
            and 1 <= N <= 100
            and POLICY in ACCEPT
        ):
            raise RuntimeError(
                "Require disposable PostgreSQL 18 and valid experiment settings"
            )
        cur.execute(
            "CREATE TABLE mailbox (account text PRIMARY KEY, checkpoint bigint)"
        )
        cur.execute("INSERT INTO mailbox VALUES ('fixture',0)")
        cur.execute("""CREATE TABLE inbox (
            account text REFERENCES mailbox, mid text, thread text, state text,
            record uuid REFERENCES service_record, attempts int DEFAULT 0,
            ready int DEFAULT 0, PRIMARY KEY(account,mid))""")
    for group in range(N):
        for name, status in (
            ("service", "Client"),
            ("restricted", "Do Not Engage"),
            ("archived", "Archived"),
            ("shared", "Prospect"),
            ("shared", "Client"),
        ):
            Customer.objects.create(
                name=f"Studio {name} {group}",
                email=f"{name}{group}@fixture.test",
                phone=f"202555{group:04}" if name == "service" else "",
                kind="Business",
                status=status,
            )
    return operator().pk


def history(ids, start):
    pages = []
    for offset in range(0, len(ids), 17):
        entries = [
            {"id": str(start + i + 1), "messagesAdded": [{"message": {"id": mid}}]}
            for i, mid in enumerate(ids[offset : offset + 17], offset)
        ]
        pages.append(
            {
                "historyId": str(start + len(ids)),
                "history": entries,
                "nextPageToken": str(offset + 1),
            }
        )
    del pages[-1]["nextPageToken"]
    return pages


@transaction.atomic
def enqueue(pages, start, mail):
    batch = gmail_additions(pages, str(start))
    with connection.cursor() as cur:
        cur.execute(
            "UPDATE mailbox SET checkpoint=%s WHERE account='fixture' AND checkpoint=%s",
            [batch.checkpoint, start],
        )
        if cur.rowcount != 1:
            raise ReviewRequired("Stale cursor")
        cur.execute(
            """INSERT INTO inbox(account,mid,thread,state)
                       SELECT 'fixture',mid,thread,'pending' FROM unnest(%s::text[],%s::text[])
                       AS batch(mid,thread) ON CONFLICT DO NOTHING""",
            [
                list(batch.message_ids),
                [mail[mid]["thread"] for mid in batch.message_ids],
            ],
        )
        return cur.rowcount


def process(msg, actor):
    kind = msg["traffic"]
    if kind in {"ignored", "spam", "bounce", "auto", "sent", "draft"}:
        return "suppressed", None
    if kind in {"ordinary", "reply"}:
        return "unmatched", None
    trusted = msg["verified"] and POLICY != "review"
    if POLICY == "phone":
        trusted = bool(
            trusted
            and msg["phone"]
            and Customer.objects.filter(
                email=msg["sender"], phone=msg["phone"]
            ).exists()
        )
    try:
        row = receive(
            gmail_fixture_bytes(msg, msg["id"]),
            actor,
            delivery=UUID(int=100000 + int(msg["id"])),
            verified=trusted,
            qualified=msg["qualified"],
        )
    except ValidationError:
        return "malformed", None
    return row.status, row.pk


class WorkerLost(Exception):
    pass


@transaction.atomic
def consume(mid, mail, actor, tick, fail=False):
    with connection.cursor() as cur:
        cur.execute(
            """SELECT attempts FROM inbox WHERE account='fixture' AND mid=%s
                       AND state='pending' AND ready<=%s FOR UPDATE SKIP LOCKED""",
            [mid, tick],
        )
        row = cur.fetchone()
        if not row:
            return False
        attempt = row[0] + 1
        # Simulated 429. Persist delay and limit across worker replacement.
        if mid == "2" and tick < 3:
            state, pk = ("pending" if attempt < 3 else "rate review"), None
        else:
            state, pk = process(mail[mid], actor)
        cur.execute(
            """UPDATE inbox SET state=%s,record=%s,attempts=%s,ready=%s
                       WHERE account='fixture' AND mid=%s""",
            [state, pk, attempt, tick + min(2 ** (attempt - 1), 8), mid],
        )
        if fail:
            raise WorkerLost
        return True


def worker(ids, mail, uid, tick):
    try:
        actor = User.objects.get(pk=uid)
        return sum(consume(mid, mail, actor, tick) for mid in ids)
    finally:
        connection.close()


def exercise(uid, mail):
    rng = Random(SEED)
    ids = list(mail)
    rng.shuffle(ids)
    pages = history(ids, 0)
    try:
        enqueue(pages[:-1], 0, mail)
    except ReviewRequired:
        pass
    else:
        raise AssertionError("Incomplete page accepted")
    assert enqueue(pages, 0, mail) == len(ids)
    try:
        enqueue(pages, 0, mail)
    except ReviewRequired:
        pass
    else:
        raise AssertionError("Stale cursor accepted")
    # Disconnect before commit, then after commit but before acknowledgement.
    actor = User.objects.get(pk=uid)
    try:
        consume("1", mail, actor, 0, fail=True)
    except WorkerLost:
        pass
    assert not Record.objects.exists()
    assert consume("1", mail, actor, 0)
    connection.close()
    assert not consume("1", mail, actor, 0)
    for cycle in range(5):
        if cycle:
            rng.shuffle(ids)
            start = cycle * len(ids)
            assert enqueue(history(ids, start), start, mail) == 0
        with ThreadPoolExecutor(max_workers=3) as pool:
            jobs = [pool.submit(worker, ids[i::3], mail, uid, cycle) for i in range(3)]
            # A competing worker retries the same keys as the first worker.
            jobs.append(pool.submit(worker, ids[:60:3], mail, uid, cycle))
            assert (
                sum(job.result() for job in jobs) == [len(ids) - 1, 1, 0, 1, 0][cycle]
            )
    with connection.cursor() as cur:
        cur.execute("SELECT checkpoint FROM mailbox WHERE account='fixture'")
        assert cur.fetchone() == (5 * len(ids),)
        # Reconcile out-of-order replies only to a matched original from this account.
        for mid, msg in mail.items():
            if msg["traffic"] == "reply":
                cur.execute(
                    """UPDATE inbox reply SET state='thread',record=original.record
                  FROM inbox original JOIN service_record r ON r.id=original.record
                  JOIN customers_customer c ON c.id=r.customer_id
                  WHERE reply.account=original.account AND reply.thread=original.mid
                  AND reply.mid=%s AND reply.state='unmatched' AND c.email=%s
                  AND c.status IN ('Prospect','Client')""",
                    [mid, msg["sender"]],
                )
        cur.execute("SELECT mid,state,record,attempts FROM inbox")
        return {
            mid: (state, record, attempts)
            for mid, state, record, attempts in cur.fetchall()
        }


def check(results):
    assert len(results) == 20 * N
    rows = (
        Record.objects.filter(kind="intake")
        .select_related("customer", "ticket", "opportunity")
        .in_bulk()
    )
    assert len(rows) == 10 * N
    deadlines = dict(Task.objects.values_list("service_id", "deadline"))
    tasks = []
    for group in range(N):
        for label in LABELS:
            mid = message_id(group, label)
            state, pk, attempts = results[mid]
            assert attempts == (3 if mid == "2" else 1), mid
            if label in LABELS[14:]:
                assert (state, pk) == ("suppressed", None), mid
                continue
            if label == "reply" and POLICY == "current":
                assert (state, pk) == (
                    "thread",
                    results[message_id(group, "project")][1],
                ), mid
                tasks.append((None, False))
                continue
            if label in ("reply", "ordinary", "invalid"):
                assert pk is None and state == (
                    "malformed" if label == "invalid" else "unmatched"
                ), mid
                tasks.append(("Mail", True))
                continue
            row = rows[pk]
            if label == "copy":
                assert pk == results[message_id(group, "project")][1], mid
                continue
            assert row.intent == "synthetic:" + str(UUID(int=int(mid))), mid
            held = label not in ACCEPT[POLICY]
            tasks.append((CHANNEL.get(label, "Service"), held))
            if held:
                assert state == "Needs review" and row.details["review"], mid
                assert not (row.customer_id or row.ticket_id or row.opportunity_id), mid
                continue
            name = "project" if label == "project" else "service"
            assert row.customer.email == f"{name}{group}@fixture.test", mid
            assert row.customer.status == (
                "Prospect" if name == "project" else "Client"
            ), mid
            expected = row.created.astimezone(ZONE) + timedelta(days=1)
            while expected.weekday() > 4:
                expected += timedelta(days=1)
            if label == "service":
                assert (
                    state == "Linked" and row.ticket.customer_id == row.customer_id
                ), mid
                assert deadlines[row.ticket_id] == expected, mid
            else:
                assert (
                    state == "Routed" and row.opportunity.customer_id == row.customer_id
                ), mid
                assert (
                    row.opportunity.stage == "New Inquiry"
                    and row.opportunity.follow_up == expected.date()
                ), mid
    assert Delivery.objects.count() == 11 * N
    assert Customer.objects.count() == (5 + (POLICY == "current")) * N
    for profile in Customer.objects.all():
        _, name, group = profile.name.split()
        assert profile.email == f"{name}{group}@fixture.test"
        assert (
            profile.status
            in {
                "service": {"Client"},
                "restricted": {"Do Not Engage"},
                "shared": {"Prospect", "Client"},
                "archived": {"Archived"},
                "project": {"Prospect"},
            }[name]
        )
        assert profile.version == 1 + (
            POLICY == "current" and name in ("project", "service")
        )
    assert Customer.objects.filter(status="Client").count() == 2 * N
    assert Opportunity.objects.count() == 2 * N * (POLICY == "current")
    assert (
        Task.objects.count()
        == Record.objects.filter(kind="ticket").count()
        == N * (POLICY != "review")
    )
    assert not Record.objects.filter(kind="order").exists()
    reviews = sum(held for _, held in tasks)
    print(Counter(state for state, _, _ in results.values()))
    print(
        "attempts",
        100 * N,
        "reviews",
        reviews,
        "accepted",
        sum(bool(channel) for channel, _ in tasks) - reviews,
        "ledger",
        verify()[0],
    )
    return tasks


def available(clock, relief):
    if relief:
        # A second operator works only Fridays from 09:00 to 11:00.
        if clock.weekday() != 4 or clock.hour >= 11:
            clock = clock.replace(hour=9, minute=0) + timedelta(
                days=(4 - clock.weekday()) % 7 or 7
            )
    elif clock.hour >= 17:
        clock = clock.replace(hour=9) + timedelta(days=1)
        while clock.weekday() > 4:
            clock += timedelta(days=1)
    return clock


def timing(tasks, priority, relief=False):
    # A hypothetical staffed queue. Each step consumes two staffed minutes.
    rng = Random(SEED)
    rng.shuffle(tasks)
    queue = []
    for i, (channel, held) in enumerate(tasks):
        if channel is None:
            continue
        at = START + timedelta(days=7 * (i // 250), minutes=i % 250)
        urgent = channel == "Service" and i % 4 == 0
        rule = {
            "unit": "Hours" if priority and urgent else "Business days",
            "amount": 2 if priority and urgent else 1,
            "anchor": "Event",
        }
        queue.append((due(rule, at), i, at, channel, 1 + held))
    workers = [START] * (2 if relief else 1)
    ages = defaultdict(list)
    missed = late = steps = 0
    while queue:
        arrival = min(item[2] for item in queue)
        clock, index = min(
            (available(max(arrival, free), i == 1), i) for i, free in enumerate(workers)
        )
        item = min(item for item in queue if item[2] <= clock)
        queue.remove(item)
        deadline, _, at, channel, cost = item
        ages[channel].append(int((clock.timestamp() - at.timestamp()) / 60))
        missed += clock > deadline
        late += max(0, int((clock.timestamp() - deadline.timestamp()) / 60))
        steps += cost
        workers[index] = clock + timedelta(minutes=2 * cost)
    print(
        "priority",
        priority,
        "relief",
        relief,
        "steps",
        steps,
        "late starts",
        missed,
        "overdue minutes",
        late,
    )
    for channel, values in sorted(ages.items()):
        print(
            channel,
            len(values),
            median(values),
            sorted(values)[ceil(0.95 * len(values)) - 1],
            max(values),
        )


if __name__ == "__main__":
    uid = seed()
    print("v1", POLICY, SEED, START.isoformat(), N, flush=True)
    mail = {message_id(g, l): fixture(g, l) for g in range(N) for l in LABELS}
    tasks = check(exercise(uid, mail))
    for priority in (False, True):
        timing(tasks.copy(), priority)
        timing(tasks.copy(), priority, relief=True)
