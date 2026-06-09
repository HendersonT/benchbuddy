from __future__ import annotations

import pytest

from src.domain.files.mime import normalize_mime_type


@pytest.mark.parametrize(
    "filename,client_mime,expected",
    [
        # The bug report: .gb tagged as Game Boy ROM by the OS.
        ("p109.gb", "application/x-gameboy-rom", "chemical/x-genbank"),
        ("p109.gbk", "", "chemical/x-genbank"),
        ("annotated.genbank", "", "chemical/x-genbank"),
        # Common lab formats the browser doesn't recognize.
        ("sample.fcs", "application/octet-stream", "application/vnd.isac.fcs"),
        ("reads.fastq", "", "text/x-fastq"),
        ("trace.ab1", "", "chemical/x-ab1"),
        ("variants.vcf", "", "text/x-vcf"),
        # Case-insensitive on the extension.
        ("UPPER.GB", "", "chemical/x-genbank"),
    ],
)
def test_normalize_overrides_known_lab_extensions(filename, client_mime, expected):
    assert normalize_mime_type(filename, client_mime) == expected


@pytest.mark.parametrize(
    "filename,client_mime,expected",
    [
        # Standard formats resolved via mimetypes.guess_type (not from client).
        # Regression: fad0c32 (F-04-04) broke these by returning octet-stream.
        ("photo.png", "application/octet-stream", "image/png"),
        ("photo.jpg", "image/jpeg", "image/jpeg"),
        ("notes.pdf", "application/pdf", "application/pdf"),
        ("data.csv", "text/csv", "text/csv"),
    ],
)
def test_normalize_resolves_standard_formats_via_stdlib(filename, client_mime, expected):
    """Well-known extensions resolve via mimetypes.guess_type, not client_mime."""
    assert normalize_mime_type(filename, client_mime) == expected


@pytest.mark.parametrize(
    "filename,client_mime",
    [
        # Truly unknown extensions → octet-stream regardless of client claim.
        # Note: .xyz is a real MIME type (chemical/x-xyz) on this system, so we
        # use .totallymadeup and .zzzneverreal — guaranteed to be unknown.
        ("foo.totallymadeup", "text/html"),  # injected type must not be trusted
        ("unknown.zzzneverreal", ""),        # empty also → octet-stream
    ],
)
def test_normalize_returns_octet_stream_for_truly_unknown_extensions(filename, client_mime):
    """Extensions unknown to both the override map and mimetypes.guess_type → octet-stream."""
    assert normalize_mime_type(filename, client_mime) == "application/octet-stream"


def test_normalize_defaults_to_octet_stream_when_unknown():
    assert normalize_mime_type("unknown.totallymadeup", "") == "application/octet-stream"


def test_normalize_does_not_trust_client_mime_for_unknown_extension():
    """Regression: F-04-04 — client-supplied text/html must not pass through."""
    assert normalize_mime_type("foo.totallymadeup", "text/html") == "application/octet-stream"
