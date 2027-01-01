"""Explicit Administrator actions. Fixed HTTPS destinations, no redirects or logging."""

import base64
import hashlib
import json
import secrets
import ssl
import time
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

from django.views.decorators.debug import sensitive_variables

from .provider_contracts import GMAIL_READ_SCOPE, identifier

from . import endpoints
from .hosts import PROVIDERS
from .provider_https import ProviderHTTPS
GMAIL = "gmail.googleapis.com"
TOKEN = "oauth2.googleapis.com"


class Unavailable(Exception):
    """Only fixed, operator-safe messages may be exposed."""


class RetryLater(Unavailable):
    """Transient transport failure."""

    def __init__(self, message, retry_after=0):
        super().__init__(message)
        self.retry_after = retry_after


def read_retry_delay(provider, failures, retry_after):
    """Delay in seconds for scheduled reads only. None means operator review."""
    if retry_after is None or retry_after < 0:
        return None
    if provider != "inkvoice":
        return max(120, retry_after) if failures < 2 else None
    # Bound the exponent as well as the delay during extended outages.
    delay = min(3600, 120 * 2 ** min(failures - 1, 5))
    return max(delay, retry_after)


class Missing(Unavailable):
    """An expired cursor or unavailable message."""


class CustomerDenied(Unavailable):
    """Inkvoice rejected the request before authorizing a customer write."""


class Oversize(Unavailable):
    """Response exceeds the protected development limit."""


def destination(provider, values=None):
    host = endpoints.approved(endpoints.configured(), provider)
    if not host or (values is not None and not endpoints.matches(values, "https://" + host)):
        raise Unavailable("Configure the matching provider address in Admin → Network access.")
    return host


@sensitive_variables()
def exchange(host, path, headers=None, form=None, *, customer=None):
    google_host = host in (GMAIL, TOKEN)
    if not google_host:
        sites = endpoints.configured()
        if not host or host not in [endpoints.approved(sites, key) for key in PROVIDERS]:
            raise Unavailable("Destination unavailable.")
    conn = (HTTPSConnection if google_host else ProviderHTTPS)(host, timeout=6)
    try:
        body = urlencode(form) if form else None
        method = "POST" if body else "GET"
        if customer is not None:
            import re

            if (
                host != destination("inkvoice")
                or not re.fullmatch(r"/api/v1/customers(?:/[a-f0-9]{32})?", path)
                or form
            ):
                raise Unavailable("Invalid billing destination.")
            method = "POST" if path.endswith("/customers") else "PUT"
            body = json.dumps(customer).encode()
        conn.request(
            method,
            path,
            body,
            {
                "Accept": "application/json",
                **(headers or {}),
                **(
                    {
                        "Content-Type": "application/json"
                        if customer is not None
                        else "application/x-www-form-urlencoded"
                    }
                    if body
                    else {}
                ),
            },
        )
        response = conn.getresponse()
        if customer is not None and response.status in (401, 403):
            raise CustomerDenied(
                "Check Inkvoice customer create and update permissions, then recheck."
            )
        if response.status in (400, 401, 403):
            raise Unavailable(
                "Access denied. Check credentials, permissions and provider access rules."
            )
        if response.status == 429 or response.status >= 500:
            wait = response.getheader("Retry-After", "")
            seconds = 0
            if wait:
                try:
                    from email.utils import parsedate_to_datetime

                    seconds = (
                        int(wait)
                        if wait.isdigit()
                        else int(parsedate_to_datetime(wait).timestamp() - time.time())
                        + 1
                    )
                    if seconds > 86400:
                        raise ValueError
                except (ValueError, TypeError, OverflowError):
                    raise Unavailable(
                        "Check the provider retry window before resuming."
                    ) from None
            raise RetryLater(
                "Provider rate limit reached."
                if response.status == 429
                else "Provider temporarily unavailable.",
                max(0, seconds),
            )
        if response.status == 404:
            raise Missing(
                "Provider returned 404. Check the account and API route."
                if not google_host
                else "Endpoint unavailable. Check the provider version or mailbox history window."
            )
        if (
            response.status
            != (201 if customer is not None and method == "POST" else 200)
            or response.headers.get_content_type() != "application/json"
        ):
            raise Unavailable(
                "Expected a direct JSON response. Check the site and access gateway."
            )
        limit = 1500000 if host == GMAIL and path.endswith("?format=raw") else 262144
        data = response.read(limit + 1)
        if len(data) > limit:
            raise Oversize("Provider response exceeds the development limit.")
        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise TypeError
        return payload
    except ssl.SSLCertVerificationError:
        raise Unavailable("Provider certificate verification failed.") from None
    except (HTTPException, OSError):
        raise RetryLater("Provider connection failed.") from None
    except (ValueError, TypeError, RecursionError):
        raise Unavailable(
            "Could not verify the response. Check HTTPS, provider availability and API version."
        ) from None
    finally:
        conn.close()


@sensitive_variables()
def probe(provider, values):
    host = destination(provider, values)
    if provider == "inkvoice":
        payload = exchange(
            host, "/api/v1/auth/me", {"Authorization": "Bearer " + values["secret"]}
        )
        user = payload.get("data") if payload.get("success") is True else None
    else:
        user = exchange(host, "/api/user", {"X-Auth-Token": values["secret"]})
    if (
        not isinstance(user, dict)
        or type(user.get("id")) not in (str, int)
        or not user.get("id")
        or not isinstance(user.get("email"), str)
        or "@" not in user["email"]
    ):
        raise Unavailable(
            "The provider returned an unfamiliar account response. Check the API version."
        )

    return str(user["id"])


def begin(payload, session, callback_uri):
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(32)
    payload["pending"] = {
        "state": state,
        "verifier": verifier,
        "session": session,
        "redirect_uri": callback_uri,
        "until": time.time() + 600,
    }
    return authorization_url(payload["pending"], payload["settings"]["client"])


def authorization_url(pending, client):
    verifier = pending["verifier"]
    state = pending["state"]
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        .decode()
        .rstrip("=")
    )
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(
        {
            "client_id": client,
            "redirect_uri": pending["redirect_uri"],
            "response_type": "code",
            "scope": GMAIL_READ_SCOPE,
            "access_type": "offline",
            "prompt": "consent select_account",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )


@sensitive_variables()
def google(payload, code=None):
    values = payload["settings"]
    grant = (
        {
            "code": code,
            "code_verifier": payload["pending"]["verifier"],
            "redirect_uri": payload["pending"]["redirect_uri"],
            "grant_type": "authorization_code",
        }
        if code
        else {"grant_type": "refresh_token", "refresh_token": payload["refresh"]}
    )
    tokens = exchange(
        TOKEN,
        "/token",
        form={
            "client_id": values["client"],
            "client_secret": values["secret"],
            **grant,
        },
    )
    token = tokens.get("access_token")
    refresh = tokens.get("refresh_token", None if code else payload.get("refresh"))
    if not all(
        isinstance(t, str) and t and t.isascii() and t.isprintable() and " " not in t
        for t in (token, refresh)
    ):
        raise Unavailable(
            "Offline consent missing. Reconnect and grant read-only access."
        )
    if tokens.get("scope", None if code else GMAIL_READ_SCOPE) != GMAIL_READ_SCOPE:
        raise Unavailable(
            "Use a dedicated Google client with only the Gmail read-only scope."
        )
    headers, cursor = confirm_mailbox(values, token)
    payload["refresh"] = refresh
    ttl = tokens.get("expires_in")
    payload.pop("access", None)
    if type(ttl) is int and ttl > 120:
        payload["access"] = {"token": token, "until": time.time() + min(ttl, 3600) - 90}
    return headers, cursor


@sensitive_variables()
def scheduled_google(payload):
    access = payload.get("access")
    if access and access["until"] > time.time():
        return confirm_mailbox(payload["settings"], access["token"])
    return google(payload)


@sensitive_variables()
def confirm_mailbox(values, token):
    headers = {"Authorization": "Bearer " + token}
    info = exchange(GMAIL, "/gmail/v1/users/me/profile", headers)
    if str(info.get("emailAddress", "")).casefold() != values["mailbox"].casefold():
        raise Unavailable(
            "The selected Google account differs from the configured mailbox."
        )
    cursor = info.get("historyId")
    if (
        not isinstance(cursor, str)
        or not cursor.isascii()
        or not cursor.isdigit()
        or len(cursor) > 256
    ):
        raise Unavailable("Google did not return a mailbox checkpoint.")
    return headers, cursor


def additions(headers, start):
    """Bound one run at whole Gmail history records, never at a page high-water mark."""
    from .provider_contracts import (
        MAIL_LIMIT,
        ReviewRequired,
        gmail_additions,
        gmail_fixture_bytes,
    )

    page = exchange(
        GMAIL,
        "/gmail/v1/users/me/history?"
        + urlencode({"startHistoryId": start, "maxResults": 10}),
        headers,
    )
    events = page.get("history", [])
    more = page.get("nextPageToken")
    if "nextPageToken" in page and (not isinstance(more, str) or not more):
        raise ReviewRequired("Invalid Gmail page token.")
    complete = {k: v for k, v in page.items() if k != "nextPageToken"}
    batch = gmail_additions([complete], start)
    # A partial page can be resumed from a genuine history ID. Keep equal IDs together.
    if more or len(batch.message_ids) > 10:
        for cut in range(len(events), 0, -1):
            last = events[cut - 1]["id"]
            if cut < len(events) and events[cut]["id"] == last:
                continue
            candidate = {"historyId": last, "history": events[:cut]}
            batch = gmail_additions([candidate], start)
            if len(batch.message_ids) <= 10 and int(last) > int(start):
                complete = candidate
                break
        else:
            raise ReviewRequired(
                "History record exceeds the batch limit. Checkpoint retained."
            )
    messages = {}
    deadline = time.monotonic() + 22
    for mid in batch.message_ids:
        if time.monotonic() > deadline:
            raise RetryLater("Mailbox request timed out. Checkpoint retained.")
        try:
            path = "/gmail/v1/users/me/messages/" + identifier(mid)
            meta = exchange(
                GMAIL,
                path + "?format=full&fields=id,threadId,labelIds,sizeEstimate",
                headers,
            )
            if (
                meta.get("id") != mid
                or type(meta.get("sizeEstimate")) is not int
                or meta["sizeEstimate"] < 0
            ):
                raise ReviewRequired("Invalid message metadata.")
            if meta["sizeEstimate"] > MAIL_LIMIT:
                raise Oversize
            message = exchange(GMAIL, path + "?format=raw", headers)
            raw = gmail_fixture_bytes(message, mid, MAIL_LIMIT)
            if (
                identifier(message.get("threadId")) != identifier(meta.get("threadId"))
                or not isinstance(message.get("labelIds", []), list)
                or any(
                    not isinstance(label, str) for label in message.get("labelIds", [])
                )
                or not raw
                or b"\n" not in raw[:65536]
            ):
                raise ReviewRequired("Invalid mail envelope.")
            messages[mid] = message
        except Missing:
            messages[mid] = MailException("Message unavailable")
        except Oversize:
            messages[mid] = MailException("Message exceeds protected storage limit")
        except ReviewRequired:
            messages[mid] = MailException("Malformed message")
    return [complete], messages


class MailException:
    def __init__(self, reason):
        self.reason = reason


def callback(request):
    from django.http import HttpResponse

    response = HttpResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="referrer" content="no-referrer"><title>Google consent</title><p>Returning to Jasper One…</p><script src="/google-return.js"></script></html>'
    )
    response["Referrer-Policy"] = "no-referrer"
    return response


@sensitive_variables()
def targeted_read(provider, values, kind, key):
    """Single fixed-origin GET. Response is untrusted until an edition-specific decoder exists."""
    import re

    from .provider_contracts import ReviewRequired

    host = destination(provider, values)
    if (
        provider == "inkvoice"
        and kind in ("quote", "invoice", "payments")
        and isinstance(key, str)
        and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", key)
    ):
        return exchange(
            host,
            f"/api/v1/invoices/{key}/payments"
            if kind == "payments"
            else f"/api/v1/{kind}s/{key}",
            {"Authorization": "Bearer " + values["secret"]},
        )
    if (
        provider == "docuseal"
        and kind == "submission"
        and isinstance(key, str)
        and re.fullmatch(r"[1-9][0-9]{0,18}", key)
    ):
        return exchange(
            host,
            "/api/submissions/" + key,
            {"X-Auth-Token": values["secret"]},
        )
    raise ReviewRequired("Unsupported resource or invalid provider reference.")
