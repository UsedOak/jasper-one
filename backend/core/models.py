import uuid
from functools import cached_property

from django.db import models


class Event(models.Model):
    target = models.UUIDField(null=True)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created = models.DateTimeField(auto_now_add=True, db_index=True)
    action = models.CharField(max_length=32)
    actor = models.PositiveBigIntegerField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["action"], condition=models.Q(action="production.activated"),
                                    name="one_production_activation")
        ]


class Attempt(models.Model):
    bucket = models.CharField(max_length=64, primary_key=True)
    start = models.DateTimeField()
    failures = models.PositiveIntegerField(default=0)


class Account(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField("auth.User", on_delete=models.PROTECT)
    display = models.CharField(max_length=100)
    photo = models.BinaryField(default=bytes)
    retired = models.BooleanField(default=False)
    required = models.BooleanField(default=False)
    vault_access = models.BooleanField(default=False, db_default=False)
    generation = models.PositiveBigIntegerField(default=1)
    version = models.PositiveBigIntegerField(default=1)
    theme = models.CharField(max_length=8, default="system")
    landing = models.CharField(max_length=24, default="/")
    activity = models.BooleanField(default=True)
    notifications = models.JSONField(default=dict)
    dashboard = models.JSONField(default=dict)
    search = models.JSONField(default=dict)


from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

@receiver(user_logged_in)
def bind_session(sender, user, request, **kwargs):
    from foundation.policy import personal
    if request and personal(user):
        request.session["generation"] = user.account.generation


class IntegrationSetting(models.Model):
    """Administrator-only setup. A saved profile never authorizes a connection."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.CharField(max_length=32, unique=True)
    version = models.PositiveBigIntegerField(default=0)
    sealed = models.BinaryField(default=bytes)
    updated = models.DateTimeField(auto_now=True)


class IntegrationChange(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    setting = models.ForeignKey(IntegrationSetting, on_delete=models.PROTECT)
    actor = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    created = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=32)
    version = models.PositiveBigIntegerField()
    protected_reason = models.BinaryField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["setting", "version"], name="setup_revision")
        ]


class InboxStream(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.CharField(max_length=16)
    account = models.UUIDField()
    activation = models.DateTimeField(null=True)
    checkpoint = models.CharField(max_length=256, default="0")

    @cached_property
    def eligible_from(self):
        from django.conf import settings
        if settings.MODE != "production":
            return self.activation
        from .activation import cutoff
        from django.core.exceptions import PermissionDenied
        start = cutoff()
        if not start or not self.activation:
            raise PermissionDenied("Missing activation evidence.")
        return max(start, self.activation)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["provider", "account"], name="source_account"
            )
        ]


class InboxItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    stream = models.ForeignKey(InboxStream, on_delete=models.PROTECT)
    identity = models.CharField(max_length=64)
    thread = models.CharField(max_length=64)
    fingerprint = models.CharField(max_length=64)
    original = models.BinaryField()
    created = models.DateTimeField(auto_now_add=True)
    kind = models.CharField(max_length=24)
    status = models.CharField(max_length=32)
    version = models.PositiveBigIntegerField(default=1)
    customer = models.ForeignKey(
        "customers.Customer", null=True, on_delete=models.PROTECT
    )
    opportunity = models.OneToOneField("customers.Opportunity", null=True, on_delete=models.PROTECT)
    record = models.ForeignKey("service.Record", null=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["stream", "identity"], name="source_message"
            )
        ]
        indexes = [models.Index(fields=["status", "created"], name="review_queue")]


class InboxChange(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    item = models.ForeignKey(InboxItem, on_delete=models.PROTECT)
    actor = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    action = models.CharField(max_length=32)
    version = models.PositiveBigIntegerField()
    created = models.DateTimeField(auto_now_add=True)
    evidence = models.BinaryField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["item", "version"], name="review_revision")
        ]


class MailSchedule(models.Model):
    """One durable job per configured mailbox. No credentials here."""
    setting = models.OneToOneField(IntegrationSetting,primary_key=True,on_delete=models.PROTECT)
    actor = models.ForeignKey("auth.User",on_delete=models.PROTECT)
    enabled = models.BooleanField(default=False)
    due = models.DateTimeField(null=True)
    lease = models.UUIDField(null=True)
    checked = models.DateTimeField(null=True)
    failures = models.PositiveSmallIntegerField(default=0)
    problem = models.CharField(max_length=160,blank=True)
    imported = models.PositiveIntegerField(default=0)


class WebsiteGate(models.Model):
    """One explicitly scoped website kickoff. External selectors are account-bound digests."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    opportunity = models.OneToOneField("customers.Opportunity", on_delete=models.PROTECT)
    billing = models.ForeignKey(InboxStream, related_name="+", on_delete=models.PROTECT)
    signing = models.ForeignKey(InboxStream, related_name="+", on_delete=models.PROTECT)
    quote = models.CharField(max_length=64, unique=True)
    deposit = models.CharField(max_length=64, unique=True)
    submission = models.CharField(max_length=64, unique=True)
    binding = models.BinaryField()
    version = models.PositiveIntegerField(default=1)
    state = models.CharField(max_length=100, default="Awaiting verification")
    observed = models.DateTimeField(null=True)
    eligible = models.DateTimeField(null=True)
    paid = models.DateTimeField(null=True)
    snapshot = models.ForeignKey(InboxItem, null=True, on_delete=models.PROTECT)
    signal = models.OneToOneField("workflows.Signal", null=True, on_delete=models.PROTECT)


class ProviderLink(models.Model):
    """One explicit purpose and local subject per active external resource."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    stream = models.ForeignKey(InboxStream, on_delete=models.PROTECT)
    binding = models.OneToOneField(InboxItem, on_delete=models.PROTECT, related_name="+")
    snapshot = models.ForeignKey(InboxItem, on_delete=models.PROTECT, null=True, related_name="+")
    subject = models.CharField(max_length=16)
    target = models.UUIDField()
    identity = models.CharField(max_length=64)
    active = models.BooleanField(default=True)
    version = models.PositiveIntegerField(default=1)
    due = models.DateTimeField(null=True)
    lease = models.UUIDField(null=True)
    checked = models.DateTimeField(null=True)
    failures = models.PositiveSmallIntegerField(default=0)
    problem = models.CharField(max_length=160, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["subject", "target"], name="provider_subject"),
            models.Index(fields=["stream", "due"], name="provider_due"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["stream", "identity"], condition=models.Q(active=True),
                                    name="one_active_provider_link")
        ]


class DiscoveryScan(models.Model):
    available = models.JSONField(default=list)
    stream = models.ForeignKey(InboxStream, on_delete=models.PROTECT)
    kind = models.CharField(max_length=12)
    due = models.DateTimeField(null=True)
    lease = models.UUIDField(null=True)
    checked = models.DateTimeField(null=True)
    failures = models.PositiveSmallIntegerField(default=0)
    problem = models.CharField(max_length=160, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["stream", "kind"], name="discovery_scan")]


class DiscoveryRecord(models.Model):
    stream = models.ForeignKey(InboxStream, on_delete=models.PROTECT)
    identity = models.CharField(max_length=64)
    evidence = models.OneToOneField(InboxItem, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["stream", "identity"], name="discovery_identity")]


class BillingSync(models.Model):
    """One outbound assignment per account and newly enrolled customer."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    stream = models.ForeignKey(InboxStream, on_delete=models.PROTECT)
    customer = models.ForeignKey("customers.Customer", on_delete=models.PROTECT)
    enrolled = models.DateTimeField(auto_now_add=True)
    due = models.DateTimeField(null=True, db_index=True)
    checked = models.DateTimeField(null=True)
    revision = models.PositiveIntegerField(default=1)
    failures = models.PositiveSmallIntegerField(default=0)
    problem = models.CharField(max_length=160, blank=True)
    identity = models.CharField(max_length=64, null=True)
    fingerprint = models.CharField(max_length=64, blank=True)
    pending = models.CharField(max_length=64, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["stream", "customer"], name="billing_assignment"),
            models.UniqueConstraint(fields=["stream", "identity"], name="billing_identity"),
        ]


class Observation(models.Model):
    name = models.CharField(primary_key=True, max_length=40)
    attempted = models.DateTimeField()
    success = models.DateTimeField(null=True)
    status = models.CharField(max_length=32)
    facts = models.JSONField(default=dict)
    reliable = models.JSONField(default=dict)


class Operation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor = models.ForeignKey("auth.User", on_delete=models.PROTECT)
    generation = models.PositiveBigIntegerField()
    target = models.CharField(max_length=32)
    state = models.CharField(max_length=24, default="queued")
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["state", "created"], name="operation_queue")]
        constraints = [models.UniqueConstraint(
            fields=["target"], condition=models.Q(state__in=["queued", "running", "uncertain"]),
            name="one_platform_operation"
        )]


class RecoveryPoint(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot = models.CharField(max_length=64, unique=True)
    manifest = models.CharField(max_length=64)
    repository = models.CharField(max_length=64)
    size = models.PositiveBigIntegerField()
    cutoff = models.DateTimeField(db_index=True)
    transferred = models.DateTimeField(auto_now_add=True)
    verified = models.DateTimeField(null=True)
    rehearsed = models.DateTimeField(null=True)
    held = models.BooleanField(default=False)


class NetworkRevision(models.Model):
    """Append-only, one snapshot per confirmed hostname change."""
    revision = models.PositiveBigIntegerField(primary_key=True)
    domains = models.JSONField()
    providers = models.JSONField(default=dict)
    event = models.OneToOneField(Event, on_delete=models.PROTECT)
