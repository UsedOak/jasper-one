"""Flat private object store. Call publish and reconcile under the metadata lock."""
import hashlib
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import uuid
from contextlib import contextmanager

from django.conf import settings
from django.db import connection
from rest_framework.exceptions import ValidationError

from .models import Blob

LIMIT = 64 << 20
KINDS = {"jpg": "JPEG", "jpeg": "JPEG", "png": "PNG", "gif": "GIF", "webp": "WEBP",
         "pdf": "PDF", "txt": "TXT", "csv": "CSV"}


def lock():
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(7102, 1)")


def sha(data):
    return hashlib.sha256(data).hexdigest()


def render(data, kind, page=1, edge=360):
    try:
        result = subprocess.run(
            [sys.executable, "-IB", str(Path(__file__).with_name("render.py")),
             kind, str(page - 1), str(edge)], input=data, cwd="/", env={},
            timeout=12, check=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    except subprocess.SubprocessError:
        raise ValidationError("Cannot render this file. Check format, encryption and dimensions.")
    if not result.stdout[1:].startswith(b"\xff\xd8"):
        raise ValidationError("Invalid preview.")
    return result.stdout[0], result.stdout[1:]


def kind_of(name):
    return KINDS.get(name.rpartition(".")[2].lower())


def inspect(upload, name):
    kind = kind_of(name)
    if not kind or not 0 < upload.size <= LIMIT:
        raise ValidationError("Choose a nonempty image, PDF, TXT or CSV up to 64 MiB.")
    data = upload.read(LIMIT + 1)
    if len(data) != upload.size:
        raise ValidationError("Incomplete file.")
    if kind in ("TXT", "CSV"):
        try:
            text = data.decode("utf-8")
        except UnicodeError:
            raise ValidationError("Use UTF-8 text.")
        if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]|<\s*(?:script|html|svg)\b", text, re.I):
            raise ValidationError("Unsupported text content.")
        pages, thumb = 0, b""
    else:
        if kind == "PDF" and not data.startswith(b"%PDF-"):
            raise ValidationError("Invalid PDF.")
        pages, thumb = render(data, kind)
    return data, thumb, kind, pages


@contextmanager
def root():
    path = Path(settings.JASPER_STORAGE)
    if not path.is_absolute() or ".." in path.parts:
        raise OSError()
    flags = os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        if info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise OSError()
        yield fd
    finally:
        os.close(fd)


def read_at(fd, key, digest):
    with os.fdopen(os.open(key, os.O_NOFOLLOW | os.O_RDONLY | os.O_NONBLOCK, dir_fd=fd), "rb") as f:
        info = os.fstat(f.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > LIMIT:
            raise OSError()
        data = f.read(LIMIT + 1)
        if sha(data) != digest:
            raise OSError()
        return data


def read(blob, thumb=False):
    if not re.fullmatch("[a-f0-9]{64}", blob.digest):
        raise OSError()
    with root() as fd:
        return read_at(fd, blob.digest + (".thumb" if thumb else ""),
                       blob.thumb if thumb else blob.digest)


def publish(data, thumb, kind, pages):
    key = sha(data)
    blob, created = Blob.objects.get_or_create(digest=key, defaults={
        "kind": kind, "size": len(data), "pages": pages, "thumb": sha(thumb) if thumb else ""})
    if blob.kind != kind:
        raise ValidationError("This content was stored with a different file type.")
    with root() as fd:
        for name, content, checksum in [(key, data, key), (key + ".thumb", thumb, blob.thumb)]:
            if not content:
                continue
            try:
                read_at(fd, name, checksum)
                continue
            except FileNotFoundError:
                if not created:
                    raise
            temp = ".part-" + uuid.uuid4().hex
            with os.fdopen(os.open(temp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600, dir_fd=fd), "wb") as f:
                try:
                    f.write(content)
                    f.flush()
                    os.fsync(f.fileno())
                    os.rename(temp, name, src_dir_fd=fd, dst_dir_fd=fd)
                except OSError:
                    os.unlink(temp, dir_fd=fd)
                    raise
        os.fsync(fd)
    return blob


def _entries(fd):
    """Only the private branding directory may accompany flat file objects."""
    for key in os.listdir(fd):
        if key != "branding":
            yield fd, key, ""
            continue
        child = os.open(key, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=fd)
        try:
            info = os.fstat(child)
            if info.st_uid != os.geteuid() or info.st_mode & 0o077:
                raise OSError()
            for name in os.listdir(child):
                yield child, name, "branding/"
        finally:
            os.close(child)


def usage(clean=False, verify=False, *, inspect_until=None):
    from time import monotonic
    checked = corrupt = orphan_count = 0
    expected = {}
    for blob in Blob.objects.all():
        expected[blob.digest] = blob.digest
        if blob.thumb:
            expected[blob.digest + ".thumb"] = blob.thumb
    from configuration.models import BrandLogo
    for digest, mime in BrandLogo.objects.values_list("digest", "content_type").distinct():
        suffix = ".png" if mime == "image/png" else ".jpg"
        expected["branding/" + digest + suffix] = digest
    result = dict(disk=0, thumbnails=0, orphan=0, branding_bytes=0, objects=Blob.objects.count())
    with root() as fd:
        for parent, name, prefix in _entries(fd):
            key = prefix + name
            if inspect_until and monotonic() >= inspect_until:
                raise TimeoutError()
            info = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise OSError()
            untracked = key not in expected
            if untracked:
                orphan_count += 1
                if clean and not prefix and re.fullmatch(r"\.part-[a-f0-9]{32}|[a-f0-9]{64}(\.thumb)?", key):
                    os.unlink(key, dir_fd=fd)
                    continue
                result["orphan"] += info.st_blocks * 512
            elif verify:
                try:
                    read_at(parent, name, expected[key])
                    checked += 1
                except OSError:
                    if not inspect_until:
                        raise
                    corrupt += 1
            expected.pop(key, None)
            result["disk"] += info.st_blocks * 512
            if prefix and not untracked:
                result["branding_bytes"] += info.st_blocks * 512
            if key.endswith(".thumb") and not untracked:
                result["thumbnails"] += info.st_blocks * 512
        if inspect_until:
            result.update(hashed=checked, corrupt=corrupt, missing=len(expected), orphan_count=orphan_count)
        elif expected:
            raise OSError()
        fs = os.fstatvfs(fd)
        result["capacity"] = fs.f_blocks * fs.f_frsize
        result["free"] = fs.f_bfree * fs.f_frsize
        result["available"] = fs.f_bavail * fs.f_frsize
    return result
