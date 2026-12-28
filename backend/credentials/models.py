# ruff: noqa: RUF012
from customers.models import Customer, Identity, Location
from django.db import models as m

CATEGORIES = ("Account", "Network", "Service", "Billing", "Other")
FIELD_KINDS = ("username", "password", "secret", "url", "note", "billing")


class Entry(Identity):
    """Customer credential entry. Descriptive and secret content stays sealed."""

    customer = m.ForeignKey(Customer, on_delete=m.PROTECT, related_name="credentials")
    location = m.ForeignKey(
        Location, on_delete=m.PROTECT, null=True, blank=True, related_name="+"
    )
    website = m.ForeignKey(
        "projects.Website", on_delete=m.PROTECT, null=True, blank=True, related_name="+"
    )
    project = m.ForeignKey(
        "projects.Project", on_delete=m.PROTECT, null=True, blank=True, related_name="+"
    )
    asset = m.ForeignKey(
        "equipment.Asset", on_delete=m.PROTECT, null=True, blank=True, related_name="+"
    )
    expiry = m.DateField(null=True, blank=True, db_index=True)
    archived = m.BooleanField(default=False)
    actor = m.ForeignKey("auth.User", on_delete=m.PROTECT, related_name="+")
    version = m.PositiveBigIntegerField(default=1)
    key_version = m.PositiveSmallIntegerField(default=1)
    sealed = m.BinaryField()
    updated = m.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            m.CheckConstraint(condition=m.Q(version__gt=0), name="credential_version"),
            m.CheckConstraint(
                condition=m.Q(key_version__gt=0), name="credential_key_version"
            ),
        ]
        indexes = [m.Index(fields=["archived", "expiry"], name="credential_expiry")]


class Event(Identity):
    """Append-only metadata-only history row for the shared audit ledger."""

    actor = m.ForeignKey("auth.User", on_delete=m.PROTECT, related_name="+")
    customer = m.ForeignKey(
        Customer, on_delete=m.PROTECT, null=True, blank=True, related_name="+"
    )
    entry = m.ForeignKey(
        Entry, on_delete=m.PROTECT, null=True, blank=True, related_name="events"
    )
    action = m.CharField(max_length=80)
    changes = m.JSONField(default=dict)
