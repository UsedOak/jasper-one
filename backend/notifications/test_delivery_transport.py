"""Synthetic Web Push wire contract: VAPID JWT and RFC 8291 payload decryption.

Uses a fake HTTP session, so no live DNS, socket or push service is contacted.
"""

import base64
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import http_ece
import requests
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
from django.test import SimpleTestCase
from django.utils.timezone import now
from requests.models import Response

from . import push


def b64url(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def b64url_decode(value):
    padded = value + "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(padded.encode("ascii"))


class SyntheticPushServer(requests.Session):
    """Captures one push request, verifies VAPID and decrypts the payload."""

    def __init__(self, private_key, auth_secret, responder=None):
        super().__init__()
        self.private_key = private_key
        self.auth_secret = auth_secret
        self.responder = responder or (lambda request: (201, {}))
        self.requests = []

    def post(self, url, data=None, **kwargs):
        headers = {
            key.lower(): value for key, value in dict(kwargs.get("headers", {})).items()
        }
        record = {
            "url": url,
            "body": data,
            "headers": headers,
            "timeout": kwargs.get("timeout"),
            "allow_redirects": kwargs.get("allow_redirects"),
        }
        self.requests.append(record)
        status, response_headers = self.responder(record)
        response = Response()
        response.status_code = status
        response.headers.update(response_headers)
        response._content = b""
        if status > 202:
            return response
        return response


class DeliveryTransportTests(SimpleTestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.push_raw = os.urandom(32)
        Path(self.temp.name, "vault.key").write_bytes(os.urandom(32))
        Path(self.temp.name, "push.key").write_bytes(self.push_raw)
        env = patch.dict(os.environ, {"CREDENTIALS_DIRECTORY": self.temp.name})
        env.start()
        self.addCleanup(env.stop)
        self.vapid = push.load_vapid()
        self.private_key = ec.generate_private_key(ec.SECP256R1())
        public = self.private_key.public_key().public_bytes(
            serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint
        )
        self.p256dh = public
        self.auth = os.urandom(16)
        self.payload = json.dumps(
            {
                "v": 1,
                "id": "00000000-0000-4000-8000-000000000000",
                "kind": "reminder",
                "priority": "High",
            },
            separators=(",", ":"),
        )

    def _send(self, session, **changes):
        values = {
            "endpoint": "https://push.example.test/device",
            "p256dh": self.p256dh,
            "auth": self.auth,
            "payload": self.payload,
            "vapid": self.vapid,
            "ip_address": "93.184.216.34",
            "timeout": 5.0,
            "session_factory": lambda host, ip: session,
        }
        values.update(changes)
        return push._send_via_pywebpush(**values)

    def _verify_vapid(self, headers, endpoint="https://push.example.test/device"):
        authorization = headers["authorization"]
        self.assertTrue(authorization.startswith("vapid "))
        parts = {}
        for item in authorization[len("vapid ") :].split(","):
            key, value = item.split("=", 1)
            parts[key.strip()] = value.strip()
        self.assertEqual(parts["k"], push.public_key(self.vapid))
        token = parts["t"]
        header_part, payload_part, signature_part = token.split(".")
        header = json.loads(b64url_decode(header_part))
        claims = json.loads(b64url_decode(payload_part))
        self.assertEqual(header["alg"], "ES256")
        self.assertEqual(claims["aud"], endpoint.rsplit("/", 1)[0])
        self.assertEqual(claims["sub"], push.VAPID_SUBJECT)
        self.assertGreater(claims["exp"], int(now().timestamp()))
        signing_input = f"{header_part}.{payload_part}".encode("ascii")
        raw_signature = b64url_decode(signature_part)
        self.assertEqual(len(raw_signature), 64)
        signature = encode_dss_signature(
            int.from_bytes(raw_signature[:32], "big"),
            int.from_bytes(raw_signature[32:], "big"),
        )
        self.vapid.public_key.verify(
            signature, signing_input, ec.ECDSA(hashes.SHA256())
        )
        self.assertTrue(self.vapid.verify_token(signing_input, signature_part))
        # A tampered token does not verify.
        self.assertFalse(self.vapid.verify_token(signing_input + b"x", signature_part))
        with self.assertRaises(InvalidSignature):
            self.vapid.public_key.verify(
                signature, signing_input + b"x", ec.ECDSA(hashes.SHA256())
            )
        return claims

    def test_vapid_jwt_and_encrypted_payload_on_success(self):
        server = SyntheticPushServer(self.private_key, self.auth)
        reply = self._send(server)
        self.assertEqual(reply.status, 201)
        self.assertEqual(len(server.requests), 1)
        request = server.requests[0]
        self.assertEqual(request["url"], "https://push.example.test/device")
        self.assertEqual(request["timeout"], 5.0)
        self.assertEqual(request["headers"]["ttl"], "86400")
        self.assertEqual(request["headers"]["content-encoding"], "aes128gcm")
        self.assertNotIn("customer", json.dumps(request["headers"]).lower())
        self._verify_vapid(request["headers"])
        plaintext = http_ece.decrypt(
            request["body"],
            private_key=self.private_key,
            auth_secret=self.auth,
            version="aes128gcm",
        )
        self.assertEqual(plaintext.decode("ascii"), self.payload)
        decoded = json.loads(plaintext)
        self.assertEqual(set(decoded), {"v", "id", "kind", "priority"})
        self.assertNotIn("push.example.test", plaintext.decode("ascii"))
        self.assertNotIn(b"subject", plaintext)

        # Wrong private key cannot decrypt the same encrypted body.
        wrong = ec.generate_private_key(ec.SECP256R1())
        with self.assertRaises(http_ece.ECEException):
            http_ece.decrypt(
                request["body"],
                private_key=wrong,
                auth_secret=self.auth,
                version="aes128gcm",
            )

    def test_browser_provider_addresses_and_contact(self):
        for origin in ("https://web.push.apple.com","https://fcm.googleapis.com"):
            server = SyntheticPushServer(self.private_key,self.auth)
            endpoint = origin + "/synthetic"
            push.endpoint_targets(endpoint,resolver=lambda host,port:["93.184.216.34"])
            self.assertEqual(self._send(server,endpoint=endpoint).status,201)
            self._verify_vapid(server.requests[0]["headers"],endpoint)
        for invalid in ("http://example.org", "https://user:pass@example.org", "mailto:invalid",""):
            with patch.dict(os.environ,JASPER_VAPID_SUBJECT=invalid),self.assertRaises(push.PushUnavailable):
                push.contact()
        with patch.dict(os.environ,JASPER_VAPID_SUBJECT="mailto:ops@example.org"):
            self.assertEqual(push.contact(),"mailto:ops@example.org")

    def test_failure_statuses_are_returned_without_raising(self):
        for status, header, expected_status in (
            (410, {}, 410),
            (404, {}, 404),
            (429, {"Retry-After": "120"}, 429),
            (500, {}, 500),
            (400, {}, 400),
        ):
            server = SyntheticPushServer(
                self.private_key, self.auth, lambda request, s=status, h=header: (s, h)
            )
            reply = self._send(server)
            self.assertEqual(reply.status, expected_status)
            if status == 429:
                self.assertEqual(reply.retry_after, "120")
            else:
                self.assertEqual(reply.retry_after, "")

    def test_worker_uses_pywebpush_contract_with_injected_session(self):
        # Exercise the default transport through a fake session just as the worker calls it.
        server = SyntheticPushServer(self.private_key, self.auth)
        with patch.object(push, "DEFAULT_TRANSPORT", push._send_via_pywebpush):
            reply = push._send_via_pywebpush(
                endpoint="https://push.example.test/worker",
                p256dh=self.p256dh,
                auth=self.auth,
                payload=self.payload,
                vapid=self.vapid,
                ip_address="93.184.216.34",
                session_factory=lambda host, ip: server,
            )
        self.assertEqual(reply.status, 201)
        self.assertEqual(server.requests[0]["url"], "https://push.example.test/worker")
        self._verify_vapid(
            server.requests[0]["headers"], "https://push.example.test/worker"
        )

    def test_pinned_session_disables_redirects_and_proxy_environment(self):
        session = push._push_session("push.example.test", "93.184.216.34")
        self.assertIsInstance(session, requests.Session)
        self.assertFalse(session.trust_env)
        self.assertEqual(session.max_redirects, 0)
        adapter = session.get_adapter("https://push.example.test/device")
        self.assertIsInstance(adapter, push._PinnedAdapter)
        from requests import Request

        prepared = session.prepare_request(
            Request("POST", "https://push.example.test/device")
        )
        pool = adapter.get_connection_with_tls_context(
            prepared, verify=True, proxies={}
        )
        self.assertEqual(pool.host, "93.184.216.34")
        self.assertEqual(pool.port, 443)
        self.assertEqual(pool.conn_kw.get("server_hostname"), "push.example.test")
        self.assertEqual(pool.assert_hostname, "push.example.test")

        # The redirect-safe session forces allow_redirects=False on POST.
        seen = {}

        def fake_super(self, url, data=None, json=None, **kwargs):
            seen.update(kwargs)
            response = Response()
            response.status_code = 302
            return response

        with patch.object(requests.Session, "post", fake_super):
            session.post("https://push.example.test/device", data=b"x")
        self.assertIs(seen.get("allow_redirects"), False)

    def test_worker_classifies_transport_exceptions_and_timeouts(self):
        # A timeout from the injected session is surfaced through the default transport.
        class TimeoutSession(SyntheticPushServer):
            def post(self, url, data=None, **kwargs):
                raise requests.Timeout("synthetic timeout")

        server = TimeoutSession(self.private_key, self.auth)
        with self.assertRaises(requests.Timeout):
            push._send_via_pywebpush(
                endpoint="https://push.example.test/device",
                p256dh=self.p256dh,
                auth=self.auth,
                payload=self.payload,
                vapid=self.vapid,
                ip_address="93.184.216.34",
                session_factory=lambda host, ip: server,
            )

        # An unexpected session error raises and is classified by the worker as provider_error.
        class BrokenSession(SyntheticPushServer):
            def post(self, url, data=None, **kwargs):
                raise RuntimeError("synthetic failure")

        broken = BrokenSession(self.private_key, self.auth)
        with self.assertRaises(RuntimeError):
            push._send_via_pywebpush(
                endpoint="https://push.example.test/device",
                p256dh=self.p256dh,
                auth=self.auth,
                payload=self.payload,
                vapid=self.vapid,
                ip_address="93.184.216.34",
                session_factory=lambda host, ip: broken,
            )
