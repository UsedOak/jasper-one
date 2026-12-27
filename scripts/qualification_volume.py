"""Run via test-volume.sh only. Bulk inserts measure read paths, not user writes."""

import json
import re
import resource
from statistics import median
from time import perf_counter

from django.contrib.auth.models import User
from django.db import connection, transaction
from django.utils.timezone import now

from customers.models import Customer, Contact, Person, Opportunity
from equipment.models import Asset
from foundation.ledger import signature, verify
from foundation.models import Audit
from foundation.overview import dashboard
from foundation.search import results
from projects.models import Project
from service.models import Record
from workflows.models import Signal, Task
from workflows.test_rules import outcome
from workflows.engine import overview


def populate(model, count, build):
    for start in range(1, count + 1, 500):
        model.objects.bulk_create(
            [build(i) for i in range(start, min(start + 500, count + 1))]
        )
    if model.objects.count() != count:
        raise ValueError(model.__name__)
    print(model.__name__, count, flush=True)


def measure(name, query):
    samples = []
    for _ in range(20):
        start = perf_counter()
        if not query():
            raise ValueError(name)
        samples.append(round((perf_counter() - start) * 1000, 1))
    print(
        name,
        json.dumps(
            dict(p50=median(samples), p95=sorted(samples)[18], maximum=max(samples))
        ),
        flush=True,
    )


@transaction.atomic
def run():
    with connection.cursor() as cursor:
        cursor.execute("SHOW data_directory")
        if not re.fullmatch(
            r"/tmp/pg_virtualenv\.[^/]+/data/18/regress", cursor.fetchone()[0]
        ):
            raise RuntimeError("Disposable PostgreSQL required")
    actor = User.objects.create_user("Fictional")
    stamp = now()
    populate(
        Customer,
        5000,
        lambda i: Customer(
            name=f"Studio {i}",
            serial=i,
            reference=f"CUS-{i:06}",
            kind="Business",
            status="Client",
        ),
    )
    customers = list(Customer.objects.order_by("serial").values_list("pk", flat=True))
    populate(Person, 10000, lambda i: Person(name=f"Person {i}"))
    people = list(Person.objects.order_by("pk").values_list("pk", flat=True))
    populate(
        Contact,
        10000,
        lambda i: Contact(customer_id=customers[i % 5000], person_id=people[i - 1]),
    )
    populate(
        Opportunity,
        5000,
        lambda i: Opportunity(
            customer_id=customers[i - 1], name=f"Deal {i}", stage="Consultation"
        ),
    )
    populate(
        Asset,
        25000,
        lambda i: Asset(
            customer_id=customers[i % 5000],
            name=f"Router {i}",
            number=i,
            reference=f"EQ-{i:06}",
            serial=f"LABSN{i:06}",
        ),
    )
    populate(
        Project,
        2000,
        lambda i: Project(
            customer_id=customers[i],
            name=f"Office {i}",
            kind="Infrastructure",
            number=i,
            reference=f"PRJ-{i:06}",
        ),
    )
    projects = list(Project.objects.order_by("number").values_list("pk", flat=True))
    populate(
        Record,
        15000,
        lambda i: Record(
            kind="ticket",
            number=i,
            reference=f"TKT-{i:06}",
            title=f"Incident {i}",
            customer_id=customers[i % 5000],
            status="Closed" if i > 100 else "New",
            source="Manual",
            intent=str(i),
        ),
    )
    populate(
        Signal,
        2000,
        lambda i: Signal(
            project_id=projects[i - 1],
            actor=actor,
            token=str(i),
            name="Work requested",
            occurred=stamp,
            origin="Manual",
            context={},
            recipes=[],
            chain=[],
            processed=stamp,
        ),
    )
    signals = dict(Signal.objects.values_list("project_id", "id"))

    def task(i):
        project = projects[i % 2000]
        return Task(
            project_id=project,
            signal_id=signals[project],
            slot=str(i),
            config=outcome(str(i)),
            state="Ready" if i <= 100 else "Completed",
            activated=stamp,
            deadline=stamp,
            original=stamp,
            completed=None if i <= 100 else stamp,
        )

    populate(Task, 100000, task)
    previous = "0" * 64

    def entry(i):
        nonlocal previous
        row = Audit(
            position=i,
            actor=actor,
            action="qualification",
            source="Synthetic",
            entity="project",
            subject=projects[i % 2000],
            origin=str(i),
            previous=previous,
        )
        row.digest = previous = signature(row, None)
        return row

    populate(Audit, 250000, entry)
    if verify() != (250000, previous):
        raise ValueError("Audit mismatch")
    with connection.cursor() as cursor:
        cursor.execute("ANALYZE")
        cursor.execute("SELECT pg_database_size(current_database())")
        print("Database bytes", cursor.fetchone()[0])
    target = Asset.objects.get(number=25000).pk
    measure(
        "Serial search ms",
        lambda: any(
            item["id"] == str(target)
            for group in results("LABSN025000")
            for item in group["items"]
        ),
    )
    measure("Work queue ms", lambda: len(overview()["urgent"]) == 6)
    measure("Dashboard ms", lambda: dashboard()["alertCount"] >= 100)
    print("Python peak KiB", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    transaction.set_rollback(True)


run()
