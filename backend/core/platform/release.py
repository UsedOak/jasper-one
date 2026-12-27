"""Private, local release evidence. Never query the network on page load."""

import json, re
from datetime import datetime
from django.conf import settings
from django.utils.timezone import now
from foundation.policy import Administration
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response

from ..models import Observation
from . import health


def read(name):
    try:
        path = settings.ROOT / name
        if path.stat().st_size > 32768:
            return None
        raw = json.loads(path.read_text())
        stamp = datetime.fromisoformat(raw["at"])
        if not stamp.tzinfo or stamp > now():
            return None
        result = {"at": stamp}
        for key, pattern in {
            "version": r"\d{1,9}\.\d{1,9}\.\d{1,9}(-(dev|rc)\.\d{1,9})?",
            "build": "[a-f0-9]{40}",
            "main": "[a-f0-9]{40}",
            "branch": "[A-Za-z0-9._/-]{1,100}",
            "phase": "prepared|paused|migrating|migrated|activating|verified|failed",
            "acceptance": "accepted|pending",
            "tests": "[0-9]{1,6}",
        }.items():
            if key in raw and re.fullmatch(pattern, raw[key]):
                result[key] = raw[key]
        return result
    except (OSError, ValueError, TypeError, KeyError):
        return None


def number(version):
    stable, _, suffix = version.partition("-")
    stage, _, serial = suffix.partition(".")
    return tuple(map(int, stable.split("."))) + (
        {"dev": 0, "rc": 1, "": 2}[stage],
        int(serial or 0),
    )


def status(installed, published, web, worker, progress):
    if progress and progress.get("phase") != "verified":
        return "Activation incomplete"
    if not installed or not installed.get("build") or not installed.get("version"):
        return "Installed manifest unknown"
    if progress and any(progress.get(k) != installed[k] for k in ("build", "version")):
        return "Activation incomplete"
    if any(
        r
        and (
            r.get("build") != installed["build"]
            or r.get("version") != installed["version"]
        )
        for r in [web, worker]
    ):
        return "Incomplete restart"
    if not worker:
        return "Worker unverified"
    if published and published.get("version") and published.get("build"):
        if number(published["version"]) > number(installed["version"]):
            return "Update available"
        if (
            published["build"] == installed["build"]
            and published["version"] == installed["version"]
        ):
            if not progress or not web:
                return "Activation unverified"
            return "Builds match"
    return "Publication comparison unavailable"


def ready(*, probe=False):
    if settings.BUILD == "working tree":
        return True
    progress = read("activation.json")
    return bool(
        progress
        and (
            progress.get("phase") == "verified"
            or (probe and progress.get("phase") == "activating")
        )
        and progress.get("build") == settings.BUILD
        and progress.get("version") == settings.VERSION
    )


@api_view(["GET"])
@permission_classes([Administration])
def development(request):
    installed = read("installation.json")
    published = read("publication.json")
    progress = read("activation.json")
    web = dict(**health.build(), at=now())
    row = Observation.objects.filter(name="scheduler").first()
    worker = (
        dict(
            version=row.facts.get("version"),
            build=row.facts.get("build"),
            at=row.attempted,
        )
        if row
        else None
    )
    state = status(
        installed, published, web, worker if health.current(row, 3) else None, progress
    )
    return Response(
        dict(
            state=state,
            installed=installed,
            published=published,
            web=web,
            worker=worker,
            activation=progress,
            workerFresh=bool(health.current(row, 3)),
        )
    )
