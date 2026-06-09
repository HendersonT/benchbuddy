"""HTTP response helpers shared across API routes."""

from __future__ import annotations

from urllib.parse import quote


def content_disposition(filename: str) -> str:
    """Return a safe Content-Disposition header value for file downloads.

    Implements RFC 5987 / RFC 6266 so that:
    - ASCII filenames work in all browsers.
    - Unicode filenames work in modern browsers via the ``filename*`` parameter.
    - Embedded quotes, CR, or LF in the filename cannot escape the header value
      (they are replaced in the ASCII fallback and percent-encoded in the UTF-8
      form).
    """
    ascii_fallback = (
        filename.encode("ascii", errors="replace")
        .decode("ascii")
        .replace('"', "_")
        .replace("\r", "_")
        .replace("\n", "_")
    )
    encoded = quote(filename, safe="")
    return f'attachment; filename="{ascii_fallback}"; filename*=UTF-8\'\'{encoded}'
