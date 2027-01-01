"""One preview per site. Only the workflow process may initiate a capture."""
from datetime import timedelta
import io
import json
import subprocess
import sys

from django.db import transaction
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils.timezone import now
from PIL import Image
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError

from foundation.policy import BusinessAccess, DNE, require_new_business
from .models import SitePreview, Website

COOLDOWN = timedelta(minutes=15)
LEASE = timedelta(minutes=2)


def eligible(site):
    return (site.lifecycle == "Live" and not site.domain_review
            and site.customer.status not in (DNE, "Archived") and not hasattr(site.customer, "retirement"))


def register(site):
    row, _ = SitePreview.objects.defer("image").get_or_create(
        site=site, defaults={"domain":site.domain, "due":now()})
    if row.domain != site.domain:
        stamp = now()
        SitePreview.objects.filter(pk=site.pk).update(domain=site.domain, due=stamp,
            changed_domain=stamp, attempted=None, captured=None, failed=False, manual=False, image=None)


def describe(site):
    row = getattr(site, "capture", None)
    valid = row and row.domain == site.domain
    automatic = valid and row.captured
    manual = bool(valid and row.manual)
    source = ""
    if site.photo and (manual or not automatic):
        source = f"/api/files/{site.photo}/{site.edition}/thumb?customer={site.customer_id}"
    elif automatic:
        source = f"/api/projects/preview/{site.pk}/{int(row.captured.timestamp()*1000000)}"
    stamp = now()
    available = eligible(site)
    return dict(photo=source, captured=row.captured if valid else None,
                manual=manual, supplied=bool(site.photo), eligible=available,
                failed=bool(valid and row.failed),
                pending=bool(available and valid and (row.due <= stamp or
                    row.attempted and row.due == row.attempted + LEASE)),
                retryAt=row.attempted + COOLDOWN if valid and row.attempted else None)


def request_refresh(site):
    require_new_business(site.customer)
    if not eligible(site):
        raise ValidationError("Only live websites with a confirmed domain can refresh.")
    register(site)
    row = SitePreview.objects.select_for_update().defer("image").get(pk=site.pk)
    stamp = now()
    if row.due > stamp and (not row.attempted or row.attempted + COOLDOWN <= stamp):
        row.due = stamp
        row.save(update_fields=["due"])


@api_view(["GET"])
@permission_classes([BusinessAccess])
def image(request, key, revision):
    row = get_object_or_404(SitePreview, site_id=key, domain=F("site__domain"), captured__isnull=False)
    if revision != int(row.captured.timestamp()*1000000):
        from django.http import Http404
        raise Http404
    response = HttpResponse(bytes(row.image), content_type="image/webp")
    response["Cache-Control"] = "private, no-store"
    return response


def render(host):
    # Hard wall time also bounds slow-drip DNS/TLS and HTTP peers. No application secrets.
    from core.network import snapshot
    from core.endpoints import configured
    from django.conf import settings
    excluded = [*settings.ALLOWED_HOSTS, *snapshot()[1], *configured().values()]
    result = subprocess.run([sys.executable, "-m", "projects.preview_fetch", host],
        input=json.dumps(excluded).encode(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=38, check=True,
        env={"PATH":"/usr/bin:/bin","PYTHONDONTWRITEBYTECODE":"1"})
    return result.stdout


def tick():
    # Claim one row without holding a transaction over network or browser activity.
    with transaction.atomic():
        stamp = now()
        row = (SitePreview.objects.select_for_update(skip_locked=True, of=("self",))
               .filter(due__lte=stamp, site__lifecycle="Live", site__domain_review=False,
                       domain=F("site__domain"), site__customer__retirement__isnull=True)
               .exclude(site__customer__status__in=(DNE,"Archived"))
               .defer("image").order_by("due","pk").first())
        if not row:
            return
        row.attempted, row.due = stamp, stamp + LEASE
        row.save(update_fields=["attempted","due"])
    try:
        data = render(row.domain)
        if not 0 < len(data) <= 1024 * 1024:
            raise ValueError
        with Image.open(io.BytesIO(data), formats=["WEBP"]) as preview:
            if preview.size != (1440,900) or preview.is_animated:
                raise ValueError
            preview.load()
        captured = now()
        fields = dict(image=data, captured=captured, failed=False, due=captured+timedelta(days=30))
    except Exception:
        fields = dict(failed=True, due=now()+timedelta(days=1))
    with transaction.atomic():
        site = Website.objects.select_for_update(of=("self",)).select_related("customer").get(pk=row.pk)
        if site.domain == row.domain and eligible(site):
            SitePreview.objects.filter(pk=row.pk, domain=row.domain, attempted=stamp).update(**fields)
