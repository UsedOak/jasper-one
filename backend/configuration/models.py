# ruff: noqa: RUF012 - Django Meta options and migration lists are class attributes.
import uuid

from django.db import models as m

from .schema import FIELD_TYPES, SCOPES


class SettingsRevision(m.Model):
    """Immutable full business settings revision. Highest version is the head."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    version = m.PositiveIntegerField(unique=True)
    schema = m.PositiveSmallIntegerField(default=1)
    document = m.JSONField()
    actor = m.ForeignKey(
        "auth.User", null=True, blank=True, related_name="+", on_delete=m.PROTECT
    )
    created = m.DateTimeField(auto_now_add=True)
    reason = m.CharField(max_length=500)
    source = m.CharField(
        max_length=16, choices=[(x, x) for x in ("seed", "edit", "restore", "import")]
    )
    restored_from = m.ForeignKey(
        "self", null=True, blank=True, related_name="+", on_delete=m.PROTECT
    )
    digest = m.CharField(max_length=64)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=m.Q(version__gte=1), name="settings_version_positive"
            ),
            m.CheckConstraint(condition=m.Q(schema=1), name="settings_schema_one"),
        ]
        indexes = [m.Index(fields=["-version"], name="settings_head")]


class CategoryDefinition(m.Model):
    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    key = m.CharField(max_length=48)
    scope = m.CharField(max_length=32)
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["scope", "key"], name="unique_category_definition"
            ),
            m.CheckConstraint(condition=m.Q(scope__in=SCOPES), name="category_scope"),
        ]


class TagDefinition(m.Model):
    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    key = m.CharField(max_length=48)
    scope = m.CharField(max_length=32)
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["scope", "key"], name="unique_tag_definition"),
            m.CheckConstraint(condition=m.Q(scope__in=SCOPES), name="tag_scope"),
        ]


class FieldDefinition(m.Model):
    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    key = m.CharField(max_length=48)
    scope = m.CharField(max_length=32)
    type = m.CharField(max_length=20, choices=[(x, x) for x in FIELD_TYPES])
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(fields=["scope", "key"], name="unique_field_definition"),
            m.CheckConstraint(condition=m.Q(scope__in=SCOPES), name="field_scope"),
            m.CheckConstraint(
                condition=m.Q(type__in=FIELD_TYPES), name="field_definition_type"
            ),
        ]


class RecordClassification(m.Model):
    """Managed category or tag assignment. Snapshots the key and label chosen."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    record_type = m.CharField(max_length=32)
    record_id = m.UUIDField()
    definition_id = m.UUIDField()
    kind = m.CharField(max_length=16)
    key = m.CharField(max_length=48)
    label = m.CharField(max_length=80)
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["record_type", "record_id", "kind", "key"],
                name="one_record_classification",
            ),
            m.CheckConstraint(
                condition=m.Q(kind__in=("category", "tag")), name="classification_kind"
            ),
        ]


class TypedFieldValue(m.Model):
    """Typed value for one record, field scope and field key. Keeps label and version."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    record_type = m.CharField(max_length=32)
    record_id = m.UUIDField()
    field_id = m.UUIDField()
    field_key = m.CharField(max_length=48)
    scope = m.CharField(max_length=32)
    field_type = m.CharField(max_length=20)
    definition_version = m.PositiveIntegerField()
    value = m.JSONField()
    label = m.CharField(max_length=80)
    created = m.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            m.UniqueConstraint(
                fields=["record_type", "record_id", "field_key"],
                name="one_typed_field_value",
            ),
            m.CheckConstraint(condition=m.Q(scope__in=SCOPES), name="value_scope"),
        ]


class BrandLogo(m.Model):
    """Immutable uploaded business logo. The highest version is the active logo."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    version = m.PositiveIntegerField(unique=True)
    digest = m.CharField(max_length=64)
    content_type = m.CharField(max_length=20)
    width = m.PositiveIntegerField()
    height = m.PositiveIntegerField()
    created = m.DateTimeField(auto_now_add=True)
    actor = m.ForeignKey(
        "auth.User", null=True, blank=True, related_name="+", on_delete=m.PROTECT
    )
    reason = m.CharField(max_length=500, blank=True)

    class Meta:
        constraints = [
            m.CheckConstraint(condition=m.Q(version__gte=1), name="brand_logo_version"),
            m.CheckConstraint(
                condition=m.Q(content_type__in=("image/png", "image/jpeg")),
                name="brand_logo_type",
            ),
        ]


class SettingsLog(m.Model):
    """Protected append-only source row for the audit ledger. Metadata only in projections."""

    id = m.UUIDField(
        primary_key=True, default=uuid.uuid4, editable=False, serialize=False
    )
    revision = m.ForeignKey(SettingsRevision, related_name="+", on_delete=m.PROTECT)
    actor = m.ForeignKey(
        "auth.User", null=True, blank=True, related_name="+", on_delete=m.PROTECT
    )
    created = m.DateTimeField(auto_now_add=True)
    action = m.CharField(max_length=32)
    reason = m.CharField(max_length=500, blank=True)
    changes = m.JSONField(default=dict)
    digest = m.CharField(max_length=64)
