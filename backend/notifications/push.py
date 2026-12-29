"""Encrypted Web Push devices, endpoint safety and the bounded delivery worker.

Only the workflow process sends push. Web requests validate and store encrypted
subscriptions, list safe device state and queue an explicit test notification.
No endpoint, browser key, ciphertext or push payload enters logs or audit rows.
"""

import base64
import binascii
import ipaddress
import json
import logging
import os
import re
import socket
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

import pywebpush
import requests
import urllib3
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.db import IntegrityError, connection, transaction
from django.db.models import Max, Q
from django.shortcuts import get_object_or_404
from django.utils.crypto import salted_hmac
from django.utils.timezone import now
from foundation.ledger import record_history
from foundation.policy import Conflict, PersonalAccess
from py_vapid import Vapid
from requests.adapters import HTTPAdapter
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.parsers import JSONParser
from rest_framework.response import Response

from foundation.policy import can_use_vault
from .center import source_state
from . import diagnostics
from .models import Notification, NotificationLog, PushDelivery, PushSubscription
from .preferences import (
    KIND_CATEGORY,
    quiet_not_before,
)
from .preferences import view as preference_view

logger = logging.getLogger("jasper.push")

VAPID_SUBJECT = "mailto:notifications@jasper-one.invalid"
MAX_DEVICES = 10
MAX_ENDPOINT_LENGTH = 4096
MAX_LABEL = 80
MAX_BATCH = 20
LEASE_SECONDS = 60
ATTEMPT_TIMEOUT = 5.0
# U6 confirmed defaults (2026-12-25): five attempts, 24-hour expiry.
DELIVERY_EXPIRY = timedelta(hours=24)
BACKOFF_SECONDS = (60, 300, 900, 3600, 14400)
TEST_PUSH_LIMIT = 3
TEST_PUSH_WINDOW = timedelta(minutes=10)
WRITE_LIMIT = 20
WRITE_WINDOW = timedelta(minutes=10)
ALLOWED_PORT = 443
LABEL_RE = re.compile(r"^[^\x00-\x1f\x7f]+$")
HOST_LABEL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
B64URL_RE = re.compile(r"^[A-Za-z0-9_-]+={0,2}$")
RETRY_AFTER_MAX = 3600
FAILURE_LABELS = {
    "network": "Network error",
    "rate_limited": "Rate limited",
    "provider_error": "Push service error",
    "rejected": "Rejected",
    "expired": "Expired",
}
FAILURE_GUIDANCE = {
    "network": "The connection failed. Check the network and retry later.",
    "rate_limited": "The push service rate limited this device. Retry later.",
    "provider_error": "The push service returned an error. Retry later.",
    "rejected": "The push service rejected this device. Register it again.",
    "expired": "This subscription expired. Register the device again.",
}
_BLOCKED_V4 = tuple(
    ipaddress.ip_network(value)
    for value in (
        "0.0.0.0/8",
        "10.0.0.0/8",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "172.16.0.0/12",
        "192.0.0.0/24",
        "192.0.2.0/24",
        "192.168.0.0/16",
        "198.18.0.0/15",
        "198.51.100.0/24",
        "203.0.113.0/24",
        "224.0.0.0/4",
        "240.0.0.0/4",
        "255.255.255.255/32",
    )
)
_BLOCKED_V6 = tuple(
    ipaddress.ip_network(value)
    for value in (
        "::/128",
        "::1/128",
        "::ffff:0:0/96",
        "64:ff9b::/96",
        "100::/64",
        "2001:db8::/32",
        "fc00::/7",
        "fe80::/10",
        "ff00::/8",
    )
)


class PushUnavailable(Exception):
    """Safe, redacted failure for a missing or invalid credential."""


class EndpointError(ValueError):
    """Safe endpoint validation failure without reflecting the endpoint."""


@dataclass(frozen=True)
class PushReply:
    status: int
    retry_after: str = ""


class _PinnedAdapter(HTTPAdapter):
    """Connect to the validated IP while verifying TLS for the endpoint host."""

    def __init__(self, host, ip_address):
        self._host = host
        self._ip = str(ip_address).strip("[]")
        super().__init__(max_retries=0)

    def get_connection_with_tls_context(self, request, verify, proxies=None, cert=None):
        kwargs = {
            key: value
            for key, value in self.poolmanager.connection_pool_kw.items()
            if key
            not in (
                "host",
                "port",
                "server_hostname",
                "assert_hostname",
                "cert_reqs",
                "ca_certs",
                "ca_cert_dir",
                "ca_cert_data",
                "maxsize",
                "block",
            )
        }
        return urllib3.HTTPSConnectionPool(
            self._ip,
            ALLOWED_PORT,
            maxsize=1,
            block=False,
            server_hostname=self._host,
            assert_hostname=self._host,
            **kwargs,
        )


def _push_session(host, ip_address):
    class RedirectSafeSession(requests.Session):
        def post(self, url, data=None, json=None, **kwargs):
            kwargs["allow_redirects"] = False
            return super().post(url, data=data, json=json, **kwargs)

    session = RedirectSafeSession()
    session.trust_env = False
    session.max_redirects = 0
    session.mount("https://", _PinnedAdapter(host, ip_address))
    return session


def _b64url(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode_b64url(value, field):
    if (
        not isinstance(value, str)
        or not 0 < len(value) <= 256
        or not B64URL_RE.fullmatch(value)
        or "=" in value.rstrip("=")
    ):
        raise ValidationError({"detail": f"Invalid browser {field} key."})
    clean = value.rstrip("=")
    if len(clean) % 4 == 1:
        raise ValidationError({"detail": f"Invalid browser {field} key."})
    padded = clean + "=" * (-len(clean) % 4)
    try:
        return base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True)
    except (ValueError, binascii.Error, UnicodeError):
        raise ValidationError({"detail": f"Invalid browser {field} key."}) from None


def _browser_keys(data):
    if not isinstance(data, dict) or set(data) != {"p256dh", "auth"}:
        raise ValidationError({"detail": "Send the browser p256dh and auth keys."})
    public = _decode_b64url(data.get("p256dh"), "p256dh")
    auth = _decode_b64url(data.get("auth"), "auth")
    if len(public) != 65 or public[0] != 0x04:
        raise ValidationError({"detail": "Invalid browser p256dh key."})
    try:
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), public)
    except ValueError:
        raise ValidationError({"detail": "Invalid browser p256dh key."}) from None
    if len(auth) != 16:
        raise ValidationError({"detail": "Invalid browser auth key."})
    return public, auth


def _clean_label(value):
    if (
        not isinstance(value, str)
        or "\x00" in value
        or len(value.strip()) == 0
        or len(value.strip()) > MAX_LABEL
        or not LABEL_RE.fullmatch(value.strip())
    ):
        raise ValidationError({"detail": "Choose a device label up to 80 characters."})
    return value.strip()


def _key_path():
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    if not directory:
        raise PushUnavailable("Push signing key is unavailable.")
    return Path(directory) / "push.key"


def contact():
    from django.core.exceptions import ValidationError as Invalid
    from django.core.validators import URLValidator, validate_email
    value = os.getenv("JASPER_VAPID_SUBJECT", VAPID_SUBJECT)
    try:
        if not value.isascii() or len(value)>512 or any(c.isspace() for c in value):
            raise ValueError
        if value.startswith("mailto:"):
            validate_email(value[7:])
        else:
            URLValidator(schemes=["https"])(value)
            parsed = urlsplit(value)
            if parsed.username is not None or parsed.query or parsed.fragment:
                raise ValueError
    except (ValueError, Invalid):
        raise PushUnavailable("Check the server push contact address.") from None
    return value


def load_vapid():
    """Validate the public contact and load the original signing credential."""
    contact()

    try:
        data = _key_path().read_bytes()
        if data.lstrip().startswith(b"-----BEGIN"):
            vapid = Vapid.from_pem(data)
        elif len(data) == 32:
            vapid = Vapid.from_raw(base64.urlsafe_b64encode(data).rstrip(b"="))
        else:
            raise ValueError
        key = vapid.private_key
        if not isinstance(key, ec.EllipticCurvePrivateKey) or not isinstance(
            key.curve, ec.SECP256R1
        ):
            raise TypeError("Unsupported signing key.")
        public = vapid.public_key.public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
        if len(public) != 65 or public[0] != 0x04:
            raise ValueError
    except Exception:  # noqa: BLE001 - fail closed on any key read or parse error
        raise PushUnavailable("Push signing key is unavailable.") from None
    return vapid


def public_key(vapid):
    raw = vapid.public_key.public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
    )
    return _b64url(raw)


def _storage_cipher():
    try:
        from equipment.vault import cipher

        return cipher()
    except Exception:  # noqa: BLE001 - fail closed on any vault key error
        raise PushUnavailable("Push storage key is unavailable.") from None


def _binding(subscription_id, account_id, version, field):
    return f"jo1:push:{subscription_id}:{account_id}:{version}:{field}".encode()


def _seal(cipher, plaintext, binding):
    nonce = os.urandom(12)
    return nonce + cipher.encrypt(nonce, plaintext, binding)


def _open(cipher, data, binding):
    raw = bytes(data)
    if len(raw) < 28:
        raise ValueError("Invalid sealed value")
    return cipher.decrypt(raw[:12], raw[12:], binding)


def seal_subscription_fields(subscription, endpoint, p256dh, auth):
    """Encrypt endpoint and browser keys with binding to row, account and version."""
    cipher = _storage_cipher()
    subscription.endpoint = _seal(
        cipher,
        endpoint.encode("ascii"),
        _binding(
            subscription.id, subscription.account_id, subscription.version, "endpoint"
        ),
    )
    subscription.p256dh = _seal(
        cipher,
        bytes(p256dh),
        _binding(
            subscription.id, subscription.account_id, subscription.version, "p256dh"
        ),
    )
    subscription.auth = _seal(
        cipher,
        bytes(auth),
        _binding(
            subscription.id, subscription.account_id, subscription.version, "auth"
        ),
    )


def unseal_subscription(subscription):
    cipher = _storage_cipher()
    endpoint = _open(
        cipher,
        subscription.endpoint,
        _binding(
            subscription.id, subscription.account_id, subscription.version, "endpoint"
        ),
    ).decode("ascii")
    p256dh = _open(
        cipher,
        subscription.p256dh,
        _binding(
            subscription.id, subscription.account_id, subscription.version, "p256dh"
        ),
    )
    auth = _open(
        cipher,
        subscription.auth,
        _binding(
            subscription.id, subscription.account_id, subscription.version, "auth"
        ),
    )
    return endpoint, p256dh, auth


def endpoint_hash(endpoint):
    return salted_hmac("push.endpoint", endpoint, algorithm="sha256").hexdigest()


def _public_ip(value):
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    if not (
        address.is_global
        and not address.is_multicast
        and not address.is_private
        and not address.is_loopback
        and not address.is_link_local
        and not address.is_reserved
        and not address.is_unspecified
    ):
        return False
    networks = _BLOCKED_V4 if address.version == 4 else _BLOCKED_V6
    return not any(address in network for network in networks)


class ResolutionUnavailable(EndpointError):
    """A transient resolver outage gives no authority to connect or revoke."""


def _safe_lookup(host, port):
    executor = ThreadPoolExecutor(max_workers=1)
    try:
        future = executor.submit(socket.getaddrinfo, host, port, 0, socket.SOCK_STREAM)
        try:
            results = future.result(timeout=3.0)
        except Exception:  # noqa: BLE001 - fail closed on resolver failure or timeout
            raise ResolutionUnavailable("Push endpoint could not be resolved.") from None
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
    addresses = []
    for item in results[:64]:
        try:
            address = item[4][0]
        except (IndexError, TypeError):
            continue
        if address not in addresses:
            addresses.append(address)
    return addresses


def _resolve(host, port):
    return _safe_lookup(host, port)


def endpoint_targets(endpoint, resolver=None):
    """Validate HTTPS endpoint syntax and resolve only public addresses."""
    if not isinstance(endpoint, str) or not 0 < len(endpoint) <= MAX_ENDPOINT_LENGTH:
        raise EndpointError("Enter a valid push service endpoint.")
    if (
        not endpoint.isascii()
        or "\\" in endpoint
        or any(ord(ch) < 0x21 or ord(ch) == 0x7F for ch in endpoint)
    ):
        raise EndpointError("Enter a valid push service endpoint.")
    if "#" in endpoint:
        raise EndpointError("Enter a valid push service endpoint.")
    try:
        parts = urlsplit(endpoint)
        port = parts.port
    except ValueError:
        raise EndpointError("Enter a valid push service endpoint.") from None
    if parts.scheme.lower() != "https":
        raise EndpointError("Push endpoints must use HTTPS.")
    if (
        not parts.hostname
        or parts.username is not None
        or parts.password is not None
        or "@" in parts.netloc
    ):
        raise EndpointError("Enter a valid push service endpoint.")
    if port not in (None, ALLOWED_PORT):
        raise EndpointError("Push endpoints must use port 443.")
    host = parts.hostname.lower()
    if len(host) > 253 or host.endswith("."):
        raise EndpointError("Enter a valid push service endpoint.")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        if not _public_ip(str(literal)):
            raise EndpointError("Push endpoints must use a public HTTPS address.")
        addresses = [str(literal)]
        netloc = f"[{host}]" if literal.version == 6 else host
    else:
        labels = host.split(".")
        if len(labels) < 2 or any(
            not HOST_LABEL_RE.fullmatch(label) for label in labels
        ):
            raise EndpointError("Enter a valid push service endpoint.")
        lookup = resolver or DEFAULT_RESOLVER
        try:
            raw = lookup(host, ALLOWED_PORT)
        except EndpointError:
            raise
        except Exception:  # noqa: BLE001 - fail closed on resolver failure
            raise ResolutionUnavailable("Push endpoint could not be resolved.") from None
        if isinstance(raw, str):
            raw = [raw]
        try:
            addresses = []
            for item in raw:
                if not isinstance(item, str):
                    raise EndpointError("Push endpoint could not be resolved.")
                address = item.split("%", 1)[0]
                ipaddress.ip_address(address)
                if address not in addresses:
                    addresses.append(address)
        except ValueError:
            raise ResolutionUnavailable("Push endpoint could not be resolved.") from None
        if not addresses:
            raise ResolutionUnavailable("Push endpoint could not be resolved.")
        if len(addresses) > 16:
            raise EndpointError("Push endpoint could not be resolved.")
        if any(not _public_ip(address) for address in addresses):
            raise EndpointError("Push endpoints must use public HTTPS addresses.")
        netloc = host
    path = parts.path or "/"
    normalized = urlunsplit(("https", netloc, path, parts.query, ""))
    return normalized, tuple(addresses)


def validate_endpoint(endpoint, resolver=None):
    return endpoint_targets(endpoint, resolver)[0]


def _send_via_pywebpush(
    *,
    endpoint,
    p256dh,
    auth,
    payload,
    vapid,
    ip_address,
    timeout=ATTEMPT_TIMEOUT,
    session_factory=None,
):
    host = urlsplit(endpoint).hostname
    session = (session_factory or _push_session)(host, ip_address)
    try:
        response = pywebpush.webpush(
            subscription_info={
                "endpoint": endpoint,
                "keys": {"p256dh": _b64url(p256dh), "auth": _b64url(auth)},
            },
            data=payload,
            vapid_private_key=vapid,
            vapid_claims={"sub": contact()},
            ttl=86400,
            timeout=timeout,
            requests_session=session,
        )
    except pywebpush.WebPushException as exc:
        response = getattr(exc, "response", None)
        if response is None:
            raise
        return PushReply(
            status=int(response.status_code),
            retry_after=str(response.headers.get("Retry-After", "") or ""),
        )
    header = response.headers.get("Retry-After", "") if response.headers else ""
    return PushReply(status=int(response.status_code), retry_after=str(header or ""))


DEFAULT_RESOLVER = _resolve
DEFAULT_TRANSPORT = _send_via_pywebpush
_WEBPUSH_TRANSPORT = _send_via_pywebpush


def _log_delivery(action, notification, status):
    record_history(
        NotificationLog,
        actor=None,
        action=action,
        subject=notification.pk,
        metadata={
            "kind": notification.kind,
            "priority": notification.priority,
            "status": status,
            "source_type": notification.source_type,
            "source_id": str(notification.source_id),
        },
    )


def _log_subscription(actor, action, subscription, status):
    record_history(
        NotificationLog,
        actor=actor,
        action=action,
        subject=subscription.pk,
        metadata={"status": status},
    )


def _bounded_retry_after(value, default):
    try:
        seconds = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    if seconds <= 0:
        return default
    return min(seconds, RETRY_AFTER_MAX)


def _attempts(delivery):
    return min(delivery.attempts + 1, 5)


def _backoff(attempts):
    return BACKOFF_SECONDS[min(max(attempts, 1) - 1, len(BACKOFF_SECONDS) - 1)]


def _finish_delivery(
    pk,
    token,
    at,
    *,
    status,
    failure="",
    next_attempt=None,
    not_before=None,
    attempted=False,
    attempt_status="",
    sent=False,
    subscription_fields=None,
    disable_failure=None,
    cancel_siblings=False,
    log_action=None,
    log_status=None,
):
    with transaction.atomic():
        current = (
            PushDelivery.objects.select_for_update()
            .select_related("notification")
            .filter(pk=pk)
            .first()
        )
        if (
            current is None
            or current.status != "queued"
            or current.lease_owner != token
        ):
            return False
        notification = current.notification
        subscription = (
            PushSubscription.objects.select_for_update()
            .filter(pk=current.subscription_id)
            .first()
        )
        if subscription is None:
            current.status = "cancelled"
            current.next_attempt = None
            current.lease_owner = None
            current.lease_expires = None
            current.save(
                update_fields=[
                    "status",
                    "next_attempt",
                    "lease_owner",
                    "lease_expires",
                ]
            )
            return False
        fields = [
            "status",
            "failure",
            "next_attempt",
            "lease_owner",
            "lease_expires",
        ]
        current.status = status
        current.failure = failure
        current.next_attempt = next_attempt
        current.lease_owner = None
        current.lease_expires = None
        if not_before is not None:
            current.not_before = not_before
            fields.append("not_before")
        if sent:
            current.sent_at = at
            fields.append("sent_at")
        if attempt_status:
            current.last_attempt = at
            current.last_status = attempt_status[:12]
            fields.extend(["last_attempt", "last_status"])
        if attempted:
            current.attempts = min(current.attempts + 1, 5)
            fields.append("attempts")
        current.save(update_fields=fields)

        sub_fields = []
        if subscription_fields:
            for key, value in subscription_fields.items():
                setattr(subscription, key, value)
                if key not in sub_fields:
                    sub_fields.append(key)
        if disable_failure is not None:
            subscription.disabled_at = at
            subscription.failure = disable_failure
            subscription.failures = min(subscription.failures + 1, 1000)
            for key in ("disabled_at", "failure", "failures"):
                if key not in sub_fields:
                    sub_fields.append(key)
            cancel_siblings = True
        if sub_fields:
            subscription.save(update_fields=sub_fields)
        if cancel_siblings:
            PushDelivery.objects.filter(
                subscription=subscription, status="queued"
            ).exclude(pk=current.pk).update(
                status="cancelled",
                next_attempt=None,
                lease_owner=None,
                lease_expires=None,
            )
            _log_subscription(
                None,
                "push.subscription.disabled",
                subscription,
                "disabled" if disable_failure is not None else subscription.failure,
            )
        if log_action and log_status:
            _log_delivery(log_action, notification, log_status)
    return True


def _reschedule(pk, token, at, not_before):
    with transaction.atomic():
        current = PushDelivery.objects.select_for_update().filter(pk=pk).first()
        if (
            current is None
            or current.status != "queued"
            or current.lease_owner != token
        ):
            return False
        current.not_before = not_before
        current.next_attempt = not_before
        current.lease_owner = None
        current.lease_expires = None
        current.save(
            update_fields=[
                "not_before",
                "next_attempt",
                "lease_owner",
                "lease_expires",
            ]
        )
    return True


def _release_lease(pk, token, at):
    with transaction.atomic():
        current = PushDelivery.objects.select_for_update().filter(pk=pk).first()
        if (
            current is None
            or current.status != "queued"
            or current.lease_owner != token
        ):
            return False
        current.next_attempt = at
        current.lease_owner = None
        current.lease_expires = None
        current.save(update_fields=["next_attempt", "lease_owner", "lease_expires"])
    return True


def _process_delivery(pk, token, at, sender, resolver, vapid):
    delivery = (
        PushDelivery.objects.select_related(
            "notification",
            "subscription",
            "subscription__account",
            "subscription__account__user",
        )
        .filter(pk=pk)
        .first()
    )
    if delivery is None or delivery.status != "queued" or delivery.lease_owner != token:
        return "skipped"
    notification = delivery.notification
    subscription = delivery.subscription
    account = subscription.account
    if notification.created <= at - DELIVERY_EXPIRY:
        _finish_delivery(
            pk,
            token,
            at,
            status="failed",
            failure="expired",
            attempt_status="expired",
            log_action="push.failed",
            log_status="failed",
        )
        return "failed"
    if (
        account.retired
        or account.required
        or not account.user.is_active
        or account.user.is_staff != account.user.is_superuser
        or (notification.source_type == "platform" and not account.user.is_superuser)
        or (notification.source_type == "credential" and not can_use_vault(account.user))
    ):
        _finish_delivery(
            pk,
            token,
            at,
            status="cancelled",
            log_action="push.cancelled",
            log_status="cancelled",
        )
        return "cancelled"
    if subscription.disabled_at is not None:
        _finish_delivery(
            pk,
            token,
            at,
            status="cancelled",
            log_action="push.cancelled",
            log_status="cancelled",
        )
        return "cancelled"
    if subscription.generation != account.generation:
        _finish_delivery(
            pk,
            token,
            at,
            status="cancelled",
            disable_failure="expired",
            log_action="push.cancelled",
            log_status="cancelled",
        )
        return "cancelled"
    if (
        notification.resolved_at is not None
        or notification.dismissed_at is not None
        or notification.read_at is not None
    ):
        _finish_delivery(
            pk,
            token,
            at,
            status="cancelled",
            log_action="push.cancelled",
            log_status="cancelled",
        )
        return "cancelled"
    if notification.source_type != "test":
        state = source_state(notification, at)
        if state.get("resolution"):
            _finish_delivery(
                pk,
                token,
                at,
                status="cancelled",
                log_action="push.cancelled",
                log_status="cancelled",
            )
            return "cancelled"
    if notification.kind != "test":
        prefs = preference_view(account)
        category = KIND_CATEGORY.get(notification.kind)
        allowed = (
            prefs["push_enabled"]
            and category is not None
            and prefs["categories"].get(category, False)
            and prefs["priorities"].get(notification.priority, False)
            and not (notification.kind == "work_escalated" and not prefs["escalations"])
        )
        if not allowed:
            _finish_delivery(
                pk,
                token,
                at,
                status="cancelled",
                log_action="push.cancelled",
                log_status="cancelled",
            )
            return "cancelled"
        quiet = quiet_not_before(prefs, at, notification.kind, notification.priority)
        if quiet > at:
            _reschedule(pk, token, at, quiet)
            return "queued"
        if delivery.not_before is not None and delivery.not_before > at:
            _reschedule(pk, token, at, delivery.not_before)
            return "queued"
    try:
        endpoint, p256dh, auth = unseal_subscription(subscription)
    except PushUnavailable:
        _release_lease(pk, token, at)
        return "skipped"
    except (InvalidTag, ValueError, KeyError, TypeError, UnicodeError):
        _finish_delivery(
            pk,
            token,
            at,
            status="failed",
            failure="rejected",
            attempted=True,
            attempt_status="rejected",
            disable_failure="rejected",
            log_action="push.failed",
            log_status="failed",
        )
        return "failed"
    try:
        endpoint, addresses = endpoint_targets(endpoint, resolver)
    except ResolutionUnavailable:
        attempts = _attempts(delivery)
        retry = attempts < 5
        _finish_delivery(pk, token, at, status="queued" if retry else "failed", failure="network",
                         attempted=True, attempt_status="dns",
                         next_attempt=at + timedelta(seconds=_backoff(attempts)) if retry else None,
                         log_action="push.retry" if retry else "push.failed",
                         log_status="queued" if retry else "failed")
        return "queued" if retry else "failed"
    except EndpointError:
        _finish_delivery(
            pk,
            token,
            at,
            status="failed",
            failure="rejected",
            attempted=True,
            attempt_status="rejected",
            disable_failure="rejected",
            log_action="push.failed",
            log_status="failed",
        )
        return "failed"
    # DNS and earlier items in this batch can consume a lease. Recheck ownership
    # immediately before transport and reserve a full attempt window.
    if not PushDelivery.objects.filter(pk=pk, status="queued", lease_owner=token,
            subscription__disabled_at=None, subscription__version=subscription.version,
            subscription__account__user__is_active=True,
            subscription__account__generation=account.generation,
            notification__resolved_at=None, notification__dismissed_at=None,
            notification__read_at=None).update(lease_expires=max(now(),at)+timedelta(seconds=LEASE_SECONDS)):
        return "skipped"
    payload = json.dumps(
        {
            "v": 1,
            "id": str(notification.pk),
            "kind": notification.kind,
            "priority": notification.priority,
        },
        separators=(",", ":"),
    )
    attempts = _attempts(delivery)
    expired = notification.created <= at - DELIVERY_EXPIRY
    reply = None
    network = False
    timed_out = False
    try:
        reply = sender(
            endpoint=endpoint,
            p256dh=p256dh,
            auth=auth,
            payload=payload,
            vapid=vapid,
            ip_address=addresses[0],
            timeout=ATTEMPT_TIMEOUT,
        )
    except (TimeoutError, requests.Timeout):
        timed_out = True
        network = True
    except (requests.RequestException, OSError):
        network = True
    except pywebpush.WebPushException as exc:
        response = getattr(exc, "response", None)
        if response is None:
            network = True
        else:
            reply = PushReply(
                status=int(response.status_code),
                retry_after=str(response.headers.get("Retry-After", "") or ""),
            )
    except Exception:  # noqa: BLE001 - unknown transport failure is retryable
        reply = PushReply(status=500)

    if network:
        if attempts >= 5 or expired:
            _finish_delivery(
                pk,
                token,
                at,
                status="failed",
                failure="expired",
                attempted=True,
                attempt_status="timeout" if timed_out else "network",
                subscription_fields={
                    "failures": min(subscription.failures + 1, 1000),
                    "failure": "network",
                },
                log_action="push.failed",
                log_status="failed",
            )
            return "failed"
        _finish_delivery(
            pk,
            token,
            at,
            status="queued",
            failure="network",
            next_attempt=at + timedelta(seconds=_backoff(attempts)),
            attempted=True,
            attempt_status="timeout" if timed_out else "network",
            subscription_fields={
                "failures": min(subscription.failures + 1, 1000),
                "failure": "network",
            },
            log_action="push.retry",
            log_status="queued",
        )
        return "queued"

    if isinstance(reply, int):
        status = reply
        retry_after = ""
    else:
        status = int(getattr(reply, "status", 0))
        retry_after = str(getattr(reply, "retry_after", "") or "")
    status_class = f"{status // 100}xx" if 100 <= status < 600 else "error"

    if 200 <= status < 300:
        _finish_delivery(
            pk,
            token,
            at,
            status="sent",
            attempted=True,
            attempt_status=status_class,
            sent=True,
            subscription_fields={
                "last_success": at,
                "failures": 0,
                "failure": "",
            },
            log_action="push.sent",
            log_status="sent",
        )
        return "sent"
    if status in (401,403):
        _finish_delivery(pk,token,at,status="failed",failure="rejected",attempted=True,
                         attempt_status=str(status),log_action="push.failed",log_status="failed")
        return "failed"
    if status in (404, 410):
        _finish_delivery(
            pk,
            token,
            at,
            status="failed",
            failure="expired",
            attempted=True,
            attempt_status=status_class,
            subscription_fields={
                "failures": min(subscription.failures + 1, 1000),
                "failure": "expired",
            },
            disable_failure="expired",
            log_action="push.failed",
            log_status="failed",
        )
        return "failed"
    if status == 429:
        delay = _bounded_retry_after(retry_after, _backoff(attempts))
        if attempts >= 5 or expired:
            _finish_delivery(
                pk,
                token,
                at,
                status="failed",
                failure="expired",
                attempted=True,
                attempt_status=status_class,
                subscription_fields={
                    "failures": min(subscription.failures + 1, 1000),
                    "failure": "rate_limited",
                },
                log_action="push.failed",
                log_status="failed",
            )
            return "failed"
        _finish_delivery(
            pk,
            token,
            at,
            status="queued",
            failure="rate_limited",
            next_attempt=at + timedelta(seconds=delay),
            attempted=True,
            attempt_status=status_class,
            subscription_fields={
                "failures": min(subscription.failures + 1, 1000),
                "failure": "rate_limited",
            },
            log_action="push.retry",
            log_status="queued",
        )
        return "queued"
    if status == 408 or 500 <= status < 600:
        category = "network" if status == 408 else "provider_error"
        if attempts >= 5 or expired:
            _finish_delivery(
                pk,
                token,
                at,
                status="failed",
                failure="expired",
                attempted=True,
                attempt_status=status_class,
                subscription_fields={
                    "failures": min(subscription.failures + 1, 1000),
                    "failure": category,
                },
                log_action="push.failed",
                log_status="failed",
            )
            return "failed"
        _finish_delivery(
            pk,
            token,
            at,
            status="queued",
            failure=category,
            next_attempt=at + timedelta(seconds=_backoff(attempts)),
            attempted=True,
            attempt_status=status_class,
            subscription_fields={
                "failures": min(subscription.failures + 1, 1000),
                "failure": category,
            },
            log_action="push.retry",
            log_status="queued",
        )
        return "queued"
    _finish_delivery(
        pk,
        token,
        at,
        status="failed",
        failure="rejected",
        attempted=True,
        attempt_status=status_class if status_class != "error" else "rejected",
        subscription_fields={
            "failures": min(subscription.failures + 1, 1000),
            "failure": "rejected",
        },
        disable_failure="rejected",
        log_action="push.failed",
        log_status="failed",
    )
    return "failed"


def _claim(at, limit):
    token = uuid4()
    claimed = []
    with transaction.atomic():
        rows = list(
            PushDelivery.objects.select_for_update(skip_locked=True, of=("self",))
            .filter(status="queued")
            .filter(Q(lease_expires__isnull=True) | Q(lease_expires__lte=at))
            .filter(
                Q(next_attempt__isnull=True)
                | Q(next_attempt__lte=at)
                | Q(notification__created__lte=at - DELIVERY_EXPIRY)
            )
            .order_by("next_attempt", "id")[:limit]
        )
        for delivery in rows:
            delivery.lease_owner = token
            delivery.lease_expires = at + timedelta(seconds=LEASE_SECONDS)
            delivery.save(update_fields=["lease_owner", "lease_expires"])
            claimed.append(delivery.pk)
    return token, claimed


def run_push_worker(*args, **kwargs):
    from core.platform.health import observe
    summary = _run_push_worker(*args, **kwargs)
    observe("push",str(summary["skipped"] or "verified"),summary)
    return summary


def _run_push_worker(
    transport=None,
    resolver=None,
    at=None,
    limit=MAX_BATCH,
    vapid=None,
):
    """Claim a bounded batch, send outside transactions, record short results."""
    at = at or now()
    limit = max(1, min(int(limit), MAX_BATCH))
    summary = {
        "claimed": 0,
        "sent": 0,
        "failed": 0,
        "queued": 0,
        "cancelled": 0,
        "skipped": 0,
    }
    sender = transport or DEFAULT_TRANSPORT
    if (
        connection.in_atomic_block
        and transport is None
        and sender is _WEBPUSH_TRANSPORT
    ):
        summary["skipped"] = "atomic"
        return summary
    if vapid is None:
        try:
            vapid = load_vapid()
        except PushUnavailable:
            logger.warning("Push signing key unavailable; delivery batch skipped.")
            summary["skipped"] = "key_unavailable"
            return summary
    try:
        _storage_cipher()
    except PushUnavailable:
        logger.warning("Push storage key unavailable; delivery batch skipped.")
        summary["skipped"] = "storage_key_unavailable"
        return summary
    resolver = resolver or DEFAULT_RESOLVER
    token, claimed = _claim(at, limit)
    summary["claimed"] = len(claimed)
    for pk in claimed:
        outcome = _process_delivery(pk, token, at, sender, resolver, vapid)
        summary[outcome] = summary.get(outcome, 0) + 1
    return summary


def _active_devices(account):
    return list(
        PushSubscription.objects.filter(
            account=account, disabled_at__isnull=True
        ).order_by("created")
    )


def _cancel_subscription_deliveries(subscription):
    return PushDelivery.objects.filter(
        subscription=subscription, status="queued"
    ).update(
        status="cancelled",
        next_attempt=None,
        lease_owner=None,
        lease_expires=None,
    )


def _disable_subscription(subscription, failure, actor, action):
    at = now()
    if subscription.disabled_at is None:
        subscription.disabled_at = at
        subscription.failure = failure
        subscription.save(update_fields=["disabled_at", "failure"])
        _cancel_subscription_deliveries(subscription)
        _log_subscription(actor, action, subscription, "revoked")
    return subscription


def revoke_account_subscriptions(account, actor=None):
    """Revoke every device and cancel queued deliveries for an account lifecycle change."""
    subscriptions = list(
        PushSubscription.objects.select_for_update().filter(
            account=account, disabled_at__isnull=True
        )
    )
    for subscription in subscriptions:
        _disable_subscription(
            subscription, "expired", actor, "push.subscription.revoked"
        )
    PushDelivery.objects.filter(status="queued").filter(
        Q(subscription__account=account) | Q(notification__account=account)
    ).update(
        status="cancelled",
        next_attempt=None,
        lease_owner=None,
        lease_expires=None,
    )
    return len(subscriptions)


def cancel_account_queued_deliveries(account):
    return (
        PushDelivery.objects.filter(status="queued")
        .filter(Q(subscription__account=account) | Q(notification__account=account))
        .update(
            status="cancelled",
            next_attempt=None,
            lease_owner=None,
            lease_expires=None,
        )
    )


def sign_out_push(account, subscription_id=None, endpoint=None, actor=None):
    """Revoke an optional browser device and cancel that account's queued deliveries."""
    revoked = 0
    if subscription_id:
        try:
            key = UUID(str(subscription_id))
        except (ValueError, TypeError, AttributeError):
            key = None
        if key is not None:
            subscription = (
                PushSubscription.objects.select_for_update()
                .filter(pk=key, account=account, disabled_at__isnull=True)
                .first()
            )
            if subscription is not None:
                _disable_subscription(
                    subscription, "expired", actor, "push.subscription.revoked"
                )
                revoked = 1
    elif isinstance(endpoint, str) and 0 < len(endpoint) <= MAX_ENDPOINT_LENGTH:
        digest = endpoint_hash(endpoint)
        subscriptions = list(
            PushSubscription.objects.select_for_update().filter(
                account=account, endpoint_hash=digest, disabled_at__isnull=True
            )
        )
        for subscription in subscriptions:
            _disable_subscription(
                subscription, "expired", actor, "push.subscription.revoked"
            )
            revoked += 1
    cancel_account_queued_deliveries(account)
    return revoked


def _rate_limit(bucket, account, limit, window, at):
    from core.models import Attempt

    key = salted_hmac(bucket, str(account.pk), algorithm="sha256").hexdigest()
    counter, _ = Attempt.objects.select_for_update().get_or_create(
        bucket=key, defaults={"start": at}
    )
    if counter.start <= at - window:
        counter.start = at
        counter.failures = 0
    if counter.failures >= limit:
        return False
    counter.failures += 1
    counter.save(update_fields=["start", "failures"])
    return True


def _guidance(subscription):
    if subscription.disabled_at is not None:
        if subscription.failure in FAILURE_GUIDANCE:
            return FAILURE_GUIDANCE[subscription.failure]
        return "This device was removed. Register it again to receive push."
    return FAILURE_GUIDANCE.get(subscription.failure, "")


def subscription_payload(account):
    public = ""
    available = False
    reason = ""
    try:
        public = public_key(load_vapid())
        _storage_cipher()
        available = True
    except PushUnavailable as exc:
        reason = str(exc)
    last_attempts = {}
    for item in (
        PushDelivery.objects.filter(subscription__account=account)
        .values("subscription_id")
        .annotate(latest=Max("last_attempt"))
    ):
        if item["latest"] is not None:
            last_attempts[item["subscription_id"]] = item["latest"]
    devices = []
    for subscription in PushSubscription.objects.filter(account=account).order_by(
        "-created"
    )[:20]:
        devices.append(
            {
                "id": str(subscription.pk),
                "label": subscription.label,
                "created": subscription.created,
                "lastSeen": subscription.last_seen,
                "lastSuccess": subscription.last_success,
                "lastAttempt": last_attempts.get(subscription.pk),
                "failures": subscription.failures,
                "active": subscription.disabled_at is None,
                "disabledAt": subscription.disabled_at,
                "failure": subscription.failure,
                "failureLabel": FAILURE_LABELS.get(subscription.failure, ""),
                "guidance": _guidance(subscription),
                "version": subscription.version,
            }
        )
    return {
        **diagnostics.overview(account,os.getenv("JASPER_VAPID_SUBJECT",VAPID_SUBJECT)==VAPID_SUBJECT),
        "available": available,
        "reason": reason,
        "publicKey": public,
        "maxDevices": MAX_DEVICES,
        "devices": devices,
        "rateLimits": {"testPerTenMinutes": TEST_PUSH_LIMIT},
        "requirements": {
            "secureContext": True,
            "userGesture": True,
            "serviceWorker": True,
            "note": (
                "Browser push needs a trusted HTTPS origin, permission after a "
                "button click and the app service worker."
            ),
        },
    }


def _check(condition, message):
    if not condition:
        raise ValidationError({"detail": message})


def checked_uuid(value):
    try:
        return UUID(str(value))
    except ValueError:
        raise ValidationError({"detail":"Check the test or device selection."}) from None


def test_payload(account, notice):
    payload = subscription_payload(account)
    payload["test"] = diagnostics.result(notice)
    payload["queued"] = len(payload["test"]["devices"])
    return Response(payload)


def _body(data):
    _check(isinstance(data, dict), "Expected an object.")
    action = data.get("action")
    _check(isinstance(action, str), "Choose a device action.")
    return action


@api_view(["GET", "POST"])
@permission_classes([PersonalAccess])
@parser_classes([JSONParser])
def notifications_subscriptions(request):
    if request.method == "GET":
        from core.models import Account

        account = Account.objects.get(pk=request.user.account.pk)
        return Response(subscription_payload(account))
    action = _body(request.data)
    data = request.data
    if action == "result":
        key = checked_uuid(data.get("id"))
        item = get_object_or_404(Notification,account=request.user.account,kind="test",pk=key)
        return Response({"test":diagnostics.result(item)})
    if action == "match":
        endpoint = data.get("endpoint")
        _check(isinstance(endpoint,str) and 0<len(endpoint)<=MAX_ENDPOINT_LENGTH,"Check the browser subscription.")
        keys = _browser_keys(data.get("keys"))
        account = request.user.account
        item = PushSubscription.objects.filter(account=account,disabled_at=None,
            generation=account.generation,endpoint_hash=endpoint_hash(endpoint)).first()
        try:
            matched = item and unseal_subscription(item)==(endpoint,*keys)
        except (PushUnavailable,InvalidTag,ValueError,TypeError,UnicodeError):
            matched = False
        return Response({"subscriptionId":str(item.pk) if matched else None})
    if action == "subscribe":
        _check(
            set(data) == {"action", "endpoint", "keys", "label"},
            "Send an endpoint, browser keys and device label.",
        )
        try:
            normalized, _ = endpoint_targets(data.get("endpoint"))
        except EndpointError as exc:
            raise ValidationError({"detail": str(exc)}) from None
        public_key_bytes, auth_bytes = _browser_keys(data.get("keys"))
        label = _clean_label(data.get("label"))
        try:
            load_vapid()
            with transaction.atomic():
                from core.accounts import event, locked

                account = locked(request)
                at = now()
                if not _rate_limit(
                    "notifications.push.write", account, WRITE_LIMIT, WRITE_WINDOW, at
                ):
                    return Response(
                        {
                            "detail": "Too many device changes. Try again in ten minutes."
                        },
                        status=429,
                    )
                digest = endpoint_hash(normalized)
                existing = (
                    PushSubscription.objects.select_for_update()
                    .filter(endpoint_hash=digest, disabled_at__isnull=True)
                    .first()
                )
                if existing is not None:
                    if existing.account_id != account.pk:
                        raise Conflict(
                            "This browser subscription is already registered to another account."
                        )
                    try:
                        old_endpoint, old_public, old_auth = unseal_subscription(
                            existing
                        )
                        same = (
                            old_endpoint == normalized
                            and old_public == public_key_bytes
                            and old_auth == auth_bytes
                        )
                    except PushUnavailable:
                        raise
                    except (InvalidTag, ValueError, KeyError, TypeError, UnicodeError):
                        same = False
                    changed = (
                        not same
                        or existing.label != label
                        or existing.generation != account.generation
                        or existing.failures != 0
                        or existing.failure != ""
                    )
                    existing.label = label
                    existing.last_seen = at
                    existing.failures = 0
                    existing.failure = ""
                    existing.generation = account.generation
                    fields = ["label", "last_seen", "failures", "failure", "generation"]
                    if not same or existing.version < 1:
                        existing.version += 1
                        fields.append("version")
                        seal_subscription_fields(
                            existing, normalized, public_key_bytes, auth_bytes
                        )
                        fields.extend(["endpoint", "p256dh", "auth"])
                    existing.save(update_fields=fields)
                    if changed:
                        _log_subscription(
                            request.user,
                            "push.subscription.updated",
                            existing,
                            "active",
                        )
                    subscription = existing
                    notice = "updated"
                else:
                    active = list(
                        PushSubscription.objects.select_for_update().filter(
                            account=account, disabled_at__isnull=True
                        )
                    )
                    if len(active) >= MAX_DEVICES:
                        raise Conflict("Remove a device before registering another.")
                    subscription = PushSubscription(
                        id=uuid4(),
                        account=account,
                        label=label,
                        endpoint_hash=digest,
                        version=1,
                        generation=account.generation,
                        last_seen=at,
                    )
                    seal_subscription_fields(
                        subscription, normalized, public_key_bytes, auth_bytes
                    )
                    try:
                        with transaction.atomic():
                            subscription.save()
                    except IntegrityError:
                        raise Conflict(
                            "This browser subscription is already registered."
                        ) from None
                    subscription.last_seen = subscription.created
                    PushSubscription.objects.filter(pk=subscription.pk).update(
                        last_seen=subscription.last_seen
                    )
                    _log_subscription(
                        request.user,
                        "push.subscription.created",
                        subscription,
                        "active",
                    )
                    notice = "created"
                event(request.user, account, "notifications.push." + notice)
                payload = subscription_payload(account)
                payload["subscriptionId"] = str(subscription.pk)
                return Response(payload)
        except PushUnavailable as exc:
            return Response({"detail": str(exc)}, status=503)
    if action == "rename":
        _check(
            set(data) == {"action", "id", "label"},
            "Send a device and its new label.",
        )
        label = _clean_label(data.get("label"))
        try:
            key = UUID(str(data.get("id")))
        except (ValueError, TypeError, AttributeError):
            raise ValidationError({"detail": "Select a current device."}) from None
        try:
            with transaction.atomic():
                from core.accounts import event, locked

                account = locked(request)
                at = now()
                if not _rate_limit(
                    "notifications.push.write", account, WRITE_LIMIT, WRITE_WINDOW, at
                ):
                    return Response(
                        {
                            "detail": "Too many device changes. Try again in ten minutes."
                        },
                        status=429,
                    )
                subscription = get_object_or_404(
                    PushSubscription.objects.select_for_update(),
                    pk=key,
                    account=account,
                )
                if subscription.label != label:
                    subscription.label = label
                    subscription.save(update_fields=["label"])
                    _log_subscription(
                        request.user,
                        "push.subscription.renamed",
                        subscription,
                        "active" if subscription.disabled_at is None else "disabled",
                    )
                    event(request.user, account, "notifications.push.renamed")
                payload = subscription_payload(account)
                payload["subscriptionId"] = str(subscription.pk)
                return Response(payload)
        except PushUnavailable as exc:
            return Response({"detail": str(exc)}, status=503)
    if action == "remove":
        _check(set(data) == {"action", "id"}, "Send a device to remove.")
        try:
            key = UUID(str(data.get("id")))
        except (ValueError, TypeError, AttributeError):
            raise ValidationError({"detail": "Select a current device."}) from None
        try:
            with transaction.atomic():
                from core.accounts import event, locked

                account = locked(request)
                at = now()
                if not _rate_limit(
                    "notifications.push.write", account, WRITE_LIMIT, WRITE_WINDOW, at
                ):
                    return Response(
                        {
                            "detail": "Too many device changes. Try again in ten minutes."
                        },
                        status=429,
                    )
                subscription = get_object_or_404(
                    PushSubscription.objects.select_for_update(),
                    pk=key,
                    account=account,
                )
                if subscription.disabled_at is None:
                    subscription.disabled_at = at
                    subscription.failure = ""
                    subscription.save(update_fields=["disabled_at", "failure"])
                    _cancel_subscription_deliveries(subscription)
                    _log_subscription(
                        request.user,
                        "push.subscription.removed",
                        subscription,
                        "removed",
                    )
                    event(request.user, account, "notifications.push.removed")
                payload = subscription_payload(account)
                payload["subscriptionId"] = str(subscription.pk)
                return Response(payload)
        except PushUnavailable as exc:
            return Response({"detail": str(exc)}, status=503)
    if action == "test":
        _check(
            set(data) in ({"action","confirm"},{"action","confirm","intent","target"}),
            "Confirm the test notification.",
        )
        _check(data.get("confirm") is True, "Confirm the test notification.")
        intent = checked_uuid(data["intent"]) if "intent" in data else uuid4()
        target = data.get("target","all")
        selected = None if target=="all" else checked_uuid(target)
        try:
            load_vapid()
            _storage_cipher()
        except PushUnavailable as exc:
            return Response({"detail": str(exc)}, status=503)
        with transaction.atomic():
            from core.accounts import event, locked

            account = locked(request)
            at = now()
            dedupe = "test:" + intent.hex
            prior = Notification.objects.filter(account=account,dedupe_key=dedupe).first()
            if prior:
                if prior.reference != ("single" if selected else "all") or (
                    selected and not prior.deliveries.filter(subscription_id=selected).exists()):
                    raise Conflict("Test selection changed. Confirm a new test.")
                return test_payload(account,prior)
            rows = PushSubscription.objects.select_for_update().filter(
                account=account,disabled_at=None,generation=account.generation)
            subscriptions = list(rows.filter(pk=selected) if selected else rows)
            if not subscriptions:
                raise ValidationError(
                    {
                        "detail": "Register an active device before sending a test notification."
                    }
                )
            if not _rate_limit(
                "notifications.push.test",
                account,
                TEST_PUSH_LIMIT,
                TEST_PUSH_WINDOW,
                at,
            ):
                return Response(
                    {"detail": "Limit test notifications to three per ten minutes."},
                    status=429,
                )
            notification = Notification.objects.create(
                account=account,
                kind="test",
                priority="Standard",
                source_type="test",
                source_id=uuid4(),
                subject="Test notification",
                reference="single" if selected else "all",
                target="",
                dedupe_key=dedupe,
            )
            _log_delivery("notification.created", notification, "created")
            for subscription in subscriptions:
                PushDelivery.objects.get_or_create(
                    notification=notification,
                    subscription=subscription,
                    defaults={
                        "status": "queued",
                        "not_before": at,
                        "next_attempt": at,
                    },
                )
            _log_delivery("push.test.queued", notification, "queued")
            event(request.user, account, "notifications.push.test")
            return test_payload(account,notification)
    raise ValidationError({"detail": "Choose a valid device action."})
