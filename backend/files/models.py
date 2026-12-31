import uuid
from django.db import models
from django.db.models.functions import Lower

FK = models.ForeignKey
protect = models.PROTECT


from django.contrib.postgres.functions import RandomUUID


class Blob(models.Model):
    identity = models.UUIDField(unique=True, editable=False, db_default=RandomUUID())
    digest = models.CharField(primary_key=True, max_length=64)
    size = models.PositiveBigIntegerField()
    kind = models.CharField(max_length=12)
    pages = models.PositiveIntegerField()
    thumb = models.CharField(max_length=64, blank=True)


class Node(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    parent = FK("self", null=True, on_delete=protect)
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=60, blank=True)
    folder = models.BooleanField(default=False)
    form = models.BooleanField(default=False)
    favorite = models.BooleanField(default=False)
    state = models.CharField(max_length=10, default="active")
    generation = models.PositiveBigIntegerField(default=1)
    current = models.PositiveIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower("name"), "parent", condition=models.Q(state="active"),
                                    nulls_distinct=False, name="file_active_names"),
            models.CheckConstraint(condition=models.Q(state__in=["active", "archive", "trash"]),
                                   name="file_valid_state"),
        ]


class Revision(models.Model):
    identity = models.UUIDField(unique=True, editable=False, db_default=RandomUUID())
    node = FK(Node, on_delete=protect)
    blob = FK(Blob, on_delete=protect)
    number = models.PositiveIntegerField()
    original = models.CharField(max_length=160)
    actor = FK("auth.User", on_delete=protect)
    created = models.DateTimeField(auto_now_add=True)
    notes = models.CharField(max_length=800, blank=True)
    expires = models.DateField(null=True)
    nonce = models.UUIDField(null=True, unique=True)
    binding = models.CharField(max_length=64, blank=True)
    restored = models.PositiveIntegerField(null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["node", "number"], name="file_version")]


class LinkLocation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    link = FK("Link", on_delete=protect, related_name="tags")
    location = FK("customers.Location", on_delete=protect)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["link","location"],name="one_link_location")]


class Link(models.Model):
    identity = models.UUIDField(unique=True, editable=False, db_default=RandomUUID())
    node = FK(Node, on_delete=protect)
    customer = FK("customers.Customer", on_delete=protect)
    portrait = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["node", "customer"], name="file_customer"),
            models.UniqueConstraint(fields=["customer"], condition=models.Q(portrait=True),
                                    name="file_portrait"),
        ]


class Event(models.Model):
    identity = models.UUIDField(unique=True, editable=False, db_default=RandomUUID())
    node = FK(Node, on_delete=protect)
    actor = FK("auth.User", on_delete=protect)
    created = models.DateTimeField(auto_now_add=True)
    action = models.CharField(max_length=40)
    revision = models.PositiveIntegerField()
    context = models.JSONField(default=dict)
