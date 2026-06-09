"""Unit tests for F-11-05 (LOCUS validation) and F-11-06 (filename sanitization).

F-11-05: upload_genbank rejects content that is not a valid GenBank file.
F-11-06: ingest_genbank sanitises the fallback filename when no LOCUS line exists.
"""
from __future__ import annotations

import pytest

from src.domain.plasmids.services import PlasmidService, _validate_genbank, _sanitize_name
from tests.fakes.plasmids import (
    InMemoryPlasmidRepository,
    InMemoryPrimerRepository,
    InMemorySequenceFileStore,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def service():
    return PlasmidService(
        InMemoryPlasmidRepository(),
        InMemoryPrimerRepository(),
        InMemorySequenceFileStore(),
    )


# ---------------------------------------------------------------------------
# _validate_genbank helper
# ---------------------------------------------------------------------------


def test_validate_genbank_accepts_minimal_valid():
    """Content starting with LOCUS should pass without raising."""
    _validate_genbank("LOCUS  myplasmid\nORIGIN\n//\n")


def test_validate_genbank_accepts_leading_blank_lines():
    """Leading blank lines before LOCUS are permitted."""
    _validate_genbank("\n\n   LOCUS  myplasmid  5000 bp\nORIGIN\n//\n")


def test_validate_genbank_rejects_non_genbank_text():
    with pytest.raises(ValueError, match="LOCUS"):
        _validate_genbank("not a genbank file")


def test_validate_genbank_rejects_empty_string():
    with pytest.raises(ValueError, match="LOCUS"):
        _validate_genbank("")


def test_validate_genbank_rejects_whitespace_only():
    with pytest.raises(ValueError, match="LOCUS"):
        _validate_genbank("   \n\n   ")


def test_validate_genbank_rejects_fasta_format():
    with pytest.raises(ValueError, match="LOCUS"):
        _validate_genbank(">p109 some plasmid\nATCGATCGATCG\n")


def test_validate_genbank_rejects_html():
    with pytest.raises(ValueError, match="LOCUS"):
        _validate_genbank("<html><body>oops</body></html>")


def test_validate_genbank_case_sensitive():
    """'locus' (lowercase) should be rejected — GenBank format requires uppercase."""
    with pytest.raises(ValueError, match="LOCUS"):
        _validate_genbank("locus myplasmid 5000 bp\n//\n")


# ---------------------------------------------------------------------------
# _sanitize_name helper
# ---------------------------------------------------------------------------


def test_sanitize_name_strips_path_traversal():
    result = _sanitize_name("../etc/passwd")
    assert ".." not in result
    assert "/" not in result


def test_sanitize_name_strips_absolute_path():
    result = _sanitize_name("/etc/shadow")
    assert result == "shadow"


def test_sanitize_name_returns_unnamed_for_empty():
    assert _sanitize_name("") == "unnamed"


def test_sanitize_name_returns_unnamed_for_dot_dot():
    assert _sanitize_name("..") == "unnamed"


def test_sanitize_name_plain_name_unchanged():
    assert _sanitize_name("p109") == "p109"


# ---------------------------------------------------------------------------
# upload_genbank — F-11-05
# ---------------------------------------------------------------------------


async def test_upload_genbank_rejects_non_genbank(service):
    plasmid = await service.create_plasmid(name="p_test", backbone="pX", resistance="amp", creator="ada")
    with pytest.raises(ValueError, match="LOCUS"):
        await service.upload_genbank(plasmid.id, "not a genbank file")


async def test_upload_genbank_accepts_leading_whitespace(service):
    plasmid = await service.create_plasmid(name="p_test", backbone="pX", resistance="amp", creator="ada")
    content = "\n\n   LOCUS  p_test  5000 bp\nORIGIN\n//\n"
    updated = await service.upload_genbank(plasmid.id, content)
    assert updated.genbank_filename is not None


async def test_upload_genbank_accepts_minimal_valid(service):
    plasmid = await service.create_plasmid(name="p_test", backbone="pX", resistance="amp", creator="ada")
    content = "LOCUS  myplasmid\nORIGIN\n//\n"
    updated = await service.upload_genbank(plasmid.id, content)
    assert updated.genbank_filename is not None


async def test_upload_genbank_rejects_fasta(service):
    plasmid = await service.create_plasmid(name="p_test", backbone="pX", resistance="amp", creator="ada")
    with pytest.raises(ValueError, match="LOCUS"):
        await service.upload_genbank(plasmid.id, ">p_test\nATCGATCG\n")


async def test_upload_genbank_rejects_empty_body(service):
    plasmid = await service.create_plasmid(name="p_test", backbone="pX", resistance="amp", creator="ada")
    with pytest.raises(ValueError, match="LOCUS"):
        await service.upload_genbank(plasmid.id, "")


# ---------------------------------------------------------------------------
# ingest_genbank — F-11-06: sanitize fallback filename
# ---------------------------------------------------------------------------


async def test_ingest_genbank_sanitizes_fallback_filename(service):
    """When no LOCUS line is present, the filename is used as name — it must be sanitised.

    ``../etc/passwd.gb`` → strip .gb → ``../etc/passwd`` →
    os.path.basename → ``passwd``.  The key guarantee is that neither ``..``
    nor ``/`` appears in the stored name.
    """
    content = "# no LOCUS line here\nsome other content\n"
    result = await service.ingest_genbank(content, filename="../etc/passwd.gb")
    name = result.get("name", "")
    # Must not contain path-traversal characters
    assert ".." not in name
    assert "/" not in name
    # Must not be empty — sanitiser should produce a usable leaf name
    assert name != ""
    # The basename of '../etc/passwd' (after stripping .gb) is 'passwd'
    assert name == "passwd"


async def test_ingest_genbank_sanitizes_absolute_path_filename(service):
    content = "# no LOCUS line here\n"
    result = await service.ingest_genbank(content, filename="/absolute/path/evil.gb")
    name = result.get("name", "")
    assert ".." not in name
    assert "/" not in name


async def test_ingest_genbank_uses_locus_name_when_present(service):
    content = "LOCUS  p109  5000 bp ds-DNA circular 01-JAN-2025\nORIGIN\n//\n"
    result = await service.ingest_genbank(content, filename="../etc/passwd.gb", actor="ada")
    # Must use the LOCUS name, not the filename
    assert result["name"] == "p109"
    assert result["status"] == "created"
