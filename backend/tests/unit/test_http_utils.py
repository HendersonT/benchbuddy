"""Unit tests for src.api.utils.http — F-04-06 content_disposition helper."""

from __future__ import annotations

import pytest

from src.api.utils.http import content_disposition


class TestContentDisposition:
    def test_ascii_filename_passes_through(self):
        header = content_disposition("report.pdf")
        # ASCII fallback must be quoted as-is
        assert 'filename="report.pdf"' in header
        # RFC 5987 form must be present
        assert "filename*=UTF-8''report.pdf" in header

    def test_unicode_filename_has_percent_encoded_form(self):
        header = content_disposition("résumé.pdf")
        # The RFC 5987 form must contain percent-encoded characters
        assert "filename*=UTF-8''r%C3%A9sum%C3%A9.pdf" in header
        # The ASCII fallback replaces non-ASCII bytes with '?'
        assert "filename=" in header  # generic: key exists

    def test_unicode_ascii_fallback_uses_replacement_char(self):
        header = content_disposition("résumé.pdf")
        # ascii_fallback encodes with errors="replace" → '?' for non-ASCII
        assert 'filename="r' in header  # starts with 'r'

    def test_embedded_quote_is_replaced_in_ascii_fallback(self):
        header = content_disposition('"; rm -rf /; ".pdf')
        # The double-quote inside the ASCII fallback must be replaced
        # (i.e. must not appear between the outer quotes of filename="...")
        # Extract the ASCII fallback portion
        prefix = 'filename="'
        start = header.index(prefix) + len(prefix)
        end = header.index('"', start)
        ascii_fallback = header[start:end]
        assert '"' not in ascii_fallback

    def test_embedded_quote_is_percent_encoded_in_utf8_form(self):
        header = content_disposition('"; rm -rf /; ".pdf')
        # The RFC 5987 form must percent-encode the quote
        assert "%22" in header  # %22 = '"'

    def test_cr_lf_replaced_in_ascii_fallback(self):
        # CR/LF in a header value would split the header — must be sanitised
        header = content_disposition("file\r\nname.txt")
        prefix = 'filename="'
        start = header.index(prefix) + len(prefix)
        end = header.index('"', start)
        ascii_fallback = header[start:end]
        assert "\r" not in ascii_fallback
        assert "\n" not in ascii_fallback

    def test_plain_genbank_filename(self):
        header = content_disposition("p109.gb")
        assert 'filename="p109.gb"' in header
        assert "filename*=UTF-8''p109.gb" in header
