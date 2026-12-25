"""Credential vault envelope encryption through the preserved server vault key.

The envelope is versioned and authenticated. The envelope version and key version
are stored separately from the plaintext metadata so future explicit rotation can
be added without trusting stored metadata.
"""

import json
import os
from pathlib import Path

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ENVELOPE_VERSION = b"v1"
KEY_VERSION = 1
PAYLOAD_LIMIT = 32768


class VaultKeyUnavailable(Exception):
    """The vault key is missing, invalid or of an unsupported version."""


class VaultIntegrityError(Exception):
    """The ciphertext, envelope or context did not verify."""


def _key():
    directory = os.environ.get("CREDENTIALS_DIRECTORY")
    if not directory:
        raise VaultKeyUnavailable("Credential vault key is unavailable.")
    try:
        key = (Path(directory) / "vault.key").read_bytes()
    except OSError:
        raise VaultKeyUnavailable("Credential vault key is unavailable.") from None
    if len(key) != 32:
        raise VaultKeyUnavailable("Credential vault key is unavailable.")
    return key


def _context(entry_id, version, key_version):
    # Customer ownership is enforced by the API and merge transfer; binding the
    # entry identity and version keeps merged rows valid without re-encryption.
    return f"jo1:credential:{entry_id}:{version}:{key_version}".encode()


def seal(entry_id, version, key_version, payload):
    if key_version != KEY_VERSION:
        raise VaultKeyUnavailable("Credential vault key version is unavailable.")
    try:
        raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    except (TypeError, ValueError):
        raise ValueError("Credential fields could not be encoded.") from None
    if len(raw) > PAYLOAD_LIMIT:
        raise ValueError("Credential fields are too large.")
    nonce = os.urandom(12)
    body = AESGCM(_key()).encrypt(nonce, raw, _context(entry_id, version, key_version))
    return ENVELOPE_VERSION + nonce + body


def unseal(entry):
    if entry.key_version != KEY_VERSION:
        raise VaultKeyUnavailable("Credential vault key version is unavailable.")
    data = bytes(entry.sealed)
    if len(data) < 2 + 12 + 16 or data[:2] != ENVELOPE_VERSION:
        raise VaultIntegrityError("Credential vault envelope is invalid.")
    try:
        clear = AESGCM(_key()).decrypt(
            data[2:14],
            data[14:],
            _context(entry.pk, entry.version, entry.key_version),
        )
        payload = json.loads(clear)
    except (InvalidTag, ValueError, UnicodeError):
        raise VaultIntegrityError("Credential vault integrity check failed.") from None
    if not isinstance(payload, dict):
        raise VaultIntegrityError("Credential vault payload is invalid.")
    return payload
