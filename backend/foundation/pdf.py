"""Small dependency-free PDF writer for internal reports with searchable text."""

from __future__ import annotations

from datetime import datetime

PAGE_WIDTH = 612
PAGE_HEIGHT = 792
MARGIN = 46
HEADER_HEIGHT = 58
BODY_TOP = PAGE_HEIGHT - HEADER_HEIGHT - 34
BODY_BOTTOM = 52
FOOTER_Y = 26
DARK = (0.09, 0.13, 0.20)
MUTED = (0.32, 0.38, 0.44)
LIGHT = (0.92, 0.94, 0.97)
WHITE = (1.0, 1.0, 1.0)


def _hex_color(value, fallback=(0.08, 0.36, 0.88)):
    text = str(value or "").strip().lstrip("#")
    if len(text) != 6:
        return fallback
    try:
        return tuple(int(text[index : index + 2], 16) / 255 for index in (0, 2, 4))
    except ValueError:
        return fallback


def _pdf_text(value):
    """Encode a text string as a WinAnsi PDF literal."""
    data = str(value).encode("cp1252", "replace")
    output = []
    for byte in data:
        char = chr(byte)
        if char in "\\()":
            output.append("\\" + char)
        elif 32 <= byte <= 126:
            output.append(char)
        else:
            output.append(f"\\{byte:03o}")
    return "".join(output)


def _wrap(text, size, bold, width):
    """Wrap text to an approximate Helvetica width, splitting overlong tokens."""
    factor = 0.60 if bold else 0.56
    limit = max(8, int(width / (size * factor)))
    lines = []
    for paragraph in str(text).replace("\r", "").split("\n"):
        words = paragraph.split(" ")
        current = ""
        for word in words:
            if len(word) > limit:
                if current:
                    lines.append(current)
                    current = ""
                for start in range(0, len(word), limit):
                    piece = word[start : start + limit]
                    if len(piece) == limit:
                        lines.append(piece)
                    else:
                        current = piece
                continue
            candidate = word if not current else current + " " + word
            if len(candidate) <= limit:
                current = candidate
            else:
                if current:
                    lines.append(current)
                current = word
        if current or not words:
            lines.append(current)
    return lines or [""]


class PdfReport:
    def __init__(self, *, brand_name, accent, title, subtitle, footer):
        self.brand_name = brand_name
        self.accent = _hex_color(accent)
        self.title = title
        self.subtitle = subtitle
        self.footer = footer
        self.pages = []
        self.cursor = BODY_TOP
        self._new_page()

    def _new_page(self):
        ops = []
        r, g, b = self.accent
        ops.append(
            f"q {r:.3f} {g:.3f} {b:.3f} rg 0 {PAGE_HEIGHT - HEADER_HEIGHT} {PAGE_WIDTH} {HEADER_HEIGHT} re f Q"
        )
        ops.append(
            self._text_line(0, PAGE_HEIGHT - 28, self.brand_name, 12, True, WHITE)
        )
        ops.append(
            self._text_line(
                0,
                PAGE_HEIGHT - 44,
                "Jasper One internal report · Internal use only",
                9,
                False,
                WHITE,
            )
        )
        self.pages.append(ops)
        self.cursor = BODY_TOP

    @staticmethod
    def _text_line(x, y, text, size, bold, color):
        r, g, b = color
        font = "/F2" if bold else "/F1"
        return (
            f"BT {font} {size:.2f} Tf {r:.3f} {g:.3f} {b:.3f} rg "
            f"{x + MARGIN:.2f} {y:.2f} Td ({_pdf_text(text)}) Tj ET"
        )

    def _ensure(self, needed):
        if self.cursor - needed < BODY_BOTTOM:
            self._new_page()

    def require(self, height):
        self._ensure(height)

    def paragraph(
        self,
        text,
        *,
        size=9.5,
        bold=False,
        color=DARK,
        indent=0,
        leading=None,
        keep=False,
    ):
        leading = leading or size * 1.32
        lines = _wrap(text, size, bold, PAGE_WIDTH - 2 * MARGIN - indent)
        if keep and len(lines) * leading > BODY_TOP - BODY_BOTTOM:
            keep = False
        if keep:
            self._ensure(min(len(lines), 3) * leading)
        for line in lines:
            self._ensure(leading)
            self.cursor -= leading
            self.pages[-1].append(
                self._text_line(indent, self.cursor, line, size, bold, color)
            )

    def heading(self, text, *, size=13.5, level=1):
        self._ensure((size * 1.32) * 2 + 8 + 82)
        if self.cursor < BODY_TOP - 2:
            self.cursor -= 8
        self.paragraph(text, size=size, bold=True, color=self.accent, keep=True)
        self.cursor -= 3

    def rule(self):
        self._ensure(8)
        self.cursor -= 5
        r, g, b = LIGHT
        self.pages[-1].append(
            f"q {r:.3f} {g:.3f} {b:.3f} RG 0.6 w {MARGIN} {self.cursor:.2f} m "
            f"{PAGE_WIDTH - MARGIN} {self.cursor:.2f} l S Q"
        )
        self.cursor -= 3

    def note(self, text):
        self.paragraph(text, size=8.8, color=MUTED, leading=11.5)

    def write(self, *, title=None, author=None, subject=None, created=None):
        total = len(self.pages)
        for index, ops in enumerate(self.pages, 1):
            footer = f"{self.footer} · Page {index} of {total}"
            ops.append(self._text_line(0, FOOTER_Y, footer[:120], 8, False, MUTED))
        page_ids = [6 + index * 2 for index in range(total)]
        kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
        objects = [
            b"<< /Type /Catalog /Pages 2 0 R >>",
            f"<< /Type /Pages /Kids [{kids}] /Count {total} >>".encode("ascii"),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
            None,
        ]
        info = (
            f"<< /Title ({_pdf_text(title or self.title)}) "
            f"/Author ({_pdf_text(author or self.brand_name)}) "
            f"/Subject ({_pdf_text(subject or self.subtitle)}) "
            f"/Producer (Jasper One) "
            f"/Creator (Jasper One) >>"
        )
        if created is not None:
            info = (
                info[:-2] + f" /CreationDate (D:{created.strftime('%Y%m%d%H%M%S')}Z) >>"
            )
        objects[4] = info.encode("ascii")
        for index, ops in enumerate(self.pages, 1):
            content = ("\n".join(ops) + "\n").encode("ascii")
            page_id = 6 + (index - 1) * 2
            content_id = page_id + 1
            objects.append(
                (
                    f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {PAGE_WIDTH} {PAGE_HEIGHT}] "
                    f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> "
                    f"/Contents {content_id} 0 R >>"
                ).encode("ascii")
            )
            objects.append(
                f"<< /Length {len(content)} >>\nstream\n".encode("ascii")
                + content
                + b"endstream"
            )
        output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        offsets = [0]
        for number, body in enumerate(objects, 1):
            offsets.append(len(output))
            output += f"{number} 0 obj\n".encode("ascii")
            output += body
            output += b"\nendobj\n"
        xref = len(output)
        output += f"xref\n0 {len(objects) + 1}\n".encode("ascii")
        output += b"0000000000 65535 f \n"
        for offset in offsets[1:]:
            output += f"{offset:010d} 00000 n \n".encode("ascii")
        output += (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 5 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n"
        ).encode("ascii")
        return bytes(output)


def render_report_pdf(
    report,
    history,
    *,
    brand_name,
    accent,
    generated_at=None,
    created=None,
):
    """Build a searchable internal reporting PDF from safe report projections."""
    range_text = ""
    if history:
        range_text = (
            f"{history['from']} through {history['to']} ({history['days']} days)"
        )
    brand = (
        str(brand_name or "Jasper IT Solutions").strip()[:120] or "Jasper IT Solutions"
    )
    pdf = PdfReport(
        brand_name=brand,
        accent=accent,
        title="Jasper One internal report",
        subtitle="Internal reporting export. Internal use only.",
        footer=f"Internal use only · {brand} · Not for customer distribution",
    )
    pdf.paragraph("Reporting center", size=20, bold=True, color=DARK, leading=25)
    pdf.paragraph(
        "Internal reporting export. Internal use only. This is not a customer-facing "
        "service or installation report.",
        size=10,
        bold=True,
        color=pdf.accent,
        leading=13.5,
    )
    pdf.paragraph(
        f"Generated {report['generatedAt']} · Business date {report['businessDate']} · "
        f"Timezone {report['timezone']} ({report['timezoneLabel']})",
        size=9,
        color=MUTED,
        leading=12,
    )
    if history:
        pdf.paragraph(
            f"Historical range: {range_text}. Historical views show recorded events, "
            "record and task timestamps and saved provider observations. They do not "
            "reconstruct point-in-time snapshots where no history is saved.",
            size=8.8,
            color=MUTED,
            leading=11.5,
        )
    pdf.paragraph(
        "Missing or unreadable provider observations show as Unavailable, never zero. "
        "This export contains no vault data, credentials, configuration archives, raw "
        "mail, internal notes or raw provider payloads.",
        size=8.8,
        color=MUTED,
        leading=11.5,
    )
    pdf.rule()

    for group in report["groups"]:
        pdf.heading(group["label"], size=14)
        for metric in group["metrics"]:
            pdf.require(72)
            pdf.paragraph(metric["label"], size=11, bold=True, color=DARK, keep=True)
            value = (
                "Unavailable"
                if metric["status"] == "unavailable"
                else metric["display"]
            )
            pdf.paragraph(
                f"Value: {value}",
                size=11,
                bold=True,
                color=pdf.accent if metric["status"] != "unavailable" else MUTED,
                leading=14,
            )
            if metric.get("detail"):
                pdf.paragraph(metric["detail"], size=8.8, color=MUTED, leading=11.4)
            if metric["status"] == "unavailable" and metric.get("unavailableReason"):
                pdf.paragraph(
                    f"Unavailable reason: {metric['unavailableReason']}",
                    size=8.8,
                    color=DARK,
                    leading=11.4,
                )
            pdf.note(f"Source: {metric['source']}")
            pdf.note(f"Unit: {metric['unit']} · Date basis: {metric['dateBasis']}")
            pdf.note(f"Business timezone: {metric['timezone']}")
            pdf.note(f"Exclusions: {metric['exclusions']}")
            freshness = metric.get("freshness") or "No saved observation"
            pdf.note(f"Freshness: {freshness}")
            for provider in metric.get("providers") or []:
                pdf.paragraph(
                    f"{provider['name']}: {provider['status']}"
                    + (f" · {provider['reason']}" if provider.get("reason") else ""),
                    size=8.8,
                    color=DARK,
                    leading=11.4,
                    indent=10,
                )
                pdf.note(
                    f"  Last successful sync: {provider.get('lastSuccessfulSync') or 'Not checked yet'}"
                    + (
                        f" · Open exceptions: {provider['openExceptions']}"
                        if provider.get("openExceptions") is not None
                        else ""
                    )
                )
            pdf.rule()

    if history:
        pdf.heading(
            f"Reporting history · {history['from']} through {history['to']}", size=15
        )
        pdf.note(
            "Recorded events, record and task timestamps and saved provider observations "
            "within the selected business dates. Historical views do not reconstruct "
            "point-in-time snapshots where the source has no saved history."
        )
        for section in history["sections"]:
            pdf.heading(section["label"], size=13.5)
            pdf.note(f"Source: {section['source']}")
            pdf.note(f"Date basis: {section['dateBasis']}")
            pdf.note(f"Exclusions: {section['exclusions']}")
            pdf.note(f"Note: {section['note']}")
            if section["status"] == "unavailable":
                pdf.note(
                    f"Status: Unavailable · {section.get('unavailableReason') or 'Data is unavailable.'}"
                )
            for metric in section["metrics"]:
                pdf.require(68)
                pdf.paragraph(
                    metric["label"], size=10.5, bold=True, color=DARK, keep=True
                )
                value = (
                    "Unavailable"
                    if metric["status"] == "unavailable"
                    else metric["display"]
                )
                pdf.paragraph(
                    f"Value: {value}",
                    size=10.5,
                    bold=True,
                    color=pdf.accent if metric["status"] != "unavailable" else MUTED,
                    leading=13.5,
                )
                if metric.get("detail"):
                    pdf.paragraph(metric["detail"], size=8.8, color=MUTED, leading=11.4)
                if metric["status"] == "unavailable" and metric.get(
                    "unavailableReason"
                ):
                    pdf.paragraph(
                        f"Unavailable reason: {metric['unavailableReason']}",
                        size=8.8,
                        color=DARK,
                        leading=11.4,
                    )
                pdf.note(f"Source: {metric['source']}")
                pdf.note(f"Unit: {metric['unit']} · Date basis: {metric['dateBasis']}")
                pdf.note(f"Exclusions: {metric['exclusions']}")
                pdf.note(
                    f"Freshness: {metric.get('freshness') or 'No saved observation'}"
                )
            providers = section.get("providers") or []
            for provider in providers:
                pdf.paragraph(
                    f"{provider['name']}: current status {provider['currentStatus']}"
                    + (f" · {provider['reason']}" if provider.get("reason") else ""),
                    size=8.8,
                    color=DARK,
                    leading=11.4,
                    indent=10,
                )
                pdf.note(
                    f"  Last successful sync: {provider.get('lastSuccessfulSync') or 'Not checked yet'}"
                    + (
                        f" · Open exceptions: {provider['openExceptions']}"
                        if provider.get("openExceptions") is not None
                        else ""
                    )
                    + " · "
                    + str(provider.get("observationLabel") or "Observations")
                    + ": "
                    + (
                        str(provider["observationsInRange"])
                        if provider.get("observationsInRange") is not None
                        else "Unavailable"
                    )
                )
            events = section.get("events") or []
            if events:
                pdf.paragraph(
                    f"Recorded events: {section['totalEvents']} total"
                    + (
                        f", showing latest {len(events)}"
                        if section.get("truncated")
                        else ""
                    ),
                    size=9.2,
                    bold=True,
                    color=DARK,
                )
                for event in events:
                    line = f"{event['at']} · {event['label']}"
                    if event.get("customer"):
                        line += f" · {event['customer']}"
                    if event.get("detail"):
                        line += f" · {event['detail']}"
                    pdf.paragraph(line, size=8.6, color=DARK, leading=11.2, indent=10)
            else:
                pdf.note("No recorded events in this range.")
            pdf.rule()

    generated = generated_at or datetime.now().astimezone()
    return pdf.write(
        title="Jasper One internal report",
        author=brand,
        subject="Internal reporting export. Internal use only.",
        created=generated,
    )
