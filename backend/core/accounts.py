import json
from datetime import timedelta
from django.utils import timezone
from django.utils.crypto import salted_hmac
from io import BytesIO
from uuid import UUID

from PIL import Image, ImageOps
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as Invalid
from django.core.validators import validate_email
from django.db import transaction, IntegrityError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.debug import sensitive_post_parameters
from rest_framework.decorators import api_view, permission_classes, parser_classes
from rest_framework.exceptions import ValidationError, PermissionDenied
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.response import Response

from foundation.ledger import record_history
from foundation.policy import Administration, PersonalAccess, expect_version, is_owner, personal
from .models import Account, Event, Attempt


def summary(a):
    u = a.user
    return dict(id=a.pk, username=u.username, display=a.display, email=u.email,
                administrator=u.is_superuser, vault_access=u.is_superuser or a.vault_access, version=a.version, required=a.required,
                photo=bool(a.photo), created=u.date_joined, last=u.last_login,
                status="Retired" if a.retired else "Active" if u.is_active else "Disabled")


WIDGETS = (
    ("actions", "Action required"),
    ("opportunities", "Active sales pipeline"),
    ("projects", "Active project work"),
    ("upcoming", "Upcoming commitments"),
    ("relationships", "Relationships"),
    ("activity", "Recent activity"),
)
DESTINATIONS = (
    ("overview", "Overview", "/"),
    ("search", "Search", "/search"),
    ("customers", "Customers", "/customers"),
    ("opportunities", "Opportunities", "/opportunities"),
    ("projects", "Projects", "/projects"),
    ("service", "Service", "/service"),
    ("equipment", "Equipment", "/equipment"),
    ("websites", "Websites", "/websites"),
    ("vault", "Vault", "/vault"),
    ("files", "Files", "/files"),
    ("forms", "Forms", "/forms"),
    ("workflows", "Workflows", "/business"),
    ("business-settings", "Business settings", "/business/settings"),
    ("reports", "Reports", "/reports"),
    ("notifications", "Notifications", "/notifications"),
)


def destinations_for(a):
    if is_owner(a.user):
        return DESTINATIONS
    return tuple(item for item in DESTINATIONS if item[0] not in {"business-settings", "reports"}
                 and (item[0] != "vault" or a.vault_access))


def dashboard_view(a):
    stored = a.dashboard if isinstance(a.dashboard, dict) else {}
    labels = dict(WIDGETS)
    allowed = [key for key, _ in WIDGETS]
    entries = []
    seen = set()
    raw_widgets = stored.get("widgets")
    if isinstance(raw_widgets, list):
        for item in raw_widgets:
            if not isinstance(item, dict):
                continue
            key = item.get("key")
            if key in allowed and key not in seen:
                visible = True if key == "actions" else item.get("visible") is True
                entries.append(dict(key=key, label=labels[key], visible=visible))
                seen.add(key)
    for key in allowed:
        if key not in seen:
            visible = a.activity if key == "activity" else True
            entries.append(dict(key=key, label=labels[key], visible=visible))
    density = (
        stored.get("density")
        if stored.get("density") in ("comfortable", "compact")
        else "comfortable"
    )
    destinations = {key: (label, url) for key, label, url in destinations_for(a)}
    raw_favorites = stored.get("favorites") if isinstance(stored.get("favorites"), list) else []
    favorites = []
    for key in raw_favorites:
        if isinstance(key, str) and key in destinations and all(f["key"] != key for f in favorites):
            label, url = destinations[key]
            favorites.append(dict(key=key, label=label, url=url))
        if len(favorites) == 8:
            break
    return {"widgets": entries, "density": density, "favorites": favorites}


def parse_dashboard(raw, a):
    def invalid(message="Choose a valid dashboard layout."):
        raise ValidationError({"detail": message})

    check(isinstance(raw, str) and len(raw) <= 4000)
    try:
        data = json.loads(raw)
    except (TypeError, ValueError):
        invalid()
    check(isinstance(data, dict) and set(data) == {"widgets", "density", "favorites"})
    check(data.get("density") in ("comfortable", "compact"), "Choose a dashboard density.")
    keys = [key for key, _ in WIDGETS]
    widgets = data.get("widgets")
    check(isinstance(widgets, list) and len(widgets) == len(keys), "Include every dashboard widget once.")
    seen = []
    stored = []
    for item in widgets:
        check(
            isinstance(item, dict)
            and set(item) == {"key", "visible"}
            and isinstance(item.get("visible"), bool),
            "Choose a valid dashboard layout.",
        )
        key = item.get("key")
        check(
            isinstance(key, str) and key in keys and key not in seen,
            "Include every dashboard widget once.",
        )
        seen.append(key)
        stored.append({"key": key, "visible": item["visible"]})
    check(next(w["visible"] for w in stored if w["key"] == "actions"),
          "Required alerts and Action required stay visible.")
    favorites = data.get("favorites")
    destinations = {key for key, _, _ in destinations_for(a)}
    check(isinstance(favorites, list) and len(favorites) <= 8, "Choose up to eight favorite pages.")
    check(all(isinstance(k, str) and k in destinations for k in favorites), "Choose valid favorite pages.")
    check(len(set(favorites)) == len(favorites), "Choose each favorite page once.")
    return {"widgets": stored, "density": data["density"], "favorites": favorites}


def mine(a):
    return dict(
        **summary(a),
        theme=a.theme,
        accent=(a.dashboard or {}).get("accent","business") if isinstance(a.dashboard, dict) else "business",
        motion=(a.dashboard or {}).get("motion","expressive") if isinstance(a.dashboard, dict) else "expressive",
        landing=a.landing if any(url == a.landing for _, _, url in destinations_for(a)) else "/",
        activity=a.activity,
        dashboard=dashboard_view(a),
        destinations=[dict(key=key, label=label, url=url) for key, label, url in destinations_for(a)],
    )


def check(ok, message="Review the submitted fields."):
    if not ok:
        raise ValidationError({"detail": message})


def fields(request, allowed):
    check(set(request.data) <= set(allowed.split()))
    check(all(len(request.data.getlist(k)) == 1 for k in request.data))
    check(set(request.FILES) <= {"photo"})


def version(a, d):
    try:
        v = int(d.get("version", ""))
    except (ValueError, TypeError):
        raise ValidationError({"detail": "Reload this account."})
    expect_version(a.version, v)


def credentials(u, password):
    check(isinstance(password, str) and 14 <= len(password) <= 1024, "Use 14–1024 characters.")
    try:
        validate_password(password, u)
    except Invalid as exc:
        raise ValidationError({"detail": " ".join(exc.messages)})
    u.set_password(password)


def info(a, d):
    display = d.get("display", "").strip()
    check(0 < len(display) <= 100, "Enter a display name.")
    email = d.get("email", "").strip()
    if email:
        try:
            validate_email(email)
        except Invalid:
            raise ValidationError({"detail": "Enter a valid email address."})
    a.display = display
    a.user.email = email
    if d.get("remove") == "yes":
        a.photo = b""
    upload = d.get("photo")
    if upload:
        check(hasattr(upload, "size") and upload.size <= 4*1024*1024, "Choose a photo up to 4 MiB.")
        try:
            with Image.open(upload, formats=("JPEG", "PNG", "WEBP")) as image:
                check(image.width * image.height <= 16000000, "Choose a smaller photo.")
                image.thumbnail((320, 320))
                output = BytesIO()
                ImageOps.exif_transpose(image).convert("RGB").save(output, "JPEG", quality=85)
                a.photo = output.getvalue()
        except (OSError, ValueError, Image.DecompressionBombError, SyntaxError):
            raise ValidationError({"detail": "Choose a valid JPEG, PNG or WebP photo."})


def event(actor, account, name):
    record_history(Event, actor=actor.pk, target=account.pk, action=name)


def locked(request):
    a = Account.objects.select_related("user").select_for_update().get(user=request.user)
    if not personal(a.user) or request.session.get("generation") != a.generation:
        raise PermissionDenied()
    return a


@api_view(["GET"])
@permission_classes([PersonalAccess])
def photo(request, key):
    if key != request.user.account.pk and not is_owner(request.user):
        raise PermissionDenied()
    a = get_object_or_404(Account, pk=key)
    return HttpResponse(bytes(a.photo), content_type="image/jpeg", status=200 if a.photo else 404)


@sensitive_post_parameters()
@api_view(["POST"])
@permission_classes([PersonalAccess])
@parser_classes([MultiPartParser, FormParser])
@transaction.atomic
def password(request):
    fields(request, "current password")
    a = locked(request)
    u = a.user
    current = request.data.get("current", "")
    new = request.data.get("password", "")
    now = timezone.now()
    bucket = salted_hmac("password.change", str(u.pk), algorithm="sha256").hexdigest()
    attempts, _ = Attempt.objects.select_for_update().get_or_create(bucket=bucket, defaults={"start":now})
    if attempts.start <= now - timedelta(minutes=10):
        attempts.start, attempts.failures = now, 0
    if attempts.failures >= 5:
        return Response({"detail":"Try again in ten minutes."}, status=429)
    if not isinstance(current,str) or not 0 < len(current) <= 1024 or not u.check_password(current):
        attempts.failures += 1
        attempts.save()
        event(u, a, "password.denied")
        return Response({"detail":"Check your current password."}, status=403)
    attempts.delete()
    check(current != new, "Choose a different password.")
    credentials(u, new)
    u.save(update_fields=["password"])
    a.required = False
    a.version += 1
    a.generation += 1
    a.save(update_fields=["required", "version", "generation"])
    from notifications.push import revoke_account_subscriptions
    revoke_account_subscriptions(a, actor=u)
    request.session.pop("vault", None)
    request.session.pop("credentials", None)
    update_session_auth_hash(request, u)
    request.session["generation"] = a.generation
    event(u, a, "password.changed")
    return Response(mine(a))


@api_view(["POST"])
@permission_classes([PersonalAccess])
@parser_classes([MultiPartParser, FormParser])
@transaction.atomic
def profile(request):
    d = request.data
    a = locked(request)
    if set(d) in ({"theme"}, {"theme", "version"}):
        fields(request, "theme version")
        if "version" in d:
            version(a, d)
    else:
        fields(request, "version display email photo remove theme landing activity dashboard accent motion")
        version(a, d)
        info(a, d)
        a.user.save(update_fields=["email"])
        check(d.get("landing") in {url for _, _, url in destinations_for(a)}, "Choose a valid start page.")
        a.landing = d["landing"]
        check("dashboard" in d or not {"accent", "motion"}.intersection(d),
              "Submit appearance with dashboard preferences.")
        if "dashboard" in d:
            layout = parse_dashboard(d.get("dashboard"), a)
            choices = a.dashboard if isinstance(a.dashboard, dict) else {}
            for key, allowed in (("accent", ("business","blue","violet","teal","berry","orange")),
                                 ("motion", ("expressive","gentle","reduced"))):
                if key in d:
                    check(d[key] in allowed, "Choose an available appearance.")
                    layout[key] = d[key]
                elif key in choices:
                    layout[key] = choices[key]
            a.dashboard = layout
            a.activity = next(w["visible"] for w in layout["widgets"] if w["key"] == "activity")
        else:
            a.activity = d.get("activity") == "yes"
    check(d.get("theme") in ("system", "light", "dark"))
    a.theme = d["theme"]
    a.version += 1
    a.save(update_fields=["version", "display", "photo", "theme", "landing", "activity", "dashboard"])
    event(request.user, a, "profile.updated")
    return Response(mine(a))


@api_view(["GET"])
@permission_classes([Administration])
def directory(request):
    return Response([summary(a) for a in Account.objects.select_related("user").order_by("-user__is_superuser", "display")])


@api_view(["GET"])
@permission_classes([Administration])
def history(request, key):
    account = get_object_or_404(Account, pk=key)
    actors = dict(User.objects.values_list("pk", "username"))
    return Response([dict(at=e.created, action=e.action, actor=actors.get(e.actor, "System"))
                     for e in Event.objects.filter(target=account.pk).order_by("-created")[:100]])


@sensitive_post_parameters()
@api_view(["POST"])
@permission_classes([Administration])
@parser_classes([MultiPartParser, FormParser])
@transaction.atomic
def manage(request):
    admin = locked(request)
    if not is_owner(admin.user):
        raise PermissionDenied()
    d = request.data
    op = d.get("action")
    if op == "create":
        fields(request, "action username display email photo password")
        name = User.normalize_username(d.get("username", "").strip())
        check(0 < len(name) <= 150, "Enter a username.")
        u = User(username=name)
        a = Account(user=u, required=True)
        info(a, d)
        credentials(u, d.get("password"))
        try:
            u.full_clean()
            u.save(force_insert=True)
        except (Invalid, IntegrityError):
            raise ValidationError({"detail": "Username is unavailable or invalid."})
        a.user = u
        a.save(force_insert=True)
    else:
        check(op in ("edit", "disable", "reactivate", "reset", "require", "revoke", "retire", "grant_vault", "remove_vault"))
        fields(request, "action id version " + ("display email photo remove" if op == "edit" else
             "confirm password" if op == "reset" else "confirm"))
        try:
            key = UUID(str(d.get("id")))
        except ValueError:
            raise ValidationError({"detail": "Select an account."})
        a = get_object_or_404(Account.objects.select_related("user").select_for_update(), pk=key)
        u = a.user
        version(a, d)
        check(not a.retired, "Retired identities cannot be reused.")
        if u.is_superuser and op != "revoke":
            raise PermissionDenied("Manage your own details under Profile.")
        if op == "reactivate":
            check(not u.is_active, "This account is already active.")
        if op in ("disable", "reset", "require"):
            check(u.is_active, "Reactivate this account first.")
        if op == "edit":
            info(a, d)
            u.save(update_fields=["email"])
        else:
            check(d.get("confirm") == "yes", "Confirm this operation.")
            if op in ("grant_vault", "remove_vault"):
                grant = op == "grant_vault"
                check(not grant or u.is_active, "Reactivate this account first.")
                check(a.vault_access != grant, "Vault access already matches this request.")
                a.vault_access = grant
            if op == "reset":
                credentials(u, d.get("password"))
                u.save(update_fields=["password"])
            if op in ("require", "reset"):
                a.required = True
            if op in ("disable", "reactivate", "retire"):
                u.is_active = op == "reactivate"
                if op == "retire":
                    a.retired = True
                    a.vault_access = False
                    u.set_unusable_password()
                u.save(update_fields=["is_active", "password"])
            a.generation += 1
        a.version += 1
        a.save(update_fields=["display", "photo", "retired", "required", "generation", "version", "vault_access"])
        if op in ("reset", "require", "disable", "retire", "revoke", "grant_vault", "remove_vault"):
            from notifications.push import revoke_account_subscriptions
            revoke_account_subscriptions(a, actor=request.user)
    event(request.user, a, "account." + op)
    return Response(summary(a))
