"""Settings revisions, preview tokens, imports, restore and definition identity."""

import copy
import hashlib
import io
import os
import stat
from pathlib import Path
from uuid import UUID, uuid4

from django.conf import settings
from django.core import signing
from django.db import transaction
from files.storage import lock
from foundation.ledger import record_history
from foundation.policy import Conflict, audit_reason
from PIL import Image, ImageOps, UnidentifiedImageError

from . import schema as S
from .models import (
    BrandLogo,
    CategoryDefinition,
    FieldDefinition,
    SettingsLog,
    SettingsRevision,
    TagDefinition,
    TypedFieldValue,
)

PREVIEW_MAX_AGE = 900
PREVIEW_SALT = "configuration.preview"
MAX_DIFF_ENTRIES = 200
MAX_LOGO_BYTES = 2 * 1024 * 1024
MAX_LOGO_EDGE = 4096
MAX_LOGO_PIXELS = 16 * 1024 * 1024
TARGET_LOGO_EDGE = 2048
LOGO_FORMATS = {"PNG", "JPEG", "WEBP"}


def _accent_colors(accent):
    preset = S.ACCENTS.get(accent, S.ACCENTS["default"])
    return {"light": preset["light"], "dark": preset["dark"]}


def active_logo():
    logo = BrandLogo.objects.order_by("-version").first()
    if logo and SettingsLog.objects.filter(action="branding.removed", changes__logo=str(logo.pk)).exists():
        return None
    return logo


@transaction.atomic
def remove_logo(actor, expected, reason):
    """Append a removal for just this version. Never expose an older upload."""
    lock()
    logo = active_logo()
    if not logo or expected != f"/api/brand/logo?v={logo.digest}":
        raise Conflict("The logo changed. Reload before removing it.")
    head = current()
    record_history(
        SettingsLog, revision=head, actor=actor, action="branding.removed",
        reason=_reason(audit_reason(actor, reason)), digest=head.digest,
        changes={"sections": ["branding"], "keys": ["logo"], "logo": str(logo.pk)},
    )


def logo_for(key):
    try:
        wanted = key if isinstance(key, UUID) else UUID(str(key))
    except (ValueError, TypeError, AttributeError):
        return None
    return BrandLogo.objects.filter(pk=wanted).first()


def logo_data(logo):
    if logo is None:
        return None
    return {
        "id": str(logo.id),
        "version": logo.version,
        "digest": logo.digest,
        "content_type": logo.content_type,
        "width": logo.width,
        "height": logo.height,
        "created": logo.created,
        "url": f"/api/business/settings/logo/{logo.id}",
    }


def brand_data():
    try:
        document = current().document
        display_name = document["business"]["display_name"]
        accent = document["branding"]["accent"]
    except (ValueError, KeyError):
        display_name = "Jasper IT Solutions"
        accent = "default"
    logo = active_logo()
    return {
        "display_name": display_name,
        "accent": accent,
        "accent_colors": _accent_colors(accent),
        "logo": f"/api/brand/logo?v={logo.digest}" if logo else None,
    }


def logo_directory():
    base = Path(settings.JASPER_STORAGE)
    if not base.is_absolute() or ".." in base.parts:
        raise OSError()
    directory = base / "branding"
    directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or not directory.is_dir():
        raise OSError()
    os.chmod(directory, 0o700)
    return directory


def _logo_path(logo):
    suffix = ".png" if logo.content_type == "image/png" else ".jpg"
    return logo_directory() / f"{logo.digest}{suffix}"


def logo_bytes(logo):
    path = _logo_path(logo)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise OSError()
        with os.fdopen(fd, "rb") as handle:
            fd = -1
            return handle.read()
    finally:
        if fd >= 0:
            os.close(fd)


def _write_logo(digest, data, content_type):
    directory = logo_directory()
    suffix = ".png" if content_type == "image/png" else ".jpg"
    path = directory / f"{digest}{suffix}"
    if path.exists():
        if path.is_symlink() or not path.is_file():
            raise OSError()
        os.chmod(path, 0o600)
        return
    temp = directory / f".part-{uuid4().hex}"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(temp, path)
    except BaseException:
        try:
            os.unlink(temp)
        except OSError:
            pass
        raise
    os.chmod(path, 0o600)


def _process_logo(data):
    try:
        image = Image.open(io.BytesIO(data))
        if image.format not in LOGO_FORMATS:
            raise ValueError("Choose a PNG, JPEG or WebP logo.")
        if getattr(image, "is_animated", False) or getattr(image, "n_frames", 1) != 1:
            raise ValueError("Animated images cannot be used as a logo.")
        width, height = image.size
        if (
            width < 1
            or height < 1
            or width > MAX_LOGO_EDGE
            or height > MAX_LOGO_EDGE
            or width * height > MAX_LOGO_PIXELS
        ):
            raise ValueError("Choose a logo with bounded image dimensions.")
        image.load()
        image = ImageOps.exif_transpose(image)
        alpha = image.mode in ("RGBA", "LA") or (
            image.mode == "P" and "transparency" in image.info
        )
        if alpha:
            output = image.convert("RGBA")
            content_type = "image/png"
            output_format = "PNG"
        else:
            output = image.convert("RGB")
            content_type = "image/jpeg"
            output_format = "JPEG"
        if max(output.size) > TARGET_LOGO_EDGE:
            output.thumbnail(
                (TARGET_LOGO_EDGE, TARGET_LOGO_EDGE), Image.Resampling.LANCZOS
            )
        buffer = io.BytesIO()
        if output_format == "PNG":
            output.save(buffer, format="PNG", optimize=True)
        else:
            output.save(buffer, format="JPEG", quality=88, optimize=True)
        encoded = buffer.getvalue()
        if len(encoded) > MAX_LOGO_BYTES:
            raise ValueError("The processed logo is larger than 2 MiB.")
        return encoded, content_type, output.width, output.height
    except ValueError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError):
        raise ValueError(
            "Choose a valid PNG, JPEG or WebP logo. SVG, animated images and malformed files are rejected."
        ) from None


@transaction.atomic
def store_logo(upload, actor, reason):
    """Validate, strip metadata, re-encode and keep every previous logo version."""
    try:
        reason = _reason(audit_reason(actor, reason))
    except TypeError as exc:
        raise ValueError(str(exc)) from None
    if upload is None or not 0 < upload.size <= MAX_LOGO_BYTES:
        raise ValueError("Choose a PNG, JPEG or WebP logo up to 2 MiB.")
    data = upload.read(MAX_LOGO_BYTES + 1)
    if len(data) != upload.size:
        raise ValueError("The logo upload did not finish.")
    encoded, content_type, width, height = _process_logo(data)
    digest = hashlib.sha256(encoded).hexdigest()
    lock()
    version = (
        BrandLogo.objects.order_by("-version")
        .values_list("version", flat=True)
        .first()
        or 0
    ) + 1
    _write_logo(digest, encoded, content_type)
    return BrandLogo.objects.create(
        version=version,
        digest=digest,
        content_type=content_type,
        width=width,
        height=height,
        actor=actor,
        reason=reason,
    )


def current():
    revision = SettingsRevision.objects.order_by("-version").first()
    if revision is None:
        raise ValueError("Settings are not initialized.")
    return revision


def catalog():
    return {
        "accents": [
            {
                "key": key,
                "label": value["label"],
                "light": value["light"],
                "dark": value["dark"],
            }
            for key, value in S.ACCENTS.items()
        ],
        "weekdays": [
            {"key": day, "label": S.WEEKDAY_LABELS[day]} for day in S.WEEKDAYS
        ],
        "scopes": [
            {"key": scope, "label": S.SCOPE_LABELS[scope]} for scope in S.SCOPES
        ],
        "numberingTypes": [
            {
                "key": kind,
                "label": S.NUMBERING_LABELS[kind],
                "prefix": S.SEED_PREFIXES[kind],
            }
            for kind in S.NUMBERING_TYPES
        ],
        "fieldTypes": [
            {"key": kind, "label": S.FIELD_TYPE_LABELS[kind]} for kind in S.FIELD_TYPES
        ],
        "priorities": S.SERVICE_PRIORITIES,
        "maxImportBytes": S.MAX_IMPORT_BYTES,
        "exportFormat": S.EXPORT_FORMAT,
        "previewMinutes": PREVIEW_MAX_AGE // 60,
    }


def revision_data(revision):
    return {
        "id": str(revision.id),
        "version": revision.version,
        "schema": revision.schema,
        "source": revision.source,
        "created": revision.created,
        "actor": revision.actor.username if revision.actor else "System",
        "reason": revision.reason,
        "digest": revision.digest,
        "restored_from": str(revision.restored_from_id)
        if revision.restored_from_id
        else None,
    }


def state():
    from .calendar import label

    head = current()
    zone = head.document["locale"]["timezone"]
    return {
        "version": head.version,
        "document": head.document,
        "revision": revision_data(head),
        "catalog": catalog(),
        "calendar": {"timezone": zone, "label": label(zone)},
    }


def history():
    logs = {
        str(log.revision_id): log.changes
        for log in SettingsLog.objects.exclude(action="branding.removed").order_by("-created")
    }
    rows = []
    for revision in SettingsRevision.objects.select_related("actor").order_by(
        "-version"
    ):
        entry = revision_data(revision)
        changes = logs.get(str(revision.id), {})
        entry["changed"] = changes.get("sections", [])
        entry["keys"] = changes.get("keys", [])
        rows.append(entry)
    return rows


def _keyed(items, identity):
    if not isinstance(items, list) or not items:
        return None
    if not all(isinstance(item, dict) for item in items):
        return None
    keys = []
    for item in items:
        value = identity(item)
        if value is None:
            return None
        keys.append(value)
    if len(set(keys)) != len(keys):
        return None
    return {key: item for key, item in zip(keys, items)}


def _identity(item):
    if "key" in item and "scope" in item:
        return (item["scope"], item["key"])
    if "key" in item:
        return item["key"]
    if "date" in item:
        return item["date"]
    return None


def _diff(before, after, section, path, out):
    if before == after or len(out) >= MAX_DIFF_ENTRIES:
        return
    if isinstance(before, dict) and isinstance(after, dict):
        for key in sorted(set(before) | set(after)):
            child = f"{path}.{key}" if path else key
            _diff(before.get(key), after.get(key), section, child, out)
        return
    paired = None
    if isinstance(before, list) and isinstance(after, list):
        left, right = _keyed(before, _identity), _keyed(after, _identity)
        if left is not None and right is not None:
            paired = (left, right)
    if paired:
        left, right = paired
        for key in sorted(set(left) | set(right), key=str):
            child = f"{path}[{key}]" if path else str(key)
            _diff(left.get(key), right.get(key), section, child, out)
        return
    out.append(
        {"section": section, "path": path or section, "before": before, "after": after}
    )


def diff_document(before, after):
    changes = []
    for section in S.TOP_KEYS:
        if before.get(section) != after.get(section):
            _diff(before.get(section), after.get(section), section, "", changes)
    return changes


def summarize(before, after):
    changes = diff_document(before, after)
    sections = sorted({item["section"] for item in changes})
    keys = []
    for item in changes[:MAX_DIFF_ENTRIES]:
        key = (
            item["path"]
            if item["path"].startswith(item["section"])
            else f"{item['section']}.{item['path']}"
        )
        if key not in keys:
            keys.append(key)
    return sections, keys[:MAX_DIFF_ENTRIES]


def _labels(kind):
    return {"categories": "Category", "tags": "Tag", "fields": "Typed field"}[kind]


def prepare_document(proposed, current_document, imported=False):
    """Validate and normalize, preserving definition identities and archiving missing ones."""
    clean = S.validate_document(proposed)
    for kind in ("categories", "tags", "fields"):
        label = _labels(kind)
        existing_by_key = {item["key"]: item for item in current_document.get(kind, [])}
        for item in clean[kind]:
            existing = existing_by_key.get(item["key"])
            if imported and existing is not None:
                if existing["scope"] != item["scope"]:
                    raise ValueError(
                        f"{label} key {item['key']} already exists in a different scope. "
                        "Match the existing scope or use a new key."
                    )
                if kind == "fields" and existing["type"] != item["type"]:
                    raise ValueError(
                        f"Field {item['key']} already exists with a different type. "
                        "Add a new field key instead."
                    )
    for item in clean["fields"]:
        match = next(
            (
                old
                for old in current_document.get("fields", [])
                if old["scope"] == item["scope"] and old["key"] == item["key"]
            ),
            None,
        )
        if (
            match
            and match["type"] != item["type"]
            and TypedFieldValue.objects.filter(
                scope=item["scope"], field_key=item["key"]
            ).exists()
        ):
            raise ValueError(
                f"Field {item['label']} has stored values. Its type cannot change."
            )
    archived = []
    for kind in ("categories", "tags", "fields"):
        label = _labels(kind)
        present = {(item["scope"], item["key"]) for item in clean[kind]}
        for item in current_document.get(kind, []):
            identity = (item["scope"], item["key"])
            if identity not in present:
                restored = copy.deepcopy(item)
                restored["archived"] = True
                clean[kind].append(restored)
                archived.append(f"{label} {item['label']!r} was archived.")
    clean = S.validate_document(clean)
    return clean, archived


def warnings_for(clean, operation, archived):
    notes = []
    if not any(clean["hours"]["week"][day] for day in S.WEEKDAYS):
        notes.append(
            "All days are closed. Business-day deadlines will roll forward to the next open time."
        )
    if archived:
        notes.append(
            f"{len(archived)} definition(s) will be archived. Stored record values stay readable."
        )
    if operation == "import":
        notes.append(
            "Local preview policy and logo stay unchanged. The import applies portable sections only."
        )
    if operation == "restore":
        notes.append(
            "Restore creates a new revision. Existing records, references, accepted terms and workflows do not change."
        )
    return notes


def load_preview(token):
    if not isinstance(token, str) or not token:
        raise ValueError("Review the changes before saving.")
    try:
        payload = signing.loads(token, salt=PREVIEW_SALT, max_age=PREVIEW_MAX_AGE)
    except signing.SignatureExpired:
        raise ValueError(
            "This preview has expired. Review the changes again."
        ) from None
    except signing.BadSignature:
        raise ValueError(
            "This preview is not valid. Review the changes again."
        ) from None
    if not isinstance(payload, dict):
        raise TypeError("This preview is not valid. Review the changes again.")
    return payload


def _preview_body(
    head, clean, operation, actor, archived, extra=None, token_extra=None
):
    changes = diff_document(head.document, clean)
    sections, keys = summarize(head.document, clean)
    payload = {
        "actor": actor.pk,
        "base": head.version,
        "digest": S.digest(clean),
        "operation": operation,
    }
    if operation == "import":
        payload["format"] = S.EXPORT_FORMAT
    if token_extra:
        payload.update(token_extra)
    body = {
        "operation": operation,
        "base_version": head.version,
        "token": signing.dumps(payload, salt=PREVIEW_SALT),
        "changed": sections,
        "changed_keys": keys,
        "changes": changes,
        "warnings": warnings_for(clean, operation, archived),
        "archived": archived,
        "numbering_examples": S.numbering_examples(clean),
    }
    if extra:
        body.update(extra)
    return body


def _check_base(base_version, head):
    if (
        isinstance(base_version, bool)
        or not isinstance(base_version, int)
        or base_version < 1
    ):
        raise ValueError("Reload settings and preview again.")
    if head.version != base_version:
        raise Conflict("Settings changed. Reload and preview again.")


def preview_edit(document, base_version, actor):
    head = current()
    _check_base(base_version, head)
    clean, archived = prepare_document(document, head.document)
    return _preview_body(head, clean, "edit", actor, archived)


def _revision_for(restore_id):
    try:
        key = UUID(str(restore_id))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("Choose a settings revision to restore.") from None
    revision = SettingsRevision.objects.filter(pk=key).first()
    if revision is None:
        raise ValueError("Choose a settings revision to restore.")
    if revision.schema != S.SCHEMA or S.digest(revision.document) != revision.digest:
        raise ValueError("Stored revision failed its integrity check.")
    return revision


def preview_restore(restore_id, base_version, actor):
    head = current()
    _check_base(base_version, head)
    revision = _revision_for(restore_id)
    clean, archived = prepare_document(revision.document, head.document)
    return _preview_body(
        head,
        clean,
        "restore",
        actor,
        archived,
        {"restore": {"id": str(revision.id), "version": revision.version}},
        {"restored_from": str(revision.id)},
    )


def _import_candidate(head, data):
    imported = S.validate_export(data)
    candidate = copy.deepcopy(head.document)
    for section in S.PORTABLE_SECTIONS:
        candidate[section] = copy.deepcopy(imported[section])
    return candidate


def preview_import(data, base_version, actor):
    head = current()
    _check_base(base_version, head)
    candidate = _import_candidate(head, data)
    clean, archived = prepare_document(candidate, head.document, imported=True)
    return _preview_body(head, clean, "import", actor, archived)


def _reason(value):
    if not isinstance(value, str):
        raise TypeError("Give a reason for this change.")
    value = value.strip()
    if not 1 <= len(value) <= 500 or "\x00" in value:
        raise ValueError("Give a reason for this change in 500 characters or fewer.")
    return value


def _sync_definitions(document):
    for item in document["categories"]:
        CategoryDefinition.objects.get_or_create(scope=item["scope"], key=item["key"])
    for item in document["tags"]:
        TagDefinition.objects.get_or_create(scope=item["scope"], key=item["key"])
    for item in document["fields"]:
        definition, created = FieldDefinition.objects.get_or_create(
            scope=item["scope"], key=item["key"], defaults={"type": item["type"]}
        )
        if not created and definition.type != item["type"]:
            definition.type = item["type"]
            definition.save(update_fields=["type"])


@transaction.atomic
def apply_preview(data, actor, operation):
    """Apply a confirmed preview as one new immutable revision."""
    lock()
    head = SettingsRevision.objects.order_by("-version").first()
    if head is None:
        raise ValueError("Settings are not initialized.")
    base_version = data.get("base_version")
    _check_base(base_version, head)
    if data.get("confirmed") is not True:
        raise ValueError("Confirm the preview before saving.")
    reason = _reason(audit_reason(actor, data.get("reason")))
    token = data.get("token")
    payload = load_preview(token)
    if payload.get("actor") != actor.pk:
        raise ValueError("This preview belongs to another account. Preview again.")
    if payload.get("operation") != operation:
        raise ValueError("This preview is for a different operation. Preview again.")
    if payload.get("base") != head.version:
        raise ValueError("This preview is stale. Review the changes again.")

    restored = None
    if operation == "edit":
        clean, _ = prepare_document(data.get("document"), head.document)
        source = "edit"
        action = "settings.saved"
    elif operation == "restore":
        restored = _revision_for(data.get("restore"))
        if payload.get("restored_from") != str(restored.id):
            raise ValueError("This preview is stale. Review the changes again.")
        clean, _ = prepare_document(restored.document, head.document)
        source = "restore"
        action = "settings.restored"
    elif operation == "import":
        if payload.get("format") != S.EXPORT_FORMAT:
            raise ValueError("This preview is not a settings import. Preview again.")
        candidate = _import_candidate(head, data.get("data"))
        clean, _ = prepare_document(candidate, head.document, imported=True)
        source = "import"
        action = "settings.imported"
    else:
        raise ValueError("Unknown settings operation.")
    if S.digest(clean) != payload.get("digest"):
        raise ValueError(
            "The proposed settings changed after preview. Review the changes again."
        )

    revision = SettingsRevision.objects.create(
        version=head.version + 1,
        schema=S.SCHEMA,
        document=clean,
        actor=actor,
        reason=reason,
        source=source,
        restored_from=restored,
        digest=S.digest(clean),
    )
    _sync_definitions(clean)
    sections, keys = summarize(head.document, clean)
    record_history(
        SettingsLog,
        revision=revision,
        actor=actor,
        action=action,
        reason=reason,
        changes={"sections": sections, "keys": keys},
        digest=revision.digest,
    )
    return state()
