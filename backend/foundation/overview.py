from zoneinfo import ZoneInfo
from django.db import connection
from django.db.models import Count, Sum
from django.db.models.expressions import RawSQL
from django.utils import timezone
from customers.models import Customer, Opportunity, STAGES
from equipment.models import Asset, Warranty
from files.models import Blob, Node
from core.models import Event
from .models import Business
from django.conf import settings
import shutil


def dashboard():
    with connection.cursor() as cur:
        cur.execute("SHOW server_version")
        database = cur.fetchone()[0].split()[0]
    customers = Customer.objects.filter(retirement__isnull=True)
    counts = {
        r["status"]: r["n"] for r in customers.values("status").annotate(n=Count("pk"))
    }
    assets = Asset.objects.filter(retired=None).exclude(customer__status="Archived")
    today = timezone.localdate(timezone=ZoneInfo("America/New_York"))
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
    deals=Opportunity.objects.filter(archived=False,customer__in=customers.exclude(status="Archived"))
    active=deals.exclude(stage__in=["Converted","Lost","Deferred"])
    totals=active.aggregate(count=Count("id"),total=Sum("value"),estimated=Count("value"))
    stages=dict(active.values_list("stage").annotate(n=Count("id")).order_by())
    scheduled=deals.exclude(stage__in=["Converted","Lost"]).filter(follow_up__isnull=False).select_related("customer").order_by("follow_up","id")
    def actions(items):
        return [dict(id=o.id,customer=o.customer_id,client=o.customer.name,status=o.customer.status,
                     stage=o.stage,name=o.name,date=o.follow_up,next=o.next_step) for o in items[:6]]
    pending=scheduled.filter(follow_up__lte=today)
    return dict(
        sales=dict(count=totals["count"],estimated=totals["estimated"],
                   value=str(totals["total"]) if totals["total"] is not None else None,
                   stages={s:stages.get(s,0) for s in STAGES if s not in ("Converted","Lost","Deferred")},
                   due=pending.count(),actions=actions(pending),upcoming=actions(scheduled.filter(follow_up__gt=today))),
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
                    "/equipment/" + str(b.subject)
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
