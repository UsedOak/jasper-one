"""Customer-scoped references. Never resolve a link through a former owner."""

from customers.models import Location
from django.shortcuts import get_object_or_404
from equipment.models import Asset
from files.models import Revision
from foundation.policy import can_operate, expect_version, require_new_business
from projects.models import Project
from rest_framework.exceptions import PermissionDenied

from .models import Context
from .operations import END, change, check

KINDS = ("asset", "project", "location", "revision")


def options(customer, kind):
    check(kind in KINDS, "Unknown relationship.")
    if kind == "asset":
        return Asset.objects.filter(customer=customer, retired=None)
    if kind == "project":
        return Project.objects.filter(customer=customer, archived=False)
    if kind == "location":
        return Location.objects.filter(customer=customer, archived=False)
    return Revision.objects.select_related("node").filter(
        node__link__customer=customer, node__state="active", node__folder=False
    )


def describe(obj, customer):
    if isinstance(obj, Revision):
        return dict(
            id=obj.identity,
            name=f"{obj.node.name} · revision {obj.number}",
            version=obj.node.generation,
            expires=obj.expires,
            url=f"/api/files/{obj.node_id}/{obj.number}/download?customer={customer.pk}",
        )
    if isinstance(obj, Location):
        return dict(
            id=obj.pk,
            name=f"{obj.name} · {obj.address}",
            version=customer.version,
            url=f"/customers/{customer.pk}",
        )
    path = "equipment" if isinstance(obj, Asset) else "projects"
    return dict(
        id=obj.pk,
        name=f"{obj.name} · {obj.code}",
        version=obj.version,
        url=f"/{path}/{obj.pk}",
    )


def search(row, kind, q, page):
    require_new_business(row.customer)
    qs = options(row.customer, kind)
    field = "node__name" if kind == "revision" else "name"
    qs = qs.filter(**{field + "__icontains": q[:160]}).order_by(field, "pk")
    return dict(
        count=qs.count(),
        items=[describe(x, row.customer) for x in qs[(page - 1) * 20 : page * 20]],
    )


def active(row):
    return row.references.exclude(id__in=row.details.get("detached", [])).order_by(
        "created"
    )


def links(row):
    results = []
    for ref in active(row):
        kind = next(k for k in KINDS if getattr(ref, k + "_id") is not None)
        obj = options(row.customer, kind).filter(pk=getattr(ref, kind + "_id")).first()
        info = (
            describe(obj, row.customer)
            if obj
            else dict(name="Unavailable · review link")
        )
        if kind == "asset" and obj:
            info["warranties"] = [
                dict(kind=w.kind, start=w.start, expires=w.expires)
                for w in obj.warranty_links.all()
            ]
        results.append(dict(link=ref.pk, kind=kind, **info))
    return results


def update(row, actor, data, reason):
    if not can_operate(actor):
        raise PermissionDenied()
    require_new_business(row.customer)
    check(
        row.kind in ("ticket", "order")
        and row.status not in END
        and reason
        and data.get("target"),
        "Choose a record and explain the link change.",
    )
    if row.kind == "order":
        revision_attach = (
            row.status in (
                "Draft",
                "Awaiting Authorization",
                "Approved",
                "Scheduled",
                "In Progress",
                "On Hold",
                "Work Completed",
            )
            and data["action"] == "attach"
            and data.get("relation") == "revision"
        )
        if not revision_attach:
            check(
                row.status in ("Draft", "Awaiting Authorization"),
                "Revise the scope before changing links.",
            )
            row.status = "Draft"
            row.revision += 1
            row.details.pop("lines", None)
    if data["action"] == "detach":
        ref = get_object_or_404(active(row), pk=data["target"])
        row.details.setdefault("detached", []).append(str(ref.pk))
    else:
        kind = data.get("relation")
        qs = options(row.customer, kind)
        key = "identity" if kind == "revision" else "id"
        obj = get_object_or_404(qs, **{key: data["target"]})
        expect_version(
            describe(obj, row.customer)["version"], data.get("targetVersion")
        )
        check(not active(row).filter(**{kind: obj}).exists(), "Already linked.")
        ref = Context.objects.create(record=row, **{kind: obj})
    change(row, actor, data["action"], reason, reference=ref.pk)
