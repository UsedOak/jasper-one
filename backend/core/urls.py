from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.db import connection, transaction, DatabaseError
from django.http import JsonResponse, FileResponse
from django.middleware.csrf import get_token
from django.urls import path
from django.utils import timezone
from django.utils.crypto import salted_hmac
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Attempt, Event
from customers.api import customers, people, search
from customers.merges import merge
from files import api as files
from equipment.api import equipment
from equipment.vault import vault


@require_GET
def index(request):
    return FileResponse(open(settings.WHITENOISE_ROOT / "index.html", "rb"))


@require_GET
def health(request):
    try:
        Event.objects.exists()
    except DatabaseError:
        return JsonResponse({"ready": False}, status=503)
    return JsonResponse({"ready": True})


@require_GET
def session(request):
    return session_data(request)


def session_data(request):
    owner = request.user.is_active and request.user.is_staff and request.user.is_superuser
    return JsonResponse({"csrf": get_token(request),
                         "user": request.user.username if owner else None})


@sensitive_post_parameters()
@require_POST
@transaction.atomic
def sign_in(request):
    name = User.normalize_username(request.POST.get("username", "").strip())
    if len(name) > 150 or "\x00" in name:
        name = ""
    canonical = User.objects.filter(username=name).values_list("username", flat=True).first()
    password = request.POST.get("password", "")
    now = timezone.now()
    cutoff = now - timedelta(minutes=10)
    Attempt.objects.filter(start__lte=cutoff).delete()
    limits = [("address", request.META["REMOTE_ADDR"], 20),
              ("account", (canonical or name).casefold(), 5)]
    counters = []
    for kind, value, maximum in limits:
        key = salted_hmac(kind, value, algorithm="sha256").hexdigest()
        counter, _ = Attempt.objects.select_for_update().get_or_create(
            bucket=key, defaults={"start": now})
        if counter.failures >= maximum:
            return JsonResponse({"detail": "Try again in ten minutes."}, status=429)
        counters.append(counter)
    user = None
    if 0 < len(name) <= 150 and 0 < len(password) <= 1024:
        user = authenticate(request, username=name, password=password)
    if not user or not (user.is_staff and user.is_superuser and user.is_active):
        for counter in counters:
            counter.failures += 1
            counter.save(update_fields=["failures"])
        Event.objects.create(action="login.denied")
        return JsonResponse({"detail": "Sign-in failed. Check your credentials."}, status=403)
    counters[1].delete()
    login(request, user)
    Event.objects.create(action="login", actor=user.pk)
    return session_data(request)


@require_POST
@transaction.atomic
def sign_out(request):
    if request.user.is_authenticated:
        Event.objects.create(action="logout", actor=request.user.pk)
        logout(request)
    return session_data(request)


@api_view(["GET"])
def overview(request):
    if not request.user.is_superuser:
        return Response(status=403)
    with connection.cursor() as cursor:
        cursor.execute("SHOW server_version")
        database = cursor.fetchone()[0].split()[0]
    return Response({"version": settings.VERSION, "build": settings.BUILD,
                     "database": database, "mode": "Development",
                     "events": Event.objects.count(),
                     "demo": [
                         {"client": "Fern & Finch", "title": "Review homepage proof",
                          "type": "Website", "stage": "Design review", "due": "Today"},
                         {"client": "Harbor Studio", "title": "Confirm installation date",
                          "type": "Network", "stage": "Scheduling", "due": "Today"},
                         {"client": "Cypress Works", "title": "Check handover notes",
                          "type": "Website", "stage": "Handover", "due": "Tomorrow"},
                     ]})


urlpatterns = [
    path("equipment", index),
    path("equipment/<uuid:key>", lambda request, key: index(request)),
    path("api/equipment", equipment), path("api/equipment/vault", vault),
    path("files", index), path("forms", index),
    path("api/files", files.browse), path("api/files/<uuid:key>", files.browse),
    path("api/files/<uuid:key>/<int:number>/<str:mode>", files.content),
    path("api/files/upload", files.upload), path("api/files/change", files.change),
    path("api/files/storage", files.stats), path("api/files/package", files.package),
    path("customers", index), path("customers/<uuid:customer_id>", lambda request, customer_id: index(request)),
    path("api/customers/search", search),
    path("api/people", people), path("api/customers", customers),
    path("api/customers/<uuid:customer_id>", customers),
    path("api/customers/<uuid:customer_id>/merge", merge),
    path("api/customers/<uuid:customer_id>/<str:group>", customers),
    path("api/customers/<uuid:customer_id>/<str:group>/<uuid:child_id>", customers),
    path("", index), path("system", index), path("healthz", health),
    path("api/session", session), path("api/login", sign_in),
    path("api/logout", sign_out), path("api/overview", overview),
]
