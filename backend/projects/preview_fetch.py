"""Anonymous network broker. The renderer has no network interface or resolver."""
import base64
import http.client
import json
import socket
import ssl
import sys
from urllib.parse import urljoin, urlsplit

from projects.checks_https import domain, resolve

LIMIT = 1024 * 1024


def destination(url, excluded=()):
    if len(url) > 4096 or not url.isascii() or "\\" in url or any(ord(c) < 33 or ord(c)==127 for c in url):
        raise ValueError
    parts = urlsplit(url)
    host = domain(parts.hostname)
    if (parts.scheme != "https" or parts.netloc.lower() not in (host, host + ":443")
            or host in excluded or host.endswith(".test")):
        raise ValueError
    address = resolve(host)
    if address == "168.63.129.16":  # Azure infrastructure virtual address
        raise ValueError
    return host, address, (parts.path or "/") + ("?" + parts.query if parts.query else "")


class Broker:
    def __init__(self, excluded=()):
        self.excluded = excluded
        self.context = ssl.create_default_context()
        self.remaining = 18 * LIMIT
        self.requests = 96

    def fetch(self, url, homepage=False):
        for _ in range(6):
            self.requests -= 1
            if self.requests < 0 or self.remaining <= 0:
                raise ValueError
            host, address, path = destination(url, self.excluded)
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as raw:
                raw.settimeout(4)
                raw.connect((address, 443))
                with self.context.wrap_socket(raw, server_hostname=host) as tls:
                    tls.sendall((f"GET {path} HTTP/1.1\r\nHost: {host}\r\n"
                                 "User-Agent: JasperOne-Preview/1.5\r\nAccept: */*\r\n"
                                 "Accept-Encoding: identity\r\nConnection: close\r\n\r\n").encode("ascii"))
                    with http.client.HTTPResponse(tls) as response:
                        response.begin()
                        if response.status in (301, 302, 303, 307, 308):
                            url = urljoin(url, response.headers["Location"])
                            continue
                        if (response.status != 200 or response.headers.get("Content-Encoding","identity") != "identity"
                                or response.headers.get("cf-mitigated") or response.headers.get("WWW-Authenticate")
                                or homepage and response.headers.get_content_type() != "text/html"):
                            raise ValueError
                        size = min(4 * LIMIT, self.remaining)
                        body = response.read(size + 1)
                        self.remaining -= len(body)
                        if not body or len(body) > size or response.length:
                            raise ValueError
                        headers = {k:response.headers[k] for k in (
                            "content-type","access-control-allow-origin","content-security-policy",
                            "x-content-type-options","cross-origin-resource-policy"
                        ) if k in response.headers}
                        return dict(url=url, headers=headers, data=base64.b64encode(body).decode())
        raise ValueError


def capture(host, excluded):
    broker = Broker(excluded)
    reply = broker.fetch("https://" + domain(host) + "/", homepage=True)
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(30)
        sock.connect("/run/jasper-preview.sock")
        with sock.makefile("rb") as stream:
            for _ in range(100):
                sock.sendall(json.dumps(reply).encode() + b"\n")
                message = json.loads(stream.readline(1500000))
                if "image" in message:
                    return base64.b64decode(message["image"], validate=True)
                try:
                    reply = broker.fetch(message["get"])
                except Exception:
                    reply = None
    raise ValueError


if __name__ == "__main__":
    sys.stdout.buffer.write(capture(sys.argv[1], json.load(sys.stdin)))
