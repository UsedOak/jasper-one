"""Manual maintenance is a customer-scoped fact, independent of hosting terms."""
from datetime import date
from django.db.models import OuterRef, Subquery
from rest_framework.exceptions import ValidationError
from .models import SiteEvent


def designated(sites):
    events = SiteEvent.objects.filter(site_id=OuterRef("pk"),customer_id=OuterRef("customer_id"),
                                      action="maintenance").order_by("-version")
    return sites.annotate(contract=Subquery(events.values("snapshot")[:1]))


def designation(status, through, source):
    if status not in ("Unverified","No","Covered") or (status=="Covered") != bool(through):
        raise ValidationError("Only covered websites require an end date.")
    if through:
        try:
            end=date.fromisoformat(through)
        except (ValueError,TypeError):
            raise ValidationError("Enter the last covered date.") from None
        if through!=end.isoformat() or end.year in (1,9999):
            raise ValidationError("Enter the actual coverage end date.")
    return dict(status=status,through=through,source=source)


def resolve(snapshot, today):
    fact=(snapshot or {}).get("maintenance",{})
    value=fact.get("status")
    try:
        end=date.fromisoformat(fact.get("through","")) if value=="Covered" else None
    except (ValueError,TypeError):
        end=None
    status=("Expired" if end<today else "Covered") if end else ("No" if value=="No" else "Unverified")
    return dict(status=status,through=end,soon=bool(end and 0<=(end-today).days<=30),
                source=fact.get("source",""),asOf=today)


def summary(customer,today):
    from collections import Counter
    counts=Counter()
    earliest=single=None
    sites=customer.sites.exclude(lifecycle__in=["Retired","Handed over"])
    for snapshot in designated(sites).values_list("contract",flat=True).iterator():
        single=resolve(snapshot,today)
        counts[single["status"]]+=1
        if single["status"]=="Covered":
            earliest=min(earliest or single["through"],single["through"])
    return dict(total=counts.total(),covered=counts["Covered"],unverified=counts["Unverified"],
                expired=counts["Expired"],next=earliest,one=single if counts.total()==1 else None)
