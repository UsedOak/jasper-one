"""Use a checked address for the connection and the approved DNS name for TLS."""
from http.client import HTTPSConnection
import ipaddress
import socket


def permitted(address):
    ip = ipaddress.ip_address(address)
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    # Allow self-hosted sites behind a private, certificate-valid reverse proxy.
    return not ip.is_multicast and (ip.is_global or any(
        ip in block for block in PRIVATE_LAN
    ))


PRIVATE_LAN = tuple(ipaddress.ip_network(net) for net in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "fd00::/8",
))


def dial(address, timeout, source_address=None):
    host, port = address
    answers = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    if not answers or not all(permitted(item[4][0]) for item in answers):
        raise OSError("Provider address unavailable.")
    for family, kind, proto, _, target in answers:
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect(target)
            return sock
        except OSError:
            sock.close()
    raise OSError("Provider connection unavailable.")


class ProviderHTTPS(HTTPSConnection):
    def __init__(self, host, timeout):
        super().__init__(host, timeout=timeout)
        self._create_connection = dial
