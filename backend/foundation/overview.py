from configuration.calendar import today as business_today
from django.db import connection
from django.db.models import Count, Sum
from django.db.models.expressions import RawSQL
from customers.models import Customer, Opportunity, STAGES
from equipment.models import Asset, Warranty
from files.models import Blob, Node
from core.models import Event
from .models import Business
from django.conf import settings
import shutil


def project_card(row):
    items = row.pop("details__checklist") or []
    if row.pop("customer__status") == "Do Not Engage":
        return dict(row, restricted=True, total=None, done=None, next=None)
    checks = [x for x in items if isinstance(x, dict)] if isinstance(items, list) else []
    return dict(row, total=len(checks), done=sum(x.get("done") is True for x in checks),
                next=next((x.get("name") for x in checks if not x.get("done")), None))


def dashboard():
    from service.operations import attention
    from core.kickoff import attention as website_attention
    from notifications.alerts import dashboard_actions
    from workflows.engine import overview
    with connection.cursor() as cur:
        cur.execute("SHOW server_version")
        database = cur.fetchone()[0].split()[0]
    customers = Customer.objects.filter(retirement__isnull=True)
    counts = {
        r["status"]: r["n"] for r in customers.values("status").annotate(n=Count("pk"))
    }
    assets = Asset.objects.filter(retired=None).exclude(customer__status="Archived")
    today = business_today()
    due = (
        Warranty.objects.filter(
            asset__in=assets,
            expires__gte=today,
            expires__lte=RawSQL("(%s::date + coalesce(warning, 30))", [today]),
        )
        .exclude(start__gt=today)
        .select_related("asset__customer")
        .order_by("expires", "id")
    )
    try:
        disk = shutil.disk_usage(settings.JASPER_STORAGE)
        free = disk.free
    except OSError:
        free = None
    recent = (
        Business.objects.select_related("customer")
        .exclude(action__startswith="configuration.")
        .order_by("-position")[:8]
    )
    deals = Opportunity.objects.filter(
        archived=False, customer__in=customers.exclude(status="Archived")
    )
    active = deals.exclude(stage__in=["Converted", "Lost", "Deferred"])
    totals = active.aggregate(
        count=Count("id"), total=Sum("value"), estimated=Count("value")
    )
    stages = dict(active.values_list("stage").annotate(n=Count("id")).order_by())
    scheduled = (
        deals.exclude(stage__in=["Converted", "Lost"])
        .filter(follow_up__isnull=False)
        .select_related("customer")
        .order_by("follow_up", "id")
    )

    def actions(items):
        return [
            dict(
                id=o.id,
                customer=o.customer_id,
                client=o.customer.name,
                status=o.customer.status,
                stage=o.stage,
                name=o.name,
                date=o.follow_up,
                next=o.next_step,
            )
            for o in items[:6]
        ]

    pending = scheduled.filter(follow_up__lte=today)
    from projects.models import Project, Milestone

    work = Project.objects.filter(
        archived=False, customer__in=customers.exclude(status="Archived")
    ).exclude(status__in=["Completed","Cancelled"])
    dates = Milestone.objects.filter(
        project__in=work, removed=False, actual=None, expected__isnull=False
    ).order_by("expected", "id")

    def targets(query):
        return list(
            query.values(
                "id",
                "name",
                "expected",
                "project_id",
                "project__name",
                "project__customer__status",
            )[:5]
        )

    overdue = dates.filter(expected__lt=today)
    alerts, center = dashboard_actions()
    return dict(
        alerts=alerts[:20],
        alertCount=alerts.total,
        actionCenter=center,
        actions=overview(),
        verification=website_attention(),
        service=attention(),
        projects=dict(
            count=work.count(),
            late=overdue.count(),
            attention=dates.filter(expected__lte=today)
            .values("project_id")
            .distinct()
            .count(),
            due=targets(dates.filter(expected__lte=today)),
            next=targets(dates.filter(expected__gt=today)),
            active=[project_card(row) for row in work.order_by("-created").values(
                "id", "name", "status", "customer__name", "customer__status", "details__checklist"
            )[:5]],
        ),
        sales=dict(
            count=totals["count"],
            estimated=totals["estimated"],
            value=str(totals["total"]) if totals["total"] is not None else None,
            stages={
                s: stages.get(s, 0)
                for s in STAGES
                if s not in ("Converted", "Lost", "Deferred")
            },
            due=pending.count(),
            actions=actions(pending),
            upcoming=actions(scheduled.filter(follow_up__gt=today)),
        ),
        version=settings.VERSION,
        build=settings.BUILD,
        database=database,
        mode="Development",
        events=Event.objects.count(),
        customers=counts,
        equipment=assets.count(),
        today=today,
        fileCount=Node.objects.filter(folder=False, state="active").count(),
        bytes=Blob.objects.aggregate(n=Sum("size"))["n"] or 0,
        free=free,
        dueCount=due.count(),
        due=[
            dict(
                id=w.asset_id,
                name=w.asset.name,
                kind=w.kind,
                customer=w.asset.customer.name,
                status=w.asset.customer.status,
                expires=w.expires,
                days=(w.expires - today).days,
            )
            for w in due[:8]
        ],
        recent=[
            dict(
                id=b.id,
                action=b.action,
                at=b.created,
                customer=b.customer.name if b.customer else "",
                url=(
                    "/service/"+str(b.subject) if b.entity=="service" else
                    "/projects/"+b.metadata["project"] if b.entity=="workflow" else
                    "/projects/" + str(b.subject)
                    if b.entity == "project"
                    else "/equipment/" + str(b.subject)
                    if b.entity == "equipment"
                    else "/files?record=" + str(b.subject)
                    if b.entity == "document"
                    else "/customers/" + str(b.customer_id)
                    if b.customer_id
                    else "/equipment"
                ),
            )
            for b in recent
        ],
    )
