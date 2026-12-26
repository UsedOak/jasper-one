"""Stage 8.3 chunk 4: bounded internal reporting and customer handover exports."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import unicodedata
import uuid
import zipfile

from configuration import calendar as business_calendar
from configuration import services as configuration_services
from customers.models import Customer
from django.db import transaction
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from files import storage
from files.models import Link
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import APIException, ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from foundation.ledger import record_audit_event
from foundation.pdf import render_report_pdf
from foundation.policy import Administration, Conflict
from foundation.reporting import build_history, build_report

MAX_HANDOVER_FILES = 500
MAX_HANDOVER_BYTES = 128 << 20
FORMULA_PREFIXES = ("=", "+", "-", "@")

INTERNAL_FORMATS = [
    {
        "key": "pdf",
        "label": "PDF report",
        "extension": "pdf",
        "description": "Branded, searchable internal PDF with measurement definitions and page numbers.",
    },
    {
        "key": "csv",
        "label": "Spreadsheet ZIP (CSV)",
        "extension": "zip",
        "description": "Organized CSV files for metrics, events and providers with formula-injection protection and a checksum manifest.",
    },
    {
        "key": "json",
        "label": "Machine-readable JSON",
        "extension": "json",
        "description": "Safe internal reporting data with source, date basis, exclusions and availability.",
    },
    {
        "key": "zip",
        "label": "Full ZIP package",
        "extension": "zip",
        "description": "PDF, CSV files, machine-readable JSON, README notice and SHA-256 manifest in one archive.",
    },
]


class ExportUnavailable(APIException):
    status_code = 503
    default_detail = "Files failed integrity checks. Restore the files before export."
    default_code = "export_unavailable"


def _catalog():
    return [
        {
            "key": "internal",
            "label": "Internal reporting export",
            "audience": "Internal use only",
            "description": "Current metrics and an optional bounded historical range from Jasper One and saved provider observations.",
            "available": True,
            "unavailableReason": "",
            "requiresCustomer": False,
            "formats": INTERNAL_FORMATS,
            "includes": [
                "Current reporting metrics with source, unit, date basis, exclusions, freshness and unavailable states.",
                "Optional historical range with sections, metrics, recorded events and provider rows.",
                "Searchable internal PDF, CSV files, machine-readable JSON or a ZIP package with manifest.",
            ],
            "excludes": [
                "Vault data, credentials, integration setup, raw mail, note bodies, provider payloads and provider identifiers.",
                "Customer files, recovery backups and customer-facing service or installation reports.",
            ],
        },
        {
            "key": "handover",
            "label": "Customer handover archive",
            "audience": "Prepared internally; review before disclosure",
            "description": "An organized ZIP of current revisions of active Files linked to one customer, with checksums and a manifest.",
            "available": True,
            "unavailableReason": "",
            "requiresCustomer": True,
            "formats": [
                {
                    "key": "zip",
                    "label": "Handover ZIP",
                    "extension": "zip",
                    "description": "Linked files, README notice and SHA-256 manifest.",
                }
            ],
            "includes": [
                "Current revisions of active, non-folder documents linked to the selected customer.",
                "README disclosure notice and manifest with filename, revision, size and SHA-256.",
            ],
            "excludes": [
                "Profile portraits, folders, archived or recycled files, prior revisions and unlinked files.",
                "File notes, audit history, internal metrics, financial or provider data, vault data and recovery backups.",
            ],
        },
        {
            "key": "recovery",
            "label": "Recovery backup",
            "audience": "Separate recovery process",
            "description": "Full encrypted recovery backups stay separate from reporting and handover exports.",
            "available": False,
            "unavailableReason": "Recovery backups use the separate backup and recovery process. They are not created or downloaded through reporting exports.",
            "requiresCustomer": False,
            "formats": [],
            "includes": [],
            "excludes": ["Internal reporting data", "Customer handover files"],
        },
    ]


def _scope(scope):
    if not isinstance(scope, str) or scope not in ("internal", "handover", "recovery"):
        raise ValidationError({"detail": "Choose a valid export scope."})
    return scope


def _format(scope, value):
    if scope == "handover":
        if value not in (None, "", "zip"):
            raise ValidationError(
                {"detail": "Customer handover archives use ZIP only."}
            )
        return "zip"
    if value not in ("pdf", "csv", "json", "zip"):
        raise ValidationError({"detail": "Choose a valid export format."})
    return value


def _query_bool(value):
    if value in (None, "", "0", "false"):
        return False
    if value in ("1", "true"):
        return True
    raise ValidationError({"detail": "Use 0 or 1 for includeHistory."})


def _body_bool(value):
    if value is None:
        return False
    if type(value) is not bool:
        raise ValidationError({"detail": "includeHistory must be true or false."})
    return value


def _body_string(data, key, *, required=False):
    value = data.get(key)
    if value is None:
        if required:
            raise ValidationError({"detail": f"Missing export option: {key}."})
        return None
    if not isinstance(value, str):
        raise ValidationError({"detail": f"Use text for export option: {key}."})
    return value


def _reject_unknown(data, allowed):
    unknown = set(data) - set(allowed)
    if unknown:
        raise ValidationError({"detail": f"Unknown export option: {min(unknown)}."})


def _uuid(value, message):
    try:
        return uuid.UUID(str(value))
    except (ValueError, TypeError):
        raise ValidationError({"detail": message}) from None


def _active_customer(value):
    if not isinstance(value, str) or not value.strip():
        raise ValidationError({"detail": "Choose a customer for the handover archive."})
    key = _uuid(value, "Choose a valid customer.")
    return get_object_or_404(Customer, pk=key, retirement__isnull=True)


def csv_cell(value):
    """Protect spreadsheet formulas and normalize cell values."""
    if value is None:
        return ""
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, (dict, list)):
        text = json.dumps(value, sort_keys=True, ensure_ascii=False)
    else:
        text = str(value)
    stripped = text.lstrip(" \t\r\n")
    if text[:1] in "\t\r\n" or stripped[:1] in FORMULA_PREFIXES:
        return "'" + text
    return text


def _csv_bytes(headers, rows):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\r\n")
    writer.writerow([csv_cell(cell) for cell in headers])
    for row in rows:
        writer.writerow([csv_cell(cell) for cell in row])
    return ("\ufeff" + stream.getvalue()).encode("utf-8")


def _metric_rows(report, history):
    headers = [
        "scope",
        "group_or_section",
        "key",
        "label",
        "value",
        "display",
        "unit",
        "status",
        "source",
        "date_basis",
        "timezone",
        "exclusions",
        "freshness",
        "detail",
        "unavailable_reason",
    ]
    rows = []
    for group in report["groups"]:
        for metric in group["metrics"]:
            rows.append(
                [
                    "current",
                    group["label"],
                    metric["key"],
                    metric["label"],
                    metric["value"],
                    metric["display"],
                    metric["unit"],
                    metric["status"],
                    metric["source"],
                    metric["dateBasis"],
                    metric["timezone"],
                    metric["exclusions"],
                    metric["freshness"],
                    metric["detail"],
                    metric["unavailableReason"],
                ]
            )
    for section in (history or {}).get("sections", []):
        for metric in section["metrics"]:
            rows.append(
                [
                    "history",
                    section["label"],
                    metric["key"],
                    metric["label"],
                    metric["value"],
                    metric["display"],
                    metric["unit"],
                    metric["status"],
                    metric["source"],
                    metric["dateBasis"],
                    metric["timezone"],
                    metric["exclusions"],
                    metric["freshness"],
                    metric["detail"],
                    metric["unavailableReason"],
                ]
            )
    return headers, rows


def _event_rows(history):
    headers = [
        "scope",
        "section",
        "at",
        "action",
        "label",
        "entity",
        "customer",
        "detail",
        "url",
    ]
    rows = []
    for section in (history or {}).get("sections", []):
        for event in section.get("events", []):
            rows.append(
                [
                    "history",
                    section["label"],
                    event["at"],
                    event["action"],
                    event["label"],
                    event["entity"],
                    event.get("customer", ""),
                    event.get("detail", ""),
                    event.get("url", ""),
                ]
            )
    return headers, rows


def _provider_rows(history):
    headers = [
        "scope",
        "section",
        "provider",
        "configured",
        "current_status",
        "last_successful_sync",
        "open_exceptions",
        "reason",
        "observations_in_range",
        "observation_label",
        "last_observation_at",
    ]
    rows = []
    for section in (history or {}).get("sections", []):
        for provider in section.get("providers", []):
            rows.append(
                [
                    "history",
                    section["label"],
                    provider["name"],
                    provider["configured"],
                    provider["currentStatus"],
                    provider["lastSuccessfulSync"],
                    provider["openExceptions"],
                    provider["reason"],
                    provider["observationsInRange"],
                    provider["observationLabel"],
                    provider["lastObservationAt"],
                ]
            )
    return headers, rows


def _spreadsheet_files(report, history):
    metrics = _csv_bytes(*_metric_rows(report, history))
    events = _csv_bytes(*_event_rows(history))
    providers = _csv_bytes(*_provider_rows(history))
    return [
        ("Report/metrics.csv", metrics),
        ("Report/events.csv", events),
        ("Report/providers.csv", providers),
    ]


def _download_bytes(entries):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, data in entries:
            info = zipfile.ZipInfo(path, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            archive.writestr(info, data)
    return stream.getvalue()


def _manifest(kind, files, **extra):
    entries = [
        {
            "path": path,
            "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        for path, data in files
    ]
    manifest = {
        "format": "jasper-one-export-package",
        "schema": 1,
        "kind": kind,
        **extra,
        "files": entries,
    }
    return json.dumps(manifest, indent=2, ensure_ascii=False).encode("utf-8")


def _internal_json(report, history, generated_at):
    return json.dumps(
        {
            "format": "jasper-one-internal-report",
            "schema": 1,
            "scope": "internal",
            "audience": "Internal use only",
            "generatedAt": generated_at,
            "businessDate": report["businessDate"],
            "timezone": report["timezone"],
            "timezoneLabel": report["timezoneLabel"],
            "report": report,
            "history": history,
            "notice": (
                "Internal reporting export. Internal use only. This is not a "
                "customer-facing service or installation report. It contains no vault "
                "data, credentials, integration setup, raw mail, notes, provider "
                "payloads or recovery backup data."
            ),
        },
        indent=2,
        ensure_ascii=False,
    ).encode("utf-8")


def _readme_internal(history):
    lines = [
        "Jasper One internal reporting export",
        "",
        "Internal use only. This is not a customer-facing service or installation report.",
        "Review the contents before sharing inside the business. Do not send this package",
        "to a customer automatically.",
        "",
        "Contents follow the manifest file list. The manifest contains SHA-256 checksums.",
        "This package contains no vault data, credentials, integration setup, raw mail,",
        "note bodies, provider payloads, customer files or recovery backup data.",
    ]
    if history:
        lines += ["", f"Historical range: {history['from']} through {history['to']}."]
        lines += [
            "Historical views use recorded events, record and task timestamps and saved",
            "provider observations. They do not reconstruct point-in-time snapshots where",
            "no history is saved.",
        ]
    return ("\n".join(lines) + "\n").encode("utf-8")


def _readme_handover(customer):
    return (
        "Jasper One customer handover archive\n"
        "\n"
        "Prepared internally for review before disclosure. This archive is not an\n"
        "internal reporting export, full internal export or recovery backup.\n"
        "It includes only current revisions of active linked documents for the\n"
        f"selected customer ({customer.number}). Profile portraits, folders, archived\n"
        "or recycled files, prior revisions, notes, audit history and unrelated files\n"
        "are excluded. Review filenames, file contents and embedded metadata before\n"
        "sharing. Never send this archive automatically.\n"
    ).encode()


def _safe_ref(customer):
    label = re.sub(r"[^A-Za-z0-9._-]+", "-", customer.reference or "customer").strip(
        "-."
    )
    return label[:80] or "customer"


def _safe_component(name, limit=120):
    text = unicodedata.normalize("NFC", str(name or ""))
    text = re.sub(r'[\x00-\x1f\x7f<>:"/\\|?*]', "_", text).strip(" .")
    if not text:
        text = "file"
    if len(text) > limit:
        stem, dot, suffix = text.rpartition(".")
        if dot and 0 < len(suffix) <= 12:
            text = stem[: limit - len(suffix) - 1] + "." + suffix
        else:
            text = text[:limit]
    return text


def _internal_filename(report, history, fmt):
    suffix = ""
    if history:
        suffix = f"-{history['from']}-to-{history['to']}"
    stem = f"jasper-one-report-{report['businessDate']}{suffix}"
    extension = {
        "pdf": ".pdf",
        "json": ".json",
        "csv": "-spreadsheet.zip",
        "zip": "-package.zip",
    }[fmt]
    return stem + extension


def _internal_counts(report, history):
    metrics = sum(len(group["metrics"]) for group in report["groups"])
    sections = (history or {}).get("sections", [])
    return {
        "groups": len(report["groups"]),
        "metrics": metrics,
        "historySections": len(sections),
        "historyEvents": sum(section.get("totalEvents", 0) for section in sections),
    }


def _internal_preview(report, history, fmt):
    scope = next(item for item in _catalog() if item["key"] == "internal")
    filename = _internal_filename(report, history, fmt)
    return {
        "scope": "internal",
        "format": fmt,
        "label": scope["label"],
        "audience": scope["audience"],
        "available": True,
        "canDownload": True,
        "unavailableReason": "",
        "filename": filename,
        "generatedAt": report["generatedAt"],
        "businessDate": report["businessDate"],
        "timezone": report["timezone"],
        "timezoneLabel": report["timezoneLabel"],
        "dateRange": (
            {"from": history["from"], "to": history["to"], "days": history["days"]}
            if history
            else None
        ),
        "counts": _internal_counts(report, history),
        "includes": scope["includes"],
        "excludes": scope["excludes"],
        "warnings": [],
        "files": [],
    }


def _internal_bundle(report, history, fmt):
    """Build the requested internal export and return (bytes, filename, content_type)."""
    generated_at = now()
    filename = _internal_filename(report, history, fmt)
    if fmt == "json":
        return (
            _internal_json(report, history, generated_at.isoformat()),
            filename,
            "application/json",
        )
    brand = configuration_services.brand_data()
    accent = (brand.get("accent_colors") or {}).get("light") or "#155de0"
    if fmt == "pdf":
        return (
            render_report_pdf(
                report,
                history,
                brand_name=brand.get("display_name"),
                accent=accent,
                created=generated_at,
            ),
            filename,
            "application/pdf",
        )
    spreadsheet = _spreadsheet_files(report, history)
    range_meta = (
        {"from": history["from"], "to": history["to"], "days": history["days"]}
        if history
        else None
    )
    if fmt == "csv":
        files = spreadsheet + [
            (
                "manifest.json",
                _manifest(
                    "internal_report_spreadsheet",
                    spreadsheet,
                    generatedAt=generated_at.isoformat(),
                    businessDate=report["businessDate"],
                    dateRange=range_meta,
                    audience="Internal use only",
                ),
            )
        ]
        return _download_bytes(files), filename, "application/zip"
    pdf = render_report_pdf(
        report,
        history,
        brand_name=brand.get("display_name"),
        accent=accent,
        created=generated_at,
    )
    report_json = _internal_json(report, history, generated_at.isoformat())
    files = [
        ("README.txt", _readme_internal(history)),
        ("Report/report.pdf", pdf),
        ("Report/report.json", report_json),
        *spreadsheet,
    ]
    files.append(
        (
            "manifest.json",
            _manifest(
                "internal_report_package",
                files,
                generatedAt=generated_at.isoformat(),
                businessDate=report["businessDate"],
                dateRange=range_meta,
                audience="Internal use only",
            ),
        )
    )
    return _download_bytes(files), filename, "application/zip"


def _handover_details(customer):
    links = list(
        Link.objects.filter(
            customer=customer,
            portrait=False,
            node__state="active",
            node__folder=False,
        )
        .select_related("node")
        .order_by("node__name", "node_id")
    )
    if len(links) > MAX_HANDOVER_FILES:
        return {
            "customer": customer,
            "items": [],
            "rows": [],
            "missing": [],
            "totalBytes": 0,
            "count": len(links),
            "overLimit": True,
            "overSize": False,
        }
    items = []
    rows = []
    missing = []
    total = 0
    over_size = False
    for link in links:
        node = link.node
        revision = (
            node.revision_set.select_related("blob").filter(number=node.current).first()
        )
        if revision is None:
            missing.append({"name": node.name, "revision": node.current})
            rows.append(
                {
                    "name": node.name,
                    "revision": node.current,
                    "size": 0,
                    "sha256": "",
                    "status": "missing",
                }
            )
            continue
        blob = revision.blob
        total += blob.size
        row = {
            "name": node.name,
            "revision": revision.number,
            "size": blob.size,
            "sha256": blob.digest,
            "status": "ready",
        }
        if total > MAX_HANDOVER_BYTES:
            over_size = True
            row["status"] = "over limit"
        else:
            try:
                storage.read(blob)
            except OSError:
                missing.append({"name": node.name, "revision": revision.number})
                row["status"] = "missing"
            else:
                items.append({"node": node, "revision": revision, "blob": blob})
        rows.append(row)
    return {
        "customer": customer,
        "items": items,
        "rows": rows,
        "missing": missing,
        "totalBytes": total,
        "count": len(links),
        "overLimit": False,
        "overSize": over_size,
    }


def _manifest_revision(details):
    # Compare the exact ordered contents under the same storage lock used to export.
    customer = details["customer"]
    manifest = [
        str(customer.pk), customer.version, details["rows"],
        [str(item["node"].pk) for item in details["items"]],
    ]
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def _handover_preview(details, cal, today):
    scope = next(item for item in _catalog() if item["key"] == "handover")
    customer = details["customer"]
    warnings = []
    reason = ""
    if details["overLimit"]:
        reason = f"Handover packages are limited to {MAX_HANDOVER_FILES} files. This customer has {details['count']} active linked files."
        warnings.append(reason)
    elif details["overSize"]:
        reason = "Handover packages are limited to 128 MiB. Select fewer linked files or archive old documents first."
        warnings.append(reason)
    elif not details["count"]:
        reason = "No active linked files are available for this customer."
    elif details["missing"]:
        reason = (
            f"{len(details['missing'])} linked file"
            f"{'s' if len(details['missing']) != 1 else ''} failed integrity checks. "
            "Restore the files before export."
        )
        warnings.append(reason)
    can_download = not reason
    return {
        "scope": "handover",
        "format": "zip",
        "label": scope["label"],
        "audience": scope["audience"],
        "available": True,
        "canDownload": can_download,
        "manifestRevision": _manifest_revision(details) if can_download else None,
        "unavailableReason": reason,
        "filename": f"jasper-one-handover-{_safe_ref(customer)}.zip",
        "generatedAt": now().isoformat(),
        "businessDate": today.isoformat(),
        "timezone": cal["timezone"],
        "timezoneLabel": cal["label"],
        "dateRange": None,
        "customer": {
            "id": str(customer.pk),
            "name": customer.name,
            "number": customer.number,
        },
        "counts": {
            "files": len(details["items"]),
            "missingFiles": len(details["missing"]),
            "totalBytes": details["totalBytes"],
        },
        "includes": scope["includes"],
        "excludes": scope["excludes"],
        "warnings": warnings,
        "files": details["rows"],
    }


def _recovery_preview(cal, today):
    scope = next(item for item in _catalog() if item["key"] == "recovery")
    return {
        "scope": "recovery",
        "format": None,
        "label": scope["label"],
        "audience": scope["audience"],
        "available": False,
        "canDownload": False,
        "unavailableReason": scope["unavailableReason"],
        "filename": "",
        "generatedAt": now().isoformat(),
        "businessDate": today.isoformat(),
        "timezone": cal["timezone"],
        "timezoneLabel": cal["label"],
        "dateRange": None,
        "counts": {},
        "includes": scope["includes"],
        "excludes": scope["excludes"],
        "warnings": [],
        "files": [],
    }


@api_view(["GET"])
@permission_classes([Administration])
def export_preview_endpoint(request):
    params = request.query_params
    _reject_unknown(
        params, ("scope", "fileFormat", "includeHistory", "from", "to", "customer")
    )
    if any(len(params.getlist(key)) > 1 for key in params):
        raise ValidationError({"detail": "Repeat each export option only once."})
    cal = business_calendar.current()
    today = business_calendar.today(cal)
    scope = _scope(params.get("scope") or "internal")
    if scope == "recovery":
        preview = _recovery_preview(cal, today)
    elif scope == "handover":
        fmt = _format(scope, params.get("fileFormat"))
        if _query_bool(params.get("includeHistory")):
            raise ValidationError(
                {"detail": "Handover archives do not include reporting history."}
            )
        if params.get("from") or params.get("to"):
            raise ValidationError(
                {"detail": "Handover archives do not use date ranges."}
            )
        customer = _active_customer(params.get("customer"))
        details = _handover_details(customer)
        preview = _handover_preview(details, cal, today)
        preview["format"] = fmt
    else:
        fmt = _format(scope, params.get("fileFormat") or "pdf")
        include_history = _query_bool(params.get("includeHistory"))
        from_value = params.get("from") or None
        to_value = params.get("to") or None
        if not include_history and (from_value or to_value):
            raise ValidationError({"detail": "History dates require includeHistory."})
        report = build_report()
        history = build_history(from_value, to_value) if include_history else None
        preview = _internal_preview(report, history, fmt)
    return Response(
        {
            "generatedAt": now().isoformat(),
            "businessDate": today.isoformat(),
            "timezone": cal["timezone"],
            "timezoneLabel": cal["label"],
            "scopes": _catalog(),
            "preview": preview,
        }
    )


@transaction.atomic
def _handover_download(customer, actor, reviewed):
    storage.lock()
    details = _handover_details(customer)
    if details["overLimit"]:
        raise ValidationError(
            {"detail": f"Handover packages are limited to {MAX_HANDOVER_FILES} files."}
        )
    if not details["count"]:
        raise ValidationError(
            {"detail": "No active linked files are available for this customer."}
        )
    if details["overSize"]:
        raise ValidationError({"detail": "Handover packages are limited to 128 MiB."})
    if details["missing"]:
        raise Conflict(
            "Linked file integrity checks failed. Restore the files before export."
        )
    if reviewed != _manifest_revision(details):
        raise Conflict("The handover needs a fresh preview. Review the current files before downloading.")
    files = []
    total = 0
    entries = []
    for index, item in enumerate(details["items"], 1):
        try:
            data = storage.read(item["blob"])
        except OSError:
            raise ExportUnavailable() from None
        total += len(data)
        entry = f"Handover/{index:03d}-{_safe_component(item['revision'].original)}"
        entries.append((item["node"], item["revision"], entry, data))
        files.append((entry, data))
    files.insert(0, ("README.txt", _readme_handover(customer)))
    manifest_files = list(files)
    files.append(
        (
            "manifest.json",
            _manifest(
                "customer_handover",
                manifest_files,
                generatedAt=now().isoformat(),
                customer={"number": customer.number, "name": customer.name},
                audience="Prepared internally; review before disclosure",
                source="Jasper One active Files linked to the selected customer",
            ),
        )
    )
    payload = _download_bytes(files)
    record_audit_event(
        actor=actor,
        action="customer_handover.exported",
        customer=customer,
        metadata={
            "scope": "handover",
            "format": "zip",
            "files": len(entries),
            "totalBytes": total,
        },
    )
    filename = f"jasper-one-handover-{_safe_ref(customer)}.zip"
    return payload, filename


@api_view(["POST"])
@permission_classes([Administration])
@parser_classes([JSONParser])
def export_download_endpoint(request):
    data = request.data
    if not isinstance(data, dict):
        raise ValidationError({"detail": "Invalid export request."})
    _reject_unknown(
        data, ("scope", "format", "includeHistory", "from", "to", "customer", "manifestRevision")
    )
    scope = _scope(data.get("scope"))
    if scope == "recovery":
        raise ValidationError(
            {
                "detail": "Recovery backups use the separate backup and recovery process and are not downloaded here."
            }
        )
    if scope == "handover":
        fmt = _format(scope, data.get("format"))
        if data.get("includeHistory") not in (None, False):
            raise ValidationError(
                {"detail": "Handover archives do not include reporting history."}
            )
        if data.get("from") or data.get("to"):
            raise ValidationError(
                {"detail": "Handover archives do not use date ranges."}
            )
        customer = _active_customer(_body_string(data, "customer", required=True))
        payload, filename = _handover_download(customer, request.user, data.get("manifestRevision"))
        return FileResponse(
            io.BytesIO(payload),
            as_attachment=True,
            filename=filename,
            content_type="application/zip",
        )
    fmt = _format(scope, _body_string(data, "format", required=True))
    include_history = _body_bool(data.get("includeHistory"))
    from_value = _body_string(data, "from")
    to_value = _body_string(data, "to")
    if not include_history and (from_value or to_value):
        raise ValidationError({"detail": "History dates require includeHistory."})
    if data.get("customer") not in (None, ""):
        raise ValidationError(
            {"detail": "Internal reporting exports do not use a customer scope."}
        )
    report = build_report()
    history = build_history(from_value, to_value) if include_history else None
    payload, filename, content_type = _internal_bundle(report, history, fmt)
    counts = _internal_counts(report, history)
    record_audit_event(
        actor=request.user,
        action="internal_report.exported",
        metadata={
            "scope": "internal",
            "format": fmt,
            "from": history["from"] if history else None,
            "to": history["to"] if history else None,
            "metrics": counts["metrics"],
            "historySections": counts["historySections"],
            "historyEvents": counts["historyEvents"],
            "sizeBytes": len(payload),
        },
    )
    return FileResponse(
        io.BytesIO(payload),
        as_attachment=True,
        filename=filename,
        content_type=content_type,
    )
