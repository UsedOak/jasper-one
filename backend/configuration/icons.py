"""Public install artwork. A requested revision never selects an archived file."""
import hashlib
import json
from io import BytesIO
from math import hypot
from pathlib import Path

from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.http import require_safe
from PIL import Image, ImageStat

from .services import active_logo, logo_bytes

SIZES = {"64":64, "180":180, "192":192, "512":512, "maskable":512}


def revision():
    logo = active_logo()
    return logo.digest if logo else "default"


@require_safe
def manifest(request):
    data = json.loads(Path(__file__).with_name("manifest.webmanifest").read_text())
    version = revision()
    for icon, key in zip(data["icons"], ("192","512","maskable"), strict=True):
        icon["src"] = f"/brand/icon/{key}.png?v={version}"
    return JsonResponse(data, content_type="application/manifest+json")


def render(image, key):
    size = SIZES[key]
    art = image.convert("RGBA")
    w, h = art.size
    scale = size * (.79 / hypot(w,h) if key == "maskable" else .86 / max(w,h))
    art = art.resize((max(1,round(w*scale)),max(1,round(h*scale))),Image.Resampling.LANCZOS)
    alpha = art.getchannel("A")
    dark = alpha.getbbox() and ImageStat.Stat(art.convert("L"), alpha).mean[0] > 145
    canvas = Image.new("RGB",(size,size),"#10192a" if dark else "#ffffff")
    canvas.paste(art,((size-art.width)//2,(size-art.height)//2),alpha)
    output = BytesIO()
    canvas.save(output,format="PNG")
    return output.getvalue()


@require_safe
def icon(request, key):
    if key not in SIZES:
        raise Http404
    logo = active_logo()
    data = None
    if logo:
        try:
            raw = logo_bytes(logo)
            if hashlib.sha256(raw).hexdigest() == logo.digest:
                with Image.open(BytesIO(raw)) as source:
                    data = render(source, key)
        except (OSError, ValueError, Image.DecompressionBombError):
            pass
    if not data:
        icons = settings.WHITENOISE_ROOT / "icons"
        name = {"180":"apple-touch-icon", "maskable":"maskable-512", "512":"icon-512"}.get(key,"icon-192")
        with Image.open(icons / (name + ".png")) as source:
            data = render(source,key)
    return HttpResponse(data, content_type="image/png")
