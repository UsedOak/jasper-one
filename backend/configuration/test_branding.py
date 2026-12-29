from django.conf import settings
import hashlib
import io
import tempfile
from unittest.mock import patch
from uuid import uuid4

from core.models import Account
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from PIL import Image

from configuration.models import BrandLogo, SettingsLog


def operator(name="Employee"):
    user = User.objects.create_user(name)
    Account.objects.create(user=user, display="Test operator")
    return user


def png_bytes(size=(16, 16), color=(40, 90, 200, 255)):
    buffer = io.BytesIO()
    Image.new("RGBA", size, color).save(buffer, format="PNG")
    return buffer.getvalue()


def jpeg_bytes(size=(24, 24), color=(200, 40, 40), metadata=False):
    buffer = io.BytesIO()
    image = Image.new("RGB", size, color)
    if metadata:
        exif = Image.Exif()
        exif[0x010E] = "Synthetic metadata"
        exif[0x0112] = 1
        image.save(buffer, format="JPEG", quality=95, exif=exif.tobytes())
    else:
        image.save(buffer, format="JPEG", quality=95)
    return buffer.getvalue()


def animated_png_bytes():
    frames = [
        Image.new("RGBA", (12, 12), (200, 20, 20, 255)),
        Image.new("RGBA", (12, 12), (20, 20, 200, 255)),
    ]
    buffer = io.BytesIO()
    frames[0].save(buffer, format="PNG", save_all=True, append_images=frames[1:])
    return buffer.getvalue()


class Branding(TestCase):
    def setUp(self):
        self.owner = User.objects.create_superuser("Operator")
        self.client.force_login(self.owner)
        self.employee = operator("Worker")
        self.other = Client()
        self.other.force_login(self.employee)
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.storage = override_settings(JASPER_STORAGE=root.name)
        self.storage.enable()
        self.addCleanup(self.storage.disable)

    def upload(self, client, data, name="logo.png", content_type="image/png", **extra):
        payload = {
            "logo": SimpleUploadedFile(name, data, content_type=content_type),
            "reason": "Update business logo",
            **extra,
        }
        return client.post("/api/business/settings/logo", payload, secure=True)

    def test_install_assets_follow_public_logo(self):
        anonymous = Client()
        for color in [(235,50,40,255),(30,65,190,255)]:
            response = self.upload(self.client,png_bytes((120,32),color))
            revision = response.json()["brand"]["logo"].split("=")[1]
            for route in ("/","/websites/"+str(uuid4())):
                page = anonymous.get(route,secure=True)
                self.assertContains(page,"/brand/icon/180.png?v="+revision)
                self.assertContains(page,"/manifest.webmanifest?v="+revision)
            manifest = anonymous.get("/manifest.webmanifest",secure=True)
            self.assertEqual(manifest["Content-Type"],"application/manifest+json")
            self.assertEqual(manifest.json()["scope"],"/")
            for entry in manifest.json()["icons"]:
                self.assertTrue(entry["src"].endswith(revision))
            for key in ("64","180","192","512","maskable"):
                asset = anonymous.get("/brand/icon/"+key+".png",secure=True)
                self.assertEqual(asset["Content-Type"],"image/png")
                self.assertIn("no-cache",asset["Cache-Control"])
                with Image.open(io.BytesIO(asset.content)) as image:
                    size = 512 if key=="maskable" else int(key)
                    self.assertEqual(image.size,(size,size))
                    self.assertEqual(image.getpixel((size//2,size//2)),color[:3])
                    self.assertNotEqual(image.getpixel((0,0)),color[:3])
                    self.assertFalse(image.info)
        with patch("configuration.icons.logo_bytes",return_value=b"corrupt"):
            fallback = anonymous.get("/brand/icon/180.png",secure=True)
            self.assertEqual(Image.open(io.BytesIO(fallback.content)).size,(180,180))
        from configuration.services import remove_logo
        remove_logo(self.owner,response.json()["brand"]["logo"],"Reset")
        self.assertContains(anonymous.get("/",secure=True),"180.png?v=default")
        self.assertEqual(anonymous.get("/brand/icon/180.png?v="+revision,secure=True).content,fallback.content)

    def test_public_icon_is_square_and_only_available_for_current_logo(self):
        anonymous = Client()
        url = self.upload(self.client, png_bytes(size=(80, 40))).json()["brand"]["logo"] + "&icon=64"
        result = anonymous.get(url, secure=True)
        self.assertEqual(result["Content-Type"], "image/png")
        with Image.open(io.BytesIO(result.content)) as image:
            self.assertEqual(image.size, (64, 64))
            self.assertEqual(image.getbbox(), (0, 16, 64, 48))
        self.assertEqual(anonymous.get(url + "0", secure=True).status_code, 400)
        self.upload(self.client, png_bytes())
        self.assertEqual(anonymous.get(url, secure=True).status_code, 404)

    def test_brand_fallback_and_calendar_access(self):
        anonymous = Client()
        with patch(
            "configuration.services.current", side_effect=ValueError("unavailable")
        ):
            response = anonymous.get("/api/brand", secure=True)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "display_name": "Jasper IT Solutions",
                "accent": "default",
                "accent_colors": {"light": "#155de0", "dark": "#86b6ff"},
                "logo": None,
                "version": settings.VERSION,
            },
        )
        self.assertNotIn("email", response.content.decode().lower())
        self.assertNotIn("terms", response.content.decode().lower())
        self.assertEqual(anonymous.get("/api/brand/logo", secure=True).status_code, 404)
        self.assertEqual(
            anonymous.get("/api/business/calendar", secure=True).status_code, 403
        )
        for client in (self.client, self.other):
            calendar = client.get("/api/business/calendar", secure=True)
            self.assertEqual(calendar.status_code, 200)
            data = calendar.json()
            self.assertTrue(isinstance(data["timezone"], str) and data["timezone"])
            self.assertTrue(isinstance(data["label"], str) and data["label"])

    def test_logo_upload_rejects_invalid_content(self):
        cases = [
            (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "logo.svg", "image/svg+xml"),
            (b"not an image", "logo.png", "image/png"),
            (b"x" * (2 * 1024 * 1024 + 1), "large.png", "image/png"),
            (animated_png_bytes(), "animated.png", "image/png"),
            (png_bytes(size=(4097, 1)), "wide.png", "image/png"),
        ]
        for data, name, content_type in cases:
            with self.subTest(name=name):
                response = self.upload(
                    self.client, data, name=name, content_type=content_type
                )
                self.assertEqual(response.status_code, 400, response.content[:200])
        self.assertEqual(BrandLogo.objects.count(), 0)
        self.assertEqual(Client().get("/api/brand/logo", secure=True).status_code, 404)
        missing = self.client.post(
            "/api/business/settings/logo",
            {"reason": "No image"},
            secure=True,
        )
        self.assertEqual(missing.status_code, 400)
        no_reason = self.client.post(
            "/api/business/settings/logo",
            {"logo": SimpleUploadedFile("logo.png", png_bytes(), "image/png")},
            secure=True,
        )
        self.assertEqual(no_reason.status_code, 200)
        self.assertEqual(BrandLogo.objects.get().reason, "Action performed by Administrator")
        self.assertEqual(
            Client()
            .post(
                "/api/business/settings/logo",
                {
                    "logo": SimpleUploadedFile("logo.png", png_bytes(), "image/png"),
                    "reason": "Anonymous",
                },
                secure=True,
            )
            .status_code,
            403,
        )
        self.assertEqual(BrandLogo.objects.count(), 1)

    def test_logo_removal_preserves_history_and_requires_current_confirmation(self):
        path = "/api/business/settings/logo"
        first = self.upload(self.client, png_bytes()).json()
        current = self.upload(self.client, png_bytes(size=(24, 14))).json()
        body = {"action": "remove", "expected": current["brand"]["logo"]}
        self.assertEqual(self.client.post(path, body, secure=True).status_code, 400)
        body["confirmed"] = "true"
        for denied in (Client(), self.other):
            self.assertEqual(denied.post(path, body, secure=True).status_code, 403)
        stale = dict(body, expected=first["brand"]["logo"])
        self.assertEqual(self.client.post(path, stale, secure=True).status_code, 409)
        self.assertFalse(SettingsLog.objects.filter(action="branding.removed").exists())
        self.assertEqual(self.client.post(path, body, secure=True).status_code, 200)
        self.assertIsNone(Client().get("/api/brand", secure=True).json()["logo"])
        self.assertEqual(Client().get(body["expected"], secure=True).status_code, 404)
        self.assertEqual(self.client.get(current["logo"]["url"], secure=True).status_code, 200)
        log = SettingsLog.objects.get(action="branding.removed")
        self.assertEqual(log.actor, self.owner)
        self.assertEqual(log.reason, "Action performed by Administrator")
        self.assertEqual(BrandLogo.objects.count(), 2)
        self.assertTrue(self.upload(self.client, png_bytes()).json()["brand"]["logo"])

    def test_logo_processing_and_retention(self):
        self.assertEqual(self.upload(self.other, png_bytes()).status_code, 403)
        first = self.upload(
            self.client,
            png_bytes(size=(3000, 10)),
            name="source.png",
        )
        self.assertEqual(first.status_code, 200, first.content[:200])
        first_data = first.json()
        self.assertEqual(first_data["logo"]["content_type"], "image/png")
        self.assertLessEqual(first_data["logo"]["width"], 2048)
        self.assertEqual(first_data["brand"]["accent_colors"]["light"], "#155de0")
        first_id = first_data["logo"]["id"]
        first_digest = first_data["logo"]["digest"]

        second = self.upload(
            self.client,
            jpeg_bytes(metadata=True),
            name="photo.jpg",
            content_type="image/jpeg",
        )
        self.assertEqual(second.status_code, 200, second.content[:200])
        second_data = second.json()
        self.assertEqual(second_data["logo"]["content_type"], "image/jpeg")
        self.assertEqual(second_data["logo"]["version"], 2)
        second_digest = second_data["logo"]["digest"]
        self.assertEqual(BrandLogo.objects.count(), 2)

        active = Client().get(f"/api/brand/logo?v={second_digest}", secure=True)
        self.assertEqual(active.status_code, 200)
        self.assertEqual(active["Content-Type"], "image/jpeg")
        self.assertEqual(active["X-Content-Type-Options"], "nosniff")
        self.assertEqual(active["Cache-Control"], "public, max-age=31536000, immutable")
        self.assertEqual(hashlib.sha256(active.content).hexdigest(), second_digest)
        self.assertNotIn(b"Synthetic metadata", active.content)
        with Image.open(io.BytesIO(active.content)) as image:
            self.assertEqual(image.format, "JPEG")
            self.assertEqual(len(image.getexif()), 0)

        brand = Client().get("/api/brand", secure=True).json()
        self.assertEqual(brand["logo"], f"/api/brand/logo?v={second_digest}")

        previous = self.client.get(
            f"/api/business/settings/logo/{first_id}", secure=True
        )
        self.assertEqual(previous.status_code, 200)
        self.assertEqual(hashlib.sha256(previous.content).hexdigest(), first_digest)
        self.assertEqual(
            self.other.get(
                f"/api/business/settings/logo/{first_id}", secure=True
            ).status_code,
            403,
        )
        self.assertEqual(
            Client()
            .get(f"/api/business/settings/logo/{first_id}", secure=True)
            .status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                f"/api/business/settings/logo/{uuid4()}", secure=True
            ).status_code,
            404,
        )
        self.assertEqual(
            self.other.get(
                f"/api/business/settings/logo/{uuid4()}", secure=True
            ).status_code,
            403,
        )
