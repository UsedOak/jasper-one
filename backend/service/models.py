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
ORDERS = (
    "Draft",
    "Awaiting Authorization",
    "Approved",
    "Scheduled",
    "In Progress",
    "On Hold",
    "Work Completed",
    "Closed",
    "Cancelled",
)
INTAKE = ("Needs review", "Linked", "Routed", "Dismissed")
PREFIX = {"ticket": "TKT", "order": "WO", "intake": "REQ"}
NUMBERING = {"ticket": "service_ticket", "order": "service_order", "intake": "service_intake"}


class Record(Identity):
    kind = m.CharField(max_length=10)
    number = m.PositiveBigIntegerField()
    reference = m.CharField(max_length=32, unique=True, editable=False)
    numbering_revision = m.UUIDField(null=True, blank=True, editable=False)
    version = m.PositiveBigIntegerField(default=1)
    title = m.CharField(max_length=160)
    description = m.TextField(blank=True)
    requester = m.CharField(max_length=150, blank=True)
    source = m.CharField(max_length=32)
    status = m.CharField(max_length=32)
    priority = m.CharField(max_length=20, default="Standard")
    customer = m.ForeignKey("customers.Customer", null=True, on_delete=m.PROTECT)
    ticket = m.ForeignKey("self", null=True, on_delete=m.PROTECT, related_name="linked")
    opportunity = m.OneToOneField(
        "customers.Opportunity", null=True, on_delete=m.PROTECT
    )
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
        return self.reference or f"{PREFIX[self.kind]}-{self.number:06d}"

    def save(self, *args, **kwargs):
        if self._state.adding and not self.reference:
            from django.db import connection

            if not isinstance(self.number, int):
                from configuration.numbering import SEQUENCES

                with connection.cursor() as cur:
                    cur.execute(
                        "SELECT nextval(%s::regclass)", [SEQUENCES[NUMBERING[self.kind]]]
                    )
                    self.number = cur.fetchone()[0]
            from configuration.numbering import assign

            self.reference, self.numbering_revision = assign(
                NUMBERING[self.kind], self.number
            )
        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=m.Q(opportunity=None) | m.Q(kind="intake", status="Routed"),
                name="service_opportunity",
            ),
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
                    | m.Q(
                        kind="intake",
                        status="Routed",
                        opportunity__isnull=False,
                        customer__isnull=False,
                        ticket=None,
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
    request_key = m.UUIDField(null=True, blank=True, editable=False)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["record", "version"], name="service_version"),
            m.UniqueConstraint(
                fields=["record", "actor", "action", "request_key"],
                condition=m.Q(request_key__isnull=False),
                name="service_event_key",
            ),
        ]


class Delivery(Identity):
    record = m.ForeignKey(Record, on_delete=m.PROTECT)
    source = m.CharField(max_length=32)
    message = m.UUIDField()

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["source", "message"], name="service_delivery_unique"
            )
        ]


class Context(Identity):
    record = m.ForeignKey(Record, on_delete=m.PROTECT, related_name="references")
    asset = m.ForeignKey("equipment.Asset", null=True, on_delete=m.PROTECT)
    project = m.ForeignKey("projects.Project", null=True, on_delete=m.PROTECT)
    location = m.ForeignKey("customers.Location", null=True, on_delete=m.PROTECT)
    revision = m.ForeignKey("files.Revision", null=True, on_delete=m.PROTECT)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=(
                    m.Q(asset__isnull=False, project=None, location=None, revision=None)
                    | m.Q(
                        asset=None, project__isnull=False, location=None, revision=None
                    )
                    | m.Q(
                        asset=None, project=None, location__isnull=False, revision=None
                    )
                    | m.Q(
                        asset=None, project=None, location=None, revision__isnull=False
                    )
                ),
                name="service_single_context",
            )
        ]
