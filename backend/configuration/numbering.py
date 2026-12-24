"""Stored display references. The active numbering policy applies to new records only."""

import re

from django.db import connection

from .schema import NUMBERING_TYPES, SEED_PREFIXES

WIDTH = 6
REFERENCE_PATTERN = re.compile(r"^[A-Z0-9]{2,8}-[0-9]{1,18}$")
SEQUENCES = {
    "customer": "customers_number_seq",
    "equipment": "equipment_number_seq",
    "project": "projects_number_seq",
    "service_ticket": "service_ticket_seq",
    "service_order": "service_order_seq",
    "service_intake": "service_intake_seq",
}


def current_policy():
    from .models import SettingsRevision

    head = SettingsRevision.objects.order_by("-version").first()
    if head is None:
        return (
            {
                kind: {"prefix": SEED_PREFIXES[kind], "min_width": WIDTH}
                for kind in NUMBERING_TYPES
            },
            None,
        )
    return head.document["numbering"], head.id


def format_reference(kind, serial, policy=None):
    if policy is None:
        policy, _ = current_policy()
    item = policy[kind]
    return f"{item['prefix']}-{serial:0{item['min_width']}d}"


def assign(kind, serial):
    policy, revision = current_policy()
    return format_reference(kind, serial, policy), revision


def next_value(kind):
    """Read the next sequence value without consuming it. Requires sequence SELECT."""
    with connection.cursor() as cur:
        cur.execute(f"SELECT last_value, is_called FROM {SEQUENCES[kind]}")
        last, called = cur.fetchone()
    return last + 1 if called else last


def parse_reference(value):
    """Return the numeric part for a formatted reference, otherwise None."""
    if not isinstance(value, str):
        return None
    text = value.strip().upper()
    if not REFERENCE_PATTERN.fullmatch(text):
        return None
    return int(text.rsplit("-", 1)[1])
