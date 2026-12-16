import uuid
from django.db import models


class Event(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created = models.DateTimeField(auto_now_add=True, db_index=True)
    action = models.CharField(max_length=32)
    actor = models.PositiveBigIntegerField(null=True)


class Attempt(models.Model):
    bucket = models.CharField(max_length=64, primary_key=True)
    start = models.DateTimeField()
    failures = models.PositiveIntegerField(default=0)
