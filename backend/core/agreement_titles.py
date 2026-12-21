"""Display-only DocuSeal metadata. Classification never grants work authority."""

import re

from cryptography.exceptions import InvalidTag
from customers.models import Customer, Opportunity
from django.db.models import Q
from django.shortcuts import get_object_or_404
from foundation.policy import BusinessAccess, require_new_business
from projects.models import Project
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from service.models import Record

from .inbox import digest, reveal
from .models import InboxItem, ProviderLink

TYPES = {
    "scope": "Scope of work",
    "acceptance": "Project acceptance",
    "master": "Master service agreement",
    "other": "Other agreement",
}
PATTERNS = {
    "scope": r"\b(?:scope of work|statement of work|sow)\b",
    "acceptance": r"\bproject acceptance\b",
    "master": r"\b(?:master services? agreement|msa)\b",
}


def clean(value):
    if (
        not isinstance(value, str)
        or len(value) > 300
        or not value.isprintable()
        or "://" in value
    ):
        return ""
    return value.strip()


def titles(row):
    template = row.get("template")
    names = []
    for obj in [row, *(row.get("submitters") or [])]:
        if not isinstance(obj, dict) or not isinstance(obj.get("documents"), list):
            continue
        for doc in obj["documents"][:50]:
            name = clean(doc.get("name")) if isinstance(doc, dict) else ""
            if name and name not in names and len(names) < 50:
                names.append(name)
    title = clean(row.get("name")) or (
        clean(template.get("name")) if isinstance(template, dict) else ""
    )
    return {"documentTitle": title or (names[0] if names else ""), "documents": names}


def display(job, data, current):
    if job.stream.provider != "docuseal":
        return {}
    current = current or {}
    title = current.get("documentTitle") or data.get("title") or "Untitled submission"
    names = current.get("documents", [])
    manual = (
        InboxItem.objects.filter(
            stream=job.stream, thread=digest(str(job.pk)), kind="Document type"
        )
        .order_by("-created")
        .first()
    )
    choice = data.get("category", "auto")
    if manual:
        value = reveal(manual, manual.original)
        if value["binding"] != str(job.binding_id):
            raise InvalidTag
        choice = value["category"]
    inferred = [
        k
        for k, pattern in PATTERNS.items()
        if any(re.search(pattern, x, re.IGNORECASE) for x in [title, *names])
    ]
    category = (
        choice if choice != "auto" else (inferred[0] if len(inferred) == 1 else "auto")
    )
    return {
        "title": title,
        "documents": names,
        "category": choice,
        "group": TYPES.get(category, "Unclassified"),
        "created": current.get("created"),
    }


@api_view(["GET"])
@permission_classes([BusinessAccess])
def agreements(request, key):
    from . import provider_sync as sync

    customer = get_object_or_404(Customer, pk=key)
    require_new_business(customer)
    page = request.GET.get("page", "0")
    sync.check(page.isascii() and page.isdigit() and len(page) <= 5)
    offset = int(page) * 40
    targets = Q(
        subject="opportunity",
        target__in=Opportunity.objects.filter(customer=customer).values("pk"),
    ) | Q(
        subject="project",
        target__in=Project.objects.filter(customer=customer).values("pk"),
    )
    for kind in ("ticket", "order"):
        targets |= Q(
            subject=kind,
            target__in=Record.objects.filter(customer=customer, kind=kind).values("pk"),
        )
    jobs = list(
        ProviderLink.objects.filter(targets, stream__provider="docuseal", active=True)
        .select_related("stream", "snapshot", "binding")
        .order_by("-binding__created", "pk")[offset : offset + 41]
    )
    items = []
    try:
        for job in jobs[:40]:
            data = sync.binding(job)
            if data["customer"] != str(key) or not sync.valid_target(job, data):
                continue
            target = sync.subject(job.subject, job.target)
            if target.customer_id != key:
                continue
            current = (
                reveal(job.snapshot, job.snapshot.original)["facts"]
                if job.snapshot_id
                else {}
            )
            items.append(
                {
                    "id": job.pk,
                    "subject": job.subject,
                    "target": job.target,
                    "context": target.name
                    if job.subject in ("opportunity", "project")
                    else target.title,
                    "checked": job.checked,
                    "state": current.get("state"),
                    "problem": bool(job.problem),
                    **display(job, data, current),
                }
            )
    except (InvalidTag, OSError, ValueError):
        return Response({"detail": "Protected agreement data unavailable."}, status=503)
    return Response({"items": items, "more": len(jobs) > 40})
