"""Paged customer work index. Recorded dates and effective dates stay distinct."""
from uuid import UUID

from django.db.models import F, Value, CharField, Q, Case, When
from django.db.models.functions import Cast
from rest_framework.exceptions import ValidationError

from projects.models import Project, Deployment, SiteEvent
from service.models import Record
from workflows.models import Task
from equipment.models import Asset


def index(customer, params, page):
    place = params.get("place")
    if place:
        try:
            place = UUID(place)
        except ValueError:
            raise ValidationError("Choose a location.") from None
        if not customer.location_set.filter(pk=place).exists():
            raise ValidationError("Choose a location for this customer.")
    projects = Project.objects.filter(customer=customer)
    orders = Record.objects.filter(customer=customer, kind__in=["ticket", "order"])
    equipment = Asset.objects.filter(customer=customer)
    deployments = Deployment.objects.filter(project__customer=customer, asset__customer=customer)
    if place:
        projects = projects.filter(location_id=place)
        orders = orders.filter(references__location_id=place).distinct()
        equipment = equipment.filter(location_id=place)
        deployments = deployments.filter(location_id=place)
    tasks = Task.objects.filter(Q(project__in=projects) | Q(service__in=orders), state="Completed",config__type="Action",completed__isnull=False)
    requested = params.get("kind", "")
    sources = []

    def source(rows, kind, path, name, state, target="pk", time="created"):
        if requested and requested != kind:
            return
        archived = F("archived") if kind in ("Project","Service") else (
            Case(When(retired__isnull=False,then=Value(True)),default=Value(False)) if kind=="Equipment" else Value(False))
        sources.append(rows.order_by().values(is_archived=archived,
            identity=F("id"), recorded=F(time), record_type=Value(kind), module=Value(path),
            destination=F(target), label=Cast(name, CharField()), outcome=Cast(state, CharField()),
        ))

    source(projects, "Project", "projects", "name", "status")
    source(orders, "Service", "service", "title", "status")
    source(equipment, "Equipment", "equipment", "name", "category")
    source(deployments, "Installation", "projects", "asset__name", "project__name", "project_id")
    source(tasks.filter(project__isnull=False), "Fulfilled", "projects", "project__name", "state", "project_id", "completed")
    source(tasks.filter(service__isnull=False), "Fulfilled", "service", "service__title", "state", "service_id", "completed")
    if not place:
        source(SiteEvent.objects.filter(customer=customer, site__customer=customer, action="maintenance"),
               "Maintenance", "websites", "site__domain", "action", "site_id")
    if not sources:
        raise ValidationError("Choose a work category.")
    combined = sources[0].union(*sources[1:], all=True).order_by("-recorded", "record_type", "identity")
    rows = list(combined[(page-1)*20:page*20])
    for row in rows:
        row["archived"]=row.pop("is_archived")
        row["category"]=row.pop("record_type")
        row["url"] = f"/{row.pop('module')}/{row.pop('destination')}"
    return dict(count=combined.count(), items=rows)
