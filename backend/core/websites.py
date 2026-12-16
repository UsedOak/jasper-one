"""Offline URL syntax only. Never use this as permission to fetch a URL."""
import re
from urllib.parse import urlsplit

from django.core.validators import URLValidator
from rest_framework import serializers


class WebsiteField(serializers.CharField):
    default_error_messages = {"invalid": "Enter a valid website address using HTTP or HTTPS."}

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.validators.append(URLValidator(schemes=["http", "https"]))

    def to_internal_value(self, data):
        value = super().to_internal_value(data)
        if not value:
            return value
        if re.search(r'[\s\\<>"\x00-\x1f\x7f]|%(?![0-9a-fA-F]{2})', value):
            self.fail("invalid")
        if not re.match(r"^https?://", value, re.I):
            value = "https://" + value
        try:
            url = urlsplit(value)
            if (not url.hostname or "." not in url.hostname and ":" not in url.hostname
                    or "@" in url.netloc or "%" in url.netloc or url.netloc.endswith(":")
                    or url.port == 0):
                self.fail("invalid")
        except ValueError:
            self.fail("invalid")
        return value
