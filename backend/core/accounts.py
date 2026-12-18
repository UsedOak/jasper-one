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
                administrator=u.is_superuser, version=a.version, required=a.required,
                photo=bool(a.photo), created=u.date_joined, last=u.last_login,
                status="Retired" if a.retired else "Active" if u.is_active else "Disabled")


def mine(a):
    return dict(**summary(a), theme=a.theme, landing=a.landing, activity=a.activity)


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
    request.session.pop("vault", None)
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
    if set(d) == {"theme"}:
        fields(request, "theme")
    else:
        fields(request, "version display email photo remove theme landing activity")
        version(a, d)
        info(a, d)
        a.user.save(update_fields=["email"])
        check(d.get("landing") in ("/", "/projects", "/customers", "/opportunities", "/equipment", "/files", "/business"))
        a.landing = d["landing"]
        a.activity = d.get("activity") == "yes"
    check(d.get("theme") in ("system", "light", "dark"))
    a.theme = d["theme"]
    a.version += 1
    a.save(update_fields=["version", "display", "photo", "theme", "landing", "activity"])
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
        check(op in ("edit", "disable", "reactivate", "reset", "require", "revoke", "retire"))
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
            if op == "reset":
                credentials(u, d.get("password"))
                u.save(update_fields=["password"])
            if op in ("require", "reset"):
                a.required = True
            if op in ("disable", "reactivate", "retire"):
                u.is_active = op == "reactivate"
                if op == "retire":
                    a.retired = True
                    u.set_unusable_password()
                u.save(update_fields=["is_active", "password"])
            a.generation += 1
        a.version += 1
        a.save(update_fields=["display", "photo", "retired", "required", "generation", "version"])
    event(request.user, a, "account." + op)
    return Response(summary(a))
