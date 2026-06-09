from __future__ import annotations

from src.domain.tasks.mentions import extract_mentions


def test_extract_mentions_finds_one():
    assert extract_mentions("hey @ada can you check this?") == ["ada"]


def test_extract_mentions_finds_many_dedup_in_order():
    body = "@grace and @ada please review. cc @grace again"
    assert extract_mentions(body) == ["grace", "ada"]


def test_extract_mentions_ignores_email_addresses():
    body = "ping me at ada@example.com about this"
    assert extract_mentions(body) == []


def test_extract_mentions_handles_dots_underscores_hyphens():
    body = "@alan.turing @katherine_j @rosalind-franklin"
    assert extract_mentions(body) == ["alan.turing", "katherine_j", "rosalind-franklin"]


def test_extract_mentions_empty_when_no_mentions():
    assert extract_mentions("nothing to see here") == []


def test_extract_mentions_strips_trailing_punctuation():
    assert extract_mentions("hi @ada, can you?") == ["ada"]
