"""Explicit Administrator actions. Fixed HTTPS destinations, no redirects or logging."""

import base64
import hashlib
import json
import secrets
import time
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlencode

from django.views.decorators.debug import sensitive_variables

from .provider_contracts import GMAIL_READ_SCOPE, identifier

REDIRECT = "https://one.jasperitfl.com/oauth/google"
HOSTS = {"inkvoice": "billing.jasperitfl.com", "docuseal": "sign.jasperitfl.com"}
GMAIL = "gmail.googleapis.com"
TOKEN = "oauth2.googleapis.com"


class Unavailable(Exception):
    """Only fixed, operator-safe messages may be exposed."""


@sensitive_variables()
def exchange(host, path, headers=None, form=None):
    if host not in (*HOSTS.values(), GMAIL, TOKEN):
        raise Unavailable("Destination unavailable.")
    conn = HTTPSConnection(host, timeout=6)
    try:
        body = urlencode(form) if form else None
        conn.request(
            "POST" if body else "GET",
            path,
            body,
            {
                "Accept": "application/json",
                **(headers or {}),
                **(
                    {"Content-Type": "application/x-www-form-urlencoded"}
                    if body
                    else {}
                ),
            },
        )
        response = conn.getresponse()
        if response.status in (400, 401, 403):
            raise Unavailable(
                "Access denied. Check credentials, permissions and provider access rules."
            )
        if response.status == 429:
            raise Unavailable("Provider rate limit reached. Try again later.")
        if response.status == 404:
            raise Unavailable(
                "Endpoint unavailable. Check the provider version or mailbox history window."
            )
        if (
            response.status != 200
            or response.headers.get_content_type() != "application/json"
        ):
            raise Unavailable(
                "Expected a direct JSON response. Check the site and access gateway."
            )
        data = response.read(262145)
        if len(data) > 262144:
            raise Unavailable("Provider response exceeds the development limit.")
        payload = json.loads(data)
        if not isinstance(payload, dict):
            raise TypeError
        return payload
    except (HTTPException, OSError, ValueError, TypeError, RecursionError):
        raise Unavailable(
            "Could not verify the response. Check HTTPS, provider availability and API version."
        ) from None
    finally:
        conn.close()


@sensitive_variables()
def probe(provider, values):
    host = HOSTS[provider]
    if values["base"].rstrip("/") != "https://" + host:
        raise Unavailable("Replace the profile using the approved HTTPS site.")
    if provider == "inkvoice":
        payload = exchange(
            host, "/api/v1/auth/me", {"Authorization": "Bearer " + values["secret"]}
        )
        user = payload.get("data") if payload.get("success") is True else None
    else:
        user = exchange(host, "/api/user", {"X-Auth-Token": values["secret"]})
    if (
        not isinstance(user, dict)
        or not user.get("id")
        or not isinstance(user.get("email"), str)
        or "@" not in user["email"]
    ):
        raise Unavailable(
            "The provider returned an unfamiliar account response. Check the API version."
        )


def begin(payload, session):
    verifier = secrets.token_urlsafe(48)
    state = secrets.token_urlsafe(32)
    payload["pending"] = {
        "state": state,
        "verifier": verifier,
        "session": session,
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
            "redirect_uri": REDIRECT,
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
            "redirect_uri": REDIRECT,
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
    payload["refresh"] = refresh
    return headers, cursor


def additions(headers, start):
    from .provider_contracts import gmail_additions

    pages = []
    params = {"startHistoryId": start, "maxResults": 25}
    for _ in range(4):
        page = exchange(
            GMAIL, "/gmail/v1/users/me/history?" + urlencode(params), headers
        )
        pages.append(page)
        if "nextPageToken" not in page:
            break
        params["pageToken"] = page["nextPageToken"]
    batch = gmail_additions(pages, start)
    if len(batch.message_ids) > 10:
        raise Unavailable(
            "Too many additions for a development check. Checkpoint retained."
        )
    messages = {}
    for mid in batch.message_ids:
        messages[mid] = exchange(
            GMAIL,
            "/gmail/v1/users/me/messages/" + identifier(mid) + "?format=raw",
            headers,
        )
    return pages, messages


def callback(request):
    from django.http import HttpResponse

    response = HttpResponse(
        '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="referrer" content="no-referrer"><title>Google consent</title><p>Returning to Jasper One…</p><script src="/google-return.js"></script></html>'
    )
    response["Referrer-Policy"] = "no-referrer"
    return response
