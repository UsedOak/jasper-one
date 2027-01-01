"""Qualification of shared administration boundaries in a disposable database."""

from uuid import uuid4

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import get_resolver
from django.utils.timezone import now
from foundation.models import Business

from .models import Operation
from .test_accounts import operator


class RestrictedRoutes(TestCase):
    def test_anonymous_and_power_user_denied_across_admin_routes(self):
        owner = User.objects.create_superuser("SyntheticOwner")
        staff = Client()
        staff.force_login(operator())
        prefixes = (
            "api/admin/",
            "api/reports",
            "api/exports/",
            "api/business/settings",
        )
        paths = [
            "/" + str(route.pattern).replace("<uuid:key>", str(uuid4()))
            for route in get_resolver().url_patterns
            if str(route.pattern).startswith(prefixes)
        ]
        self.assertIn("/api/reports/history", paths)
        self.assertIn("/api/admin/destination", paths)
        self.assertIn("/api/business/settings/logo", paths)
        cutoff = now()
        for role, client in (("anonymous", Client()), ("operator", staff)):
            for path in paths:
                if role == "operator" and not path.startswith("/api/admin/"):
                    continue
                with self.subTest(role=role, path=path):
                    self.assertNotIn("<", path)
                    self.assertEqual(client.get(path, secure=True).status_code, 403)
                    response = client.post(
                        path,
                        {"administrator": True, "actor": owner.pk, "action": "preview"},
                        content_type="application/json",
                        secure=True,
                    )
                    self.assertEqual(response.status_code, 403)
        self.assertFalse(Operation.objects.exists())
        self.assertFalse(Business.objects.filter(created__gte=cutoff).exists())
