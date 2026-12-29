from django.db import models as m
from django.db.models import Q, F
from customers.models import Identity


def link(target, optional=True):
    return m.ForeignKey(target, null=optional, on_delete=m.PROTECT, related_name="+")


class Schedule(Identity):
    retry_at = m.DateTimeField(null=True, db_index=True)
    failures = m.PositiveIntegerField(default=0)
    vendor = m.CharField(max_length=180)
    category = m.CharField(max_length=48)
    cents = m.PositiveBigIntegerField()
    anchor = m.DateField()
    next_due = m.DateField(null=True, db_index=True)
    interval = m.PositiveIntegerField()
    until = m.DateField(null=True)
    paused = m.BooleanField(default=False)
    version = m.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=Q(interval__in=[1, 3, 6, 12], cents__gt=0), name="finance_schedule_bounds"
            ),
            m.CheckConstraint(
                condition=Q(until=None) | Q(until__gte=F("anchor")), name="finance_schedule_order"
            ),
        ]


class Occurrence(Identity):
    schedule = link(Schedule, False)
    nominal = m.DateField(db_index=True)
    expected = m.PositiveBigIntegerField()
    state = m.CharField(max_length=16, default="Review")
    version = m.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["schedule", "nominal"], name="finance_period"),
            m.CheckConstraint(
                condition=Q(state__in=["Review", "Skipped", "Recorded"]),
                name="finance_occurrence_state",
            ),
        ]


class Expense(Identity):
    discarded = m.BooleanField(default=False)
    reference = m.CharField(max_length=32, unique=True)
    vendor = m.CharField(max_length=180)
    category = m.CharField(max_length=48)
    paid = m.DateField(null=True, db_index=True)
    cents = m.PositiveBigIntegerField()
    description = m.TextField(blank=True)
    transaction = m.CharField(max_length=180, blank=True)
    customer = link("customers.Customer")
    site = link("projects.Website")
    service = link("projects.ProviderService")
    status = m.CharField(max_length=16)
    credit = link("self")
    version = m.PositiveIntegerField(default=1)
    renewal = m.OneToOneField("projects.RenewalDecision", null=True, on_delete=m.PROTECT)
    occurrence = m.OneToOneField(Occurrence, null=True, on_delete=m.PROTECT)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=Q(status="Draft")
                | Q(status__in=["Posted", "Reversed"], paid__isnull=False),
                name="expense_paid_status",
            ),
            m.CheckConstraint(condition=Q(cents__gt=0), name="expense_positive"),
            m.CheckConstraint(
                condition=Q(renewal=None) | Q(occurrence=None), name="single_expense_source"
            ),
        ]
        indexes = [m.Index(fields=["vendor", "paid", "cents"], name="expense_duplicate")]


class SourceClaim(Identity):
    """A payment can cover one occurrence and one provider cycle, never two of either."""
    expense = m.ForeignKey(Expense, on_delete=m.PROTECT, related_name="claims")
    renewal = link("projects.RenewalDecision")
    occurrence = link(Occurrence)
    released = m.DateTimeField(null=True)

    class Meta:
        constraints = [
            m.CheckConstraint(condition=Q(renewal=None, occurrence__isnull=False) |
                              Q(occurrence=None, renewal__isnull=False), name="one_claim_source"),
            *[m.UniqueConstraint(fields=[field], condition=Q(released=None),
                                 name="active_source_"+field) for field in ("renewal","occurrence")],
            *[m.UniqueConstraint(fields=["expense"], condition=Q(released=None, **{field+"__isnull":False}),
                                 name="one_claim_"+field) for field in ("renewal","occurrence")],
        ]


class Allocation(Identity):
    expense = m.ForeignKey(Expense, on_delete=m.PROTECT, null=True, related_name="splits")
    schedule = m.ForeignKey(Schedule, on_delete=m.PROTECT, null=True, related_name="splits")
    occurrence = m.ForeignKey(Occurrence, on_delete=m.PROTECT, null=True, related_name="splits")
    revision = m.PositiveIntegerField()
    cents = m.PositiveBigIntegerField()
    project = link("projects.Project")
    site = link("projects.Website")
    overhead = m.BooleanField(default=False)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=Q(cents__gt=0)
                & (
                    Q(project__isnull=False, site=None, overhead=False)
                    | Q(project=None, site__isnull=False, overhead=False)
                    | Q(project=None, site=None, overhead=True)
                ),
                name="allocation_target",
            ),
            m.CheckConstraint(
                condition=Q(expense__isnull=False, schedule=None, occurrence=None)
                | Q(expense=None, schedule__isnull=False, occurrence=None)
                | Q(expense=None, schedule=None, occurrence__isnull=False),
                name="allocation_source",
            ),
        ]


class Receipt(Identity):
    expense = m.ForeignKey(Expense, on_delete=m.PROTECT, related_name="receipts")
    blob = link("files.Blob", False)
    name = m.CharField(max_length=160)
    actor = link("auth.User", False)
    number = m.PositiveIntegerField()

    class Meta:
        constraints = [m.UniqueConstraint(fields=["expense", "number"], name="receipt_revision")]


class Work(Identity):
    actor = link("auth.User", False)
    project = link("projects.Project", False)
    category = m.CharField(max_length=100)
    notes = m.TextField(blank=True)
    day = m.DateField(db_index=True)
    start = m.DateTimeField(null=True)
    end = m.DateTimeField(null=True)
    seconds = m.PositiveBigIntegerField(null=True)
    version = m.PositiveIntegerField(default=1)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["actor"], condition=Q(seconds=None), name="one_running_timer"
            ),
            m.CheckConstraint(
                condition=Q(start__isnull=False, end=None, seconds=None)
                | (
                    Q(seconds__isnull=False, seconds__gt=0)
                    & (
                        Q(start=None, end=None)
                        | Q(start__isnull=False, end__isnull=False, end__gt=F("start"))
                    )
                ),
                name="valid_work",
            ),
        ]
        indexes = [m.Index(fields=["actor", "start", "end"], name="work_intervals")]


class Mileage(Identity):
    actor = link("auth.User", False)
    day = m.DateField(db_index=True)
    hundredths = m.PositiveBigIntegerField()
    purpose = m.CharField(max_length=240)
    notes = m.TextField(blank=True)
    project = link("projects.Project")
    customer = link("customers.Customer")

    class Meta:
        constraints = [m.CheckConstraint(condition=Q(hundredths__gt=0), name="positive_distance")]


class Revision(Identity):
    actor = link("auth.User", False)
    subject = m.UUIDField(db_index=True)
    action = m.CharField(max_length=48)
    reason = m.CharField(max_length=500)
    intent = m.UUIDField(unique=True)
    fingerprint = m.CharField(max_length=64)
    snapshot = m.JSONField()
    result = m.JSONField()


class PaymentReview(Identity):
    identity = m.CharField(max_length=64)
    snapshot = link("core.InboxItem", False)
    cents = m.PositiveBigIntegerField()
    version = m.PositiveIntegerField()

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["identity", "version"], name="reviewed_payment_version"),
            m.CheckConstraint(condition=Q(cents__gt=0), name="reviewed_positive_payment"),
        ]


class PaymentShare(Identity):
    review = m.ForeignKey(PaymentReview, on_delete=m.PROTECT, related_name="shares")
    project = link("projects.Project", False)
    cents = m.PositiveBigIntegerField()

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["review", "project"], name="one_payment_share"),
            m.CheckConstraint(condition=Q(cents__gt=0), name="payment_share_positive"),
        ]
