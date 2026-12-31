import uuid
from django.conf import settings
from django.db import models
from django.db.models.expressions import RawSQL

from foundation.catalog import SOURCES
RELATIONSHIPS = ["Lead", "Prospect", "Onboarding", "Client", "Former Client",
                 "Archived", "Do Not Engage"]
STAGES = ["New Inquiry", "Consultation", "Scope Development", "Quote Sent",
          "Agreement Pending", "Accepted", "Converted", "Lost", "Deferred"]
KINDS = ["Business", "Individual"]


def choice(values):
    return models.CharField(max_length=32, choices=[(v, v) for v in values])


class Identity(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True


class Customer(Identity):
    serial = models.BigIntegerField(unique=True, editable=False,
        db_default=RawSQL("nextval('customers_number_seq')", ()))
    reference = models.CharField(max_length=32, unique=True, editable=False)
    numbering_revision = models.UUIDField(null=True, blank=True, editable=False)
    version = models.PositiveBigIntegerField(default=1, editable=False)
    updated = models.DateTimeField(auto_now=True)
    name = models.CharField(max_length=180, db_index=True)
    kind = choice(KINDS)
    status = choice(RELATIONSHIPS)
    hours = models.CharField(max_length=200,blank=True,db_default="")
    appointments = models.CharField(max_length=300,blank=True,db_default="")
    legal_name = models.CharField(max_length=200, blank=True)
    industry = models.CharField(max_length=120, blank=True)
    website = models.URLField(blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    source = models.CharField(max_length=120, blank=True)
    acquisition = models.CharField(max_length=48, choices=[(x,x) for x in SOURCES], default=SOURCES[0])
    referrer = models.ForeignKey("self",null=True,blank=True,on_delete=models.PROTECT,related_name="referrals")
    preferences = models.CharField(max_length=500, blank=True)
    tags = models.CharField(max_length=250, blank=True)
    notes = models.TextField(max_length=4000, blank=True)
    contacts = models.ManyToManyField("Person", through="Contact", related_name="customers")

    @property
    def number(self):
        return self.reference or f"CUS-{self.serial:06d}"

    def save(self, *args, **kwargs):
        if self._state.adding and not self.reference:
            if not isinstance(self.serial, int):
                from django.db import connection

                with connection.cursor() as cur:
                    cur.execute("SELECT nextval('customers_number_seq')")
                    self.serial = cur.fetchone()[0]
            from configuration.numbering import assign

            self.reference, self.numbering_revision = assign("customer", self.serial)
        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(acquisition__in=SOURCES),name="valid_acquisition"),
            models.CheckConstraint(condition=~models.Q(referrer=models.F("pk")),name="distinct_referrer"),
            models.CheckConstraint(condition=models.Q(referrer=None)|models.Q(acquisition__in=SOURCES[1:3]),name="referral_kind"),
            models.CheckConstraint(condition=models.Q(status__in=RELATIONSHIPS), name="customer_status"),
            models.CheckConstraint(condition=models.Q(kind__in=KINDS), name="customer_kind"),
            models.CheckConstraint(condition=models.Q(serial__gt=0), name="positive_customer_number"),
        ]


class Person(Identity):
    name = models.CharField(max_length=160)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)


class Related(Identity):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    archived = models.BooleanField(default=False)
    notes = models.TextField(max_length=2000, blank=True)

    class Meta:
        abstract = True


class Contact(Related):
    from django.contrib.postgres.fields import ArrayField
    duties = ArrayField(models.CharField(max_length=20), default=list, db_default=[])
    other = models.CharField(max_length=100, blank=True, db_default="")
    affiliation = models.CharField(max_length=12, choices=[(k,k) for k in ("internal","external","unspecified")],
                                   default="unspecified", db_default="unspecified")
    provider = models.CharField(max_length=160, blank=True, db_default="")
    locations = models.ManyToManyField("Location",through="ContactLocation",blank=True)
    person = models.ForeignKey(Person, on_delete=models.PROTECT)
    role = models.CharField(max_length=100, blank=True)
    billing = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["customer", "person"], name="one_contact_link")]


class Location(Related):
    service_site = models.BooleanField(default=False,db_default=False)
    hours = models.CharField(max_length=200,blank=True,db_default="")
    arrival = models.CharField(max_length=500,blank=True,db_default="")
    parking = models.CharField(max_length=200,blank=True,db_default="")
    access = models.CharField(max_length=300,blank=True,db_default="")
    name = models.CharField(max_length=160)
    address = models.CharField(max_length=240)
    city = models.CharField(max_length=120, blank=True)
    region = models.CharField(max_length=100, blank=True)
    postal = models.CharField(max_length=24, blank=True)
    country = models.CharField(max_length=100, blank=True)
    billing = models.BooleanField(default=False)


class ContactLocation(Identity):
    contact = models.ForeignKey(Contact, on_delete=models.PROTECT)
    location = models.ForeignKey(Location, on_delete=models.PROTECT)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["contact","location"], name="unique_contact_location")]


class Opportunity(Related):
    name = models.CharField(max_length=180)
    stage = choice(STAGES)
    value = models.DecimalField(max_digits=14, decimal_places=2, blank=True, null=True)
    next_step = models.CharField(max_length=300, blank=True)
    follow_up = models.DateField(blank=True, null=True)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(stage__in=STAGES), name="opportunity_stage"),
            models.CheckConstraint(condition=models.Q(value__gte=0), name="nonnegative_estimate"),
        ]


class Activity(Identity):
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    subject = models.UUIDField()
    action = models.CharField(max_length=60)
    version = models.PositiveBigIntegerField()
    changes = models.JSONField(default=dict)
    reason = models.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["customer", "version"], name="customer_revision")]

class Merge(Identity):
    """Immutable retirement edge and the exact pre-merge values for review."""
    source = models.OneToOneField(Customer, on_delete=models.PROTECT, related_name="retirement")
    target = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="absorbed")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    reason = models.CharField(max_length=500)
    snapshot = models.JSONField()

    class Meta:
        constraints = [models.CheckConstraint(
            condition=~models.Q(source=models.F("target")), name="merge_distinct_customers")]


class Guidance(Identity):
    """One append-only revision. Roles follow assignments, a named person never does."""
    from django.contrib.postgres.fields import ArrayField
    categories = ("Communication preference", "Approval procedure", "On-site logistics",
                  "Technical context", "General reference")
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT)
    note = models.UUIDField(default=uuid.uuid4)
    revision = models.PositiveIntegerField()
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    category = choice(categories)
    body = models.TextField(max_length=2000)
    pinned = models.BooleanField(default=False)
    duties = ArrayField(models.CharField(max_length=20), default=list)
    person = models.ForeignKey(Person, null=True, on_delete=models.PROTECT)
    location = models.ForeignKey(Location, null=True, on_delete=models.PROTECT)
    site = models.ForeignKey("projects.Website", null=True, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["note","revision"], name="guidance_revision"),
            models.CheckConstraint(condition=models.Q(revision__gt=0),name="guidance_positive"),
            models.CheckConstraint(condition=~models.Q(body=""),name="guidance_text"),
        ]
        indexes = [models.Index(fields=["customer","-created","id"])]
