"""Single operator-requested HEAD to a pinned public IPv4 address. No proxy or redirects."""

import ipaddress
import re
import socket
import ssl
import subprocess
import time
from django.utils.timezone import now
from rest_framework.exceptions import ValidationError

LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"


def domain(value):
    if not isinstance(value, str) or not value.isascii() or len(value) > 253:
        raise ValidationError("Enter an ASCII domain of at most 253 characters.")
    host = value.lower()
    reserved_preview = host.endswith(".example.test")
    if not re.fullmatch(rf"(?:{LABEL}\.)+[a-z]{{2,63}}", host) or (
        not reserved_preview
        and host.split(".")[-1]
        in (
        "local",
        "localhost",
        "test",
        "internal",
        "invalid",
        "example",
        "lan",
        "home",
        "arpa",
        "onion",
        )
    ):
        raise ValidationError("Enter a public domain without a scheme, path or port.")
    return host


def resolve(host):
    # Absolute DNS name avoids resolver search domains. Reject mixed answers.
    answers = subprocess.run(
        ["/usr/bin/getent", "ahostsv4", host + "."],
        capture_output=True,
        text=True,
        timeout=3,
        check=True,
    )
    addresses = [
        ipaddress.IPv4Address(line.split()[0])
        for line in answers.stdout.splitlines()
        if line.strip()
    ]
    if not addresses or any(
        not a.is_global or a.is_multicast or a.is_reserved for a in addresses
    ):
        raise ValueError("Blocked address")
    return str(addresses[0])


def test_site(host):
    host = domain(host)
    start = time.monotonic()
    result = dict(tested=now().isoformat(), domain=host)
    try:
        address = resolve(host)
        context = ssl.create_default_context()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
            raw.settimeout(4)
            raw.connect((address, 443))
            with context.wrap_socket(raw, server_hostname=host) as conn:
                result.update(
                    tls=conn.version(), expires=conn.getpeercert()["notAfter"]
                )
                conn.sendall(
                    f"HEAD / HTTP/1.1\r\nHost: {host}\r\nConnection: close\r\n\r\n".encode(
                        "ascii"
                    )
                )
                line = b""
                while b"\n" not in line and len(line) < 1024:
                    remaining = 10 - (time.monotonic() - start)
                    if remaining <= 0:
                        raise TimeoutError()
                    conn.settimeout(min(remaining, 4))
                    chunk = conn.recv(1024)
                    if not chunk:
                        break
                    line += chunk
                match = re.match(rb"HTTP/1\.[01] ([1-5][0-9]{2})(?: |\r?\n)", line)
                if not match:
                    raise ConnectionError()
                result["status"] = int(match[1])
    except ssl.SSLCertVerificationError:
        result["error"] = "Certificate verification failed"
    except ssl.SSLError:
        result["error"] = "TLS validation or handshake failed"
    except (TimeoutError, subprocess.TimeoutExpired):
        result["error"] = "Timed out"
    except (ValueError, subprocess.CalledProcessError):
        result["error"] = "DNS unavailable or address blocked"
    except OSError:
        result["error"] = "Connection failed or invalid response"
    result["ms"] = round((time.monotonic() - start) * 1000)
    return result


def category(result):
    code = result.get("status")
    if not code:
        return {"Certificate verification failed": "certificate",
                "TLS validation or handshake failed": "tls",
                "Timed out": "timeout"}.get(result.get("error"), "unavailable")
    if 200 <= code < 300:
        return "responding"
    if code in (301, 302, 303, 307, 308):
        return "redirect"
    if code in (401, 403):
        return "restricted"
    if code in (404, 410):
        return "missing"
    if code in (405, 501):
        return "unsupported"
    if code == 429:
        return "limited"
    return "server" if code >= 500 else "response"
