from __future__ import annotations

import re
from io import BytesIO
from uuid import UUID

import qrcode
from qrcode.image.pil import PilImage
from reportlab.lib.pagesizes import letter
from reportlab.lib.units import inch
from reportlab.pdfgen import canvas


# QR data format: BB:{type}:{uuid}
_BB_PATTERN = re.compile(r"^BB:(?P<type>[a-z_]+):(?P<id>.+)$")

# Recognised entity types that can be encoded in a BenchBuddy QR code.
VALID_TYPES = frozenset({"stock", "part", "equipment", "location"})


class BarcodeGenerator:
    """Utility for generating and resolving BenchBuddy QR codes."""

    def generate_qr(self, data: str, size: int = 200) -> bytes:
        """Generate a QR code as PNG bytes.

        Parameters
        ----------
        data:
            The string to encode (typically ``BB:{type}:{uuid}``).
        size:
            Desired image width/height in pixels.  The actual image may be
            slightly larger depending on the QR version selected.
        """
        box_size = max(1, size // 25)
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_M,
            box_size=box_size,
            border=4,
        )
        qr.add_data(data)
        qr.make(fit=True)

        img: PilImage = qr.make_image(fill_color="black", back_color="white")  # type: ignore[assignment]
        buf = BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def generate_label_sheet(
        self, items: list[dict], page_size: str = "letter"
    ) -> bytes:
        """Generate a printable PDF of QR labels.

        Each *item* dict must contain:
          - ``id``      – entity UUID (string)
          - ``name``    – human-readable name
          - ``details`` – extra line of text (e.g. IPN, location)

        The labels are arranged in a 3-column grid on US Letter paper.
        """
        page = letter  # (612, 792) points
        buf = BytesIO()
        c = canvas.Canvas(buf, pagesize=page)
        page_width, page_height = page

        # Label grid configuration
        cols = 3
        label_width = 2.5 * inch
        label_height = 1.5 * inch
        margin_left = (page_width - cols * label_width) / 2.0
        margin_top = 0.5 * inch
        qr_size = int(1.0 * inch)
        rows_per_page = int((page_height - 2 * margin_top) / label_height)

        for idx, item in enumerate(items):
            col = idx % cols
            row_on_page = (idx // cols) % rows_per_page

            if idx > 0 and idx % (cols * rows_per_page) == 0:
                c.showPage()

            x = margin_left + col * label_width
            y = page_height - margin_top - (row_on_page + 1) * label_height

            # Generate the QR image for this label
            qr_data = f"BB:part:{item['id']}"
            qr_bytes = self.generate_qr(qr_data, size=qr_size)

            from reportlab.lib.utils import ImageReader

            qr_image = ImageReader(BytesIO(qr_bytes))
            c.drawImage(qr_image, x + 4, y + 8, width=qr_size, height=qr_size)

            # Text to the right of the QR code
            text_x = x + qr_size + 8
            text_y = y + label_height - 24
            c.setFont("Helvetica-Bold", 9)
            c.drawString(text_x, text_y, _truncate(item.get("name", ""), 20))
            c.setFont("Helvetica", 7)
            c.drawString(text_x, text_y - 12, _truncate(item.get("details", ""), 24))
            c.drawString(text_x, text_y - 24, _truncate(str(item.get("id", "")), 24))

        c.save()
        return buf.getvalue()

    def resolve(self, scanned_data: str) -> dict | None:
        """Parse a scanned QR code and return the item type and ID.

        The expected format is ``BB:{type}:{uuid}``.

        Returns
        -------
        dict
            ``{"type": "<type>", "id": "<uuid>"}`` on success.
        None
            If the scanned data does not match the expected format or the
            type is not recognised.
        """
        match = _BB_PATTERN.match(scanned_data.strip())
        if match is None:
            return None

        entity_type = match.group("type")
        entity_id = match.group("id")

        if entity_type not in VALID_TYPES:
            return None

        # Validate that the id looks like a UUID (lenient — dashes optional)
        try:
            UUID(entity_id)
        except ValueError:
            return None

        return {"type": entity_type, "id": entity_id}


def _truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[: max_len - 1] + "\u2026"
