import uuid
from django.db import models as m
from django.utils import timezone


class Entry(m.Model):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    position = m.PositiveBigIntegerField(unique=True)
    created = m.DateTimeField(default=timezone.now)
    actor = m.ForeignKey("auth.User", null=True, on_delete=m.PROTECT)
    source = m.CharField(max_length=48)
    action = m.CharField(max_length=80)
    entity = m.CharField(max_length=32)
    subject = m.UUIDField(db_index=True)
    customer = m.ForeignKey("customers.Customer", null=True, on_delete=m.PROTECT)
    metadata = m.JSONField(default=dict)

    class Meta:
        abstract = True


class Audit(Entry):
    origin = m.CharField(max_length=96, unique=True)
    previous = m.CharField(max_length=64)
    digest = m.CharField(max_length=64, unique=True)


class Business(Entry):
    schema = m.PositiveSmallIntegerField(default=1)
    token = m.CharField(max_length=120, unique=True)
    audit = m.OneToOneField(Audit, on_delete=m.PROTECT)

    class Meta:
        indexes = [m.Index(fields=["action", "position"], name="business_replay")]
