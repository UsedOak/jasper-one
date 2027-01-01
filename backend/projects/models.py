from django.db import models as m
from django.db.models.expressions import RawSQL
from customers.models import Identity, Customer, Opportunity, Location
from equipment.models import Asset, Backup
from files.models import Revision

STATES = ["Planning", "In progress", "In review", "On hold", "Completed", "Cancelled"]
KINDS = ["Website", "Infrastructure"]
ROLES = ["Document", "Photo", "Screenshot", "Branding", "Media", "Deliverable"]


def ref(model, optional=False):
    return m.ForeignKey(model, on_delete=m.PROTECT, null=optional, blank=optional)


LIFECYCLES = ("Planned", "Live", "Suspended", "Handed over", "Retired")


class Website(Identity):
    lifecycle = m.CharField(max_length=16, blank=True)
    domain_review = m.BooleanField(default=False)
    customer = m.ForeignKey(Customer, on_delete=m.PROTECT, related_name="sites")
    name = m.CharField(max_length=160)
    domain = m.CharField(max_length=253)
    platform = m.CharField(max_length=100)
    wordpress = m.BooleanField(default=False)
    metadata = m.JSONField(default=dict)
    result = m.JSONField(default=dict)
    version = m.PositiveBigIntegerField(default=1)

    class Meta:
        constraints = [
            m.CheckConstraint(condition=m.Q(lifecycle__in=("",*LIFECYCLES)), name="website_lifecycle"),
            m.UniqueConstraint(fields=["customer", "domain"], name="site_per_customer")
        ]


class SiteDomain(Identity):
    site = ref(Website)
    host = m.CharField(max_length=253)
    primary = m.BooleanField()
    ended = m.DateTimeField(null=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["host"], condition=m.Q(ended=None), name="active_site_host"),
            m.UniqueConstraint(fields=["site"], condition=m.Q(primary=True, ended=None), name="one_primary_host"),
        ]


class SiteEvent(Identity):
    intent = m.UUIDField(null=True, unique=True)
    fingerprint = m.CharField(max_length=64, blank=True)
    site = ref(Website)
    customer = ref(Customer)
    actor = m.ForeignKey("auth.User", on_delete=m.PROTECT, related_name="+")
    action = m.CharField(max_length=32)
    version = m.PositiveBigIntegerField()
    snapshot = m.JSONField(default=dict)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["site", "version"], name="website_revision")
        ]


class Project(Identity):
    number = m.BigIntegerField(
        unique=True,
        editable=False,
        db_default=RawSQL("nextval('projects_number_seq')", ()),
    )
    reference = m.CharField(max_length=32, unique=True, editable=False)
    numbering_revision = m.UUIDField(null=True, blank=True, editable=False)
    customer = ref(Customer)
    location = ref(Location, True)
    origin = ref(Opportunity, True)
    site = ref(Website, True)
    kind = m.CharField(max_length=20)
    name = m.CharField(max_length=160)
    status = m.CharField(max_length=32, default=STATES[0])
    archived = m.BooleanField(default=False)
    version = m.PositiveBigIntegerField(default=1)
    details = m.JSONField(default=dict)
    preview = m.JSONField(default=dict)

    class Meta:
        indexes = [m.Index(fields=["archived", "status", "name"])]
        constraints = [
            m.CheckConstraint(
                condition=m.Q(number__gt=0, status__in=STATES), name="project_state"
            ),
            m.CheckConstraint(
                condition=m.Q(kind="Website", site__isnull=False)
                | m.Q(kind="Infrastructure", site__isnull=True),
                name="project_type",
            ),
        ]

    @property
    def code(self):
        return self.reference or f"PRJ-{self.number:06d}"

    def save(self, *args, **kwargs):
        if self._state.adding and not self.reference:
            if not isinstance(self.number, int):
                from django.db import connection

                with connection.cursor() as cur:
                    cur.execute("SELECT nextval('projects_number_seq')")
                    self.number = cur.fetchone()[0]
            from configuration.numbering import assign

            self.reference, self.numbering_revision = assign("project", self.number)
        super().save(*args, **kwargs)


class Milestone(Identity):
    project = ref(Project)
    name = m.CharField(max_length=160)
    expected = m.DateField(null=True, db_index=True)
    actual = m.DateField(null=True)
    removed = m.BooleanField(default=False)


class Deployment(Identity):
    project = ref(Project)
    asset = ref(Asset)
    placement = m.CharField(max_length=180)
    location = ref(Location, True)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["project", "asset"], name="one_deployment")
        ]


class Configuration(Identity):
    deployment = ref(Deployment)
    backup = ref(Backup)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["deployment", "backup"], name="one_project_backup"
            )
        ]


class Material(Identity):
    project = ref(Project)
    revision = ref(Revision)
    role = m.CharField(max_length=24)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["project", "revision", "role"], name="project_revision_role"
            ),
            m.CheckConstraint(condition=m.Q(role__in=ROLES), name="material_role"),
        ]


class Event(Identity):
    project = ref(Project)
    customer = ref(Customer)
    actor = m.ForeignKey("auth.User", on_delete=m.PROTECT, related_name="+")
    action = m.CharField(max_length=64)
    version = m.PositiveBigIntegerField()
    changes = m.JSONField(default=dict)
    reason = m.CharField(max_length=500, blank=True)


class ProviderService(Identity):
    category = m.CharField(max_length=32)
    resource = m.CharField(max_length=253)
    provider = m.CharField(max_length=180, blank=True)
    payer = m.CharField(max_length=32, default="Unknown")
    renewer = m.CharField(max_length=32, default="Unknown")
    decider = m.CharField(max_length=32, default="Unknown")
    auto_renew = m.CharField(max_length=24, default="Unknown")
    interval = m.CharField(max_length=48, blank=True)
    expected_cents = m.PositiveBigIntegerField(null=True)
    effective = m.DateField(null=True)
    expires = m.DateField(null=True)
    renewal = m.DateField(null=True)
    cancellation = m.DateField(null=True)
    agreement = m.CharField(max_length=180, blank=True)
    notes = m.TextField(blank=True)
    state = m.CharField(max_length=16, default="Draft")
    version = m.PositiveBigIntegerField(default=1)
    cycle = m.PositiveIntegerField(default=1)
    legacy_key = m.CharField(max_length=80, null=True, unique=True)


    class Meta:
        constraints = [
            m.CheckConstraint(condition=m.Q(state__in=("Draft","Active","Discontinued","Transferred")),name="provider_service_status"),
            m.CheckConstraint(condition=m.Q(category__in=("Domain","Hosting","SSL","Maintenance","Other")),name="provider_service_category"),
        ]


class Coverage(Identity):
    service = ref(ProviderService)
    site = ref(Website)
    included_through = m.DateField(null=True)
    agreement = m.CharField(max_length=180, blank=True)
    ended = m.DateTimeField(null=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["service","site"], condition=m.Q(ended=None),
                               name="current_service_site")
        ]


class TermRevision(Identity):
    service = ref(ProviderService)
    actor = m.ForeignKey("auth.User", on_delete=m.PROTECT, related_name="+")
    action = m.CharField(max_length=48)
    version = m.PositiveBigIntegerField()
    reason = m.CharField(max_length=500)
    evidence = m.TextField(blank=True)
    snapshot = m.JSONField()
    intent = m.UUIDField(unique=True)
    fingerprint = m.CharField(max_length=64)

    class Meta:
        constraints = [m.UniqueConstraint(fields=["service","version"], name="service_term_version")]


class RenewalDecision(Identity):
    service = ref(ProviderService)
    coverage = ref(Coverage, True)
    cycle = m.PositiveIntegerField()
    due = m.DateField(db_index=True)
    state = m.CharField(max_length=16, default="Upcoming")
    version = m.PositiveBigIntegerField(default=1)
    follow_up = m.DateField(null=True)
    followed_on = m.DateField(null=True)
    next_check = m.DateField(null=True, db_index=True)
    checked = m.DateTimeField(null=True)
    failures = m.PositiveIntegerField(default=0)
    retry_at = m.DateTimeField(null=True)

    class Meta:
        constraints = [
            m.CheckConstraint(condition=m.Q(state__in=("Upcoming","Ready","Waiting","On hold","Resolved")),name="decision_lifecycle"),
            m.UniqueConstraint(fields=["service","cycle","coverage"], nulls_distinct=False,
                               name="one_decision_per_purpose")
        ]


class RenewalCheckpoint(Identity):
    decision = ref(RenewalDecision)
    due = m.DateField()
    band = m.SmallIntegerField()

    class Meta:
        constraints = [
            m.CheckConstraint(condition=m.Q(band__in=(90,60,30,7,0,-1)),name="renewal_checkpoint_band"),
            m.UniqueConstraint(fields=["decision","due","band"], name="one_renewal_checkpoint")
        ]


class SiteMaterial(Identity):
    site = ref(Website)
    revision = ref(Revision)
    role = m.CharField(max_length=24)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["site","revision","role"], name="site_revision_role"),
            m.CheckConstraint(condition=m.Q(role__in=("Document","Screenshot")),name="site_material_role"),
        ]


class ForegroundCheck(m.Model):
    """One replaceable, short-lived reading per site. Separate from verification."""
    site = m.OneToOneField(Website, primary_key=True, on_delete=m.CASCADE)
    version = m.PositiveBigIntegerField()
    checked = m.DateTimeField()
    category = m.CharField(max_length=24)
    status = m.PositiveSmallIntegerField(null=True)


class SitePreview(m.Model):
    """One replaceable derivative and one coalescing job per website."""
    site = m.OneToOneField(Website, on_delete=m.CASCADE, primary_key=True, related_name="capture")
    domain = m.CharField(max_length=253)
    due = m.DateTimeField(db_index=True)
    attempted = m.DateTimeField(null=True)
    captured = m.DateTimeField(null=True)
    failed = m.BooleanField(default=False)
    manual = m.BooleanField(default=False)
    changed_domain = m.DateTimeField(null=True)
    image = m.BinaryField(null=True)
