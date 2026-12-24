from customers.models import Customer, Identity, Location
from django.db import models as m
from django.db.models.expressions import RawSQL
from files.models import Revision


def ref(model, optional=False):
    return m.ForeignKey(
        model, on_delete=m.PROTECT, null=optional, blank=optional, related_name="+"
    )


from foundation.catalog import TYPES

class Asset(Identity):
    category=m.CharField(max_length=32,choices=[(x,x) for x in TYPES],default=TYPES[0])
    placement=m.CharField(max_length=180,blank=True)
    notes=m.TextField(max_length=3000,blank=True)
    inventory=m.JSONField(default=list,blank=True)
    number = m.BigIntegerField(
        unique=True,
        editable=False,
        db_default=RawSQL("nextval('equipment_number_seq')", ()),
    )
    reference = m.CharField(max_length=32, unique=True, editable=False)
    numbering_revision = m.UUIDField(null=True, blank=True, editable=False)
    version = m.PositiveBigIntegerField(default=1)
    customer = ref(Customer)
    location = ref(Location, True)
    name = m.CharField(max_length=160)
    manufacturer = m.CharField(max_length=100, blank=True)
    model = m.CharField(max_length=120, blank=True)
    serial = m.CharField(max_length=160, blank=True, db_index=True)
    mac = m.CharField(max_length=17, blank=True, db_index=True)
    specifications = m.TextField(max_length=3000, blank=True)
    firmware = m.CharField(max_length=160, blank=True)
    purchased = m.DateField(null=True, blank=True)
    installed = m.DateField(null=True, blank=True)
    retired = m.DateTimeField(null=True)

    @property
    def code(self):
        return self.reference or f"EQ-{self.number:06d}"

    def save(self, *args, **kwargs):
        if self._state.adding and not self.reference:
            if not isinstance(self.number, int):
                from django.db import connection

                with connection.cursor() as cur:
                    cur.execute("SELECT nextval('equipment_number_seq')")
                    self.number = cur.fetchone()[0]
            from configuration.numbering import assign

            self.reference, self.numbering_revision = assign("equipment", self.number)
        super().save(*args, **kwargs)

    class Meta:
        constraints = [
            m.CheckConstraint(condition=m.Q(category__in=TYPES),name="asset_category"),
            m.CheckConstraint(condition=m.Q(number__gt=0), name="equipment_positive")
        ]


class Attachment(Identity):
    asset = m.ForeignKey(Asset, on_delete=m.PROTECT, related_name="document_links")
    customer = ref(Customer)
    revision = ref(Revision)
    photo = m.BooleanField()
    actor = ref("auth.User")

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["asset", "revision"], name="asset_document")
        ]


class Warranty(Identity):
    asset = m.ForeignKey(Asset, on_delete=m.PROTECT, related_name="warranty_links")
    kind = m.CharField(max_length=20)
    source = m.CharField(max_length=180, blank=True)
    terms = m.TextField(max_length=3000, blank=True)
    start = m.DateField(null=True, blank=True)
    expires = m.DateField(null=True, blank=True, db_index=True)
    warning = m.PositiveSmallIntegerField(null=True, blank=True)
    document = ref(Attachment, True)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["asset", "kind"], name="equipment_coverage"),
            m.CheckConstraint(
                condition=m.Q(kind__in=["Manufacturer", "Workmanship"]),
                name="coverage_kind",
            ),
            m.CheckConstraint(
                condition=m.Q(expires__gte=m.F("start")), name="coverage_order"
            ),
        ]


class Label(Identity):
    payload = m.TextField(max_length=512, unique=True, db_collation="C")
    purpose = m.CharField(max_length=100)
    version = m.PositiveIntegerField(default=1)
    asset = ref(Asset, True)
    customer = ref(Customer, True)
    retired = m.BooleanField(default=False)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=(
                    m.Q(asset__isnull=False, customer__isnull=True)
                    | m.Q(asset__isnull=True, customer__isnull=False)
                ),
                name="one_qr_target",
            )
        ]


class Backup(Identity):
    asset = ref(Asset)
    customer = ref(Customer)
    location = ref(Location, True)
    actor = ref("auth.User")
    revision = m.PositiveIntegerField()
    encrypted = m.BinaryField()

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["asset", "revision"], name="equipment_revision")
        ]


class Event(Identity):
    actor = ref("auth.User")
    asset = ref(Asset, True)
    customer = ref(Customer)
    location = ref(Location, True)
    label = ref(Label, True)
    action = m.CharField(max_length=60)
    reason = m.CharField(max_length=500, blank=True)
    changes = m.JSONField(default=dict)
