#!/bin/bash
# Deterministic routing exercise. Never connect to an installed mailbox or application database.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(psql -XAt -d postgres -c 'SHOW data_directory') == /tmp/pg_virtualenv.*/data/18/regress ]]
createdb jasperone
JASPER_SECRET="$(openssl rand -hex 40)"
export JASPER_SECRET JASPER_HOSTS=localhost JASPER_MODE=development
python backend/manage.py migrate --noinput >/dev/null
python backend/manage.py shell <<'PY'
from uuid import UUID
from core.test_accounts import operator
from customers.models import Customer, Opportunity
from foundation.ledger import verify
from service.intake import receive
from service.models import Delivery, Event, Record
from service.tests import synthetic
from workflows.models import Task

actor = operator()
groups = 12
for group in range(groups):
    contact = dict(business=f"Fixture Studio {group}", email=f"studio{group}@fixture.test")
    restricted = dict(business=f"Restricted Studio {group}", email=f"blocked{group}@fixture.test")
    Customer.objects.create(name=restricted["business"], email=restricted["email"],
                            kind="Business", status="Do Not Engage")
    cases = [
        ("Project", contact, True, False, "Routed"),
        ("Service", contact, True, False, "Linked"),
        ("Contact", contact, True, True, "Routed"),
        ("Contact", contact, True, False, "Needs review"),
        ("Service", contact, False, False, "Needs review"),
        ("Project", restricted, True, False, "Needs review"),
        ("Service", dict(contact, business="Conflicting name"), True, False, "Needs review"),
        ("Project", dict(business=f"Unknown {group}", email=f"unknown{group}@fixture.test",
                         existing="Yes"), True, False, "Needs review"),
    ]
    for offset, (channel, fields, verified, qualified, expected) in enumerate(cases, 1):
        n = group * len(cases) + offset
        message = synthetic(UUID(int=n), f"Synthetic {channel} {n}", channel=channel, **fields)
        def deliver(index):
            return receive(message, actor, verified=verified, qualified=qualified,
                           delivery=UUID(int=1000 + 2*n + index))
        record = deliver(0)
        assert record.status == expected, (group, offset, record.status)
        version = record.version
        assert all((repeat.pk, repeat.version) == (record.pk, version)
                   for repeat in (deliver(0), deliver(1)))
        if expected == "Needs review":
            assert record.details["review"] and not (record.customer_id or record.ticket_id or record.opportunity_id)
        else:
            assert record.customer.email == contact["email"] and record.customer.status == "Prospect"
            if expected == "Linked":
                assert record.ticket.customer_id == record.customer_id
                assert Task.objects.get(service=record.ticket).deadline
            else:
                assert record.opportunity.customer_id == record.customer_id
                assert record.opportunity.stage == "New Inquiry" and record.opportunity.follow_up
    assert Customer.objects.count() == 2*(group+1)

assert Delivery.objects.count() == groups*16
assert Customer.objects.filter(status="Prospect").count() == groups
assert Customer.objects.filter(status="Do Not Engage").count() == groups
assert Opportunity.objects.count() == groups*2
assert Task.objects.count() == groups
assert Record.objects.filter(kind="ticket").count() == groups
assert Record.objects.filter(kind="intake").count() == groups*8
assert Record.objects.filter(status="Needs review").count() == groups*5
assert not Record.objects.filter(kind="order").exists()
assert Event.objects.count() == groups*13
entries, _ = verify()
print(f"{groups*24} attempts, {groups*16} delivery IDs, {groups*8} requests, {groups*5} reviews")
print(f"{groups} Prospects, {groups*2} opportunities, {groups} tickets, {groups} ticket follow-ups")
print(f"Verified {entries} journal entries")
PY
