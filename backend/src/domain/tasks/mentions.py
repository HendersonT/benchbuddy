from __future__ import annotations

import re

# A mention is "@" followed by a username-like token at a word boundary that's
# NOT preceded by a non-whitespace character (which would mean it's an email).
_MENTION_RE = re.compile(r"(?:(?<=^)|(?<=\s))@([A-Za-z0-9][A-Za-z0-9._-]*)")


def extract_mentions(body: str) -> list[str]:
    """Return mention usernames in first-seen order, deduplicated."""
    seen: dict[str, None] = {}
    for match in _MENTION_RE.finditer(body or ""):
        username = match.group(1).rstrip(".,;:!?")
        if username:
            seen.setdefault(username, None)
    return list(seen.keys())
