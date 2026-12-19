from customers.models import Identity
from django.db import models as m
from workflows.rules import PRIORITIES

TICKETS = (
    "New",
    "In Review",
    "In Progress",
    "Awaiting Customer",
    "Awaiting Third Party",
    "Work Order Created",
    "Resolved",
    "Closed",
    "Cancelled",
)
ORDERS = ("Draft", "Awaiting Authorization", "Cancelled")
INTAKE = ("Needs review", "Linked", "Dismissed")
PREFIX = {"ticket": "TKT", "order": "WO", "intake": "REQ"}


class Record(Identity):
    kind = m.CharField(max_length=10)
    number = m.PositiveBigIntegerField()
    version = m.PositiveBigIntegerField(default=1)
    title = m.CharField(max_length=160)
    description = m.TextField(blank=True)
    requester = m.CharField(max_length=150, blank=True)
    source = m.CharField(max_length=32)
    status = m.CharField(max_length=32)
    priority = m.CharField(max_length=20, default="Standard")
    customer = m.ForeignKey("customers.Customer", null=True, on_delete=m.PROTECT)
    ticket = m.ForeignKey("self", null=True, on_delete=m.PROTECT, related_name="linked")
    assigned = m.ForeignKey("auth.User", null=True, on_delete=m.PROTECT)
    updated = m.DateTimeField(auto_now=True)
    revision = m.PositiveIntegerField(default=1)
    archived = m.BooleanField(default=False)
    # Keys identify a single creation intent, including synthetic delivery replays.
    intent = m.CharField(max_length=100, unique=True)
    fingerprint = m.CharField(max_length=64)
    details = m.JSONField(default=dict)

    @property
    def code(self):
        return f"{PREFIX[self.kind]}-{self.number:06d}"

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["kind", "number"], name="service_reference"),
            m.CheckConstraint(
                condition=m.Q(priority__in=PRIORITIES, number__gt=0, version__gt=0),
                name="service_values",
            ),
            m.CheckConstraint(
                condition=(
                    m.Q(kind="ticket", status__in=TICKETS, ticket=None)
                    | m.Q(
                        kind="order",
                        status__in=ORDERS,
                        ticket__isnull=False,
                        customer__isnull=False,
                    )
                    | m.Q(kind="intake", status="Linked", ticket__isnull=False)
                    | m.Q(
                        kind="intake",
                        status__in=["Needs review", "Dismissed"],
                        ticket=None,
                    )
                ),
                name="service_states",
            ),
        ]
        indexes = [m.Index(fields=["kind", "status", "updated"])]


class Event(Identity):
    record = m.ForeignKey(Record, on_delete=m.PROTECT, related_name="history")
    customer = m.ForeignKey(
        "customers.Customer", null=True, on_delete=m.PROTECT, related_name="+"
    )
    actor = m.ForeignKey("auth.User", on_delete=m.PROTECT, related_name="+")
    action = m.CharField(max_length=64)
    reason = m.CharField(max_length=1000, blank=True)
    version = m.PositiveBigIntegerField()
    snapshot = m.JSONField()

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["record", "version"], name="service_version")
        ]
