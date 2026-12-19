import uuid
from django.db import models


class Event(models.Model):
    target = models.UUIDField(null=True)
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    created = models.DateTimeField(auto_now_add=True, db_index=True)
    action = models.CharField(max_length=32)
    actor = models.PositiveBigIntegerField(null=True)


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
    generation = models.PositiveBigIntegerField(default=1)
    version = models.PositiveBigIntegerField(default=1)
    theme = models.CharField(max_length=8, default="system")
    landing = models.CharField(max_length=24, default="/")
    activity = models.BooleanField(default=True)
    notifications = models.JSONField(default=dict)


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
