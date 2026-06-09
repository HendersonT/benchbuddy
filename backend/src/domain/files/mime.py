"""MIME-type normalization for lab file uploads.

Browsers ask the OS what MIME to send for a given extension, and OSes are
clueless about lab formats — `.gb` (GenBank) gets tagged as
`application/x-gameboy-rom`, `.fcs` (Flow Cytometry Standard) usually comes
through as `application/octet-stream`, and so on. This module overrides the
client-supplied value when the extension matches a known lab file type so
the stored mime is meaningful for filtering, display, and future content
inspection.
"""

from __future__ import annotations

import mimetypes
from pathlib import PurePosixPath

# Map filename extensions (lowercase, including the dot) to authoritative
# MIME types. Non-IANA values use the conventional `x-` prefix.
_EXTENSION_OVERRIDES: dict[str, str] = {
    # Sequence / molecular biology
    ".gb": "chemical/x-genbank",
    ".gbk": "chemical/x-genbank",
    ".genbank": "chemical/x-genbank",
    ".fasta": "text/x-fasta",
    ".fa": "text/x-fasta",
    ".fna": "text/x-fasta",
    ".faa": "text/x-fasta",
    ".fastq": "text/x-fastq",
    ".fq": "text/x-fastq",
    ".ab1": "chemical/x-ab1",
    ".scf": "chemical/x-scf",
    # Alignment / variant
    ".sam": "text/x-sam",
    ".bam": "application/x-bam",
    ".cram": "application/x-cram",
    ".vcf": "text/x-vcf",
    ".bed": "text/x-bed",
    ".gff": "text/x-gff",
    ".gff3": "text/x-gff",
    # Flow cytometry
    ".fcs": "application/vnd.isac.fcs",
    # Plate / image / misc lab outputs that are commonly mis-tagged
    ".czi": "image/x-zeiss-czi",
    ".lif": "image/x-leica-lif",
    ".nd2": "image/x-nikon-nd2",
}


def normalize_mime_type(filename: str, client_mime: str) -> str:
    """Pick the right MIME for a file based on its extension.

    Three-tier resolution — ``client_mime`` is never trusted:

    1. **Lab-specific overrides** (``_EXTENSION_OVERRIDES``): wins for any
       extension in the map.  Needed because OSes mis-tag lab formats
       (e.g. ``.gb`` → Game Boy ROM, ``.fcs`` → octet-stream).
    2. **Python stdlib ``mimetypes.guess_type``**: catches the universe of
       well-known standard formats (``image/png``, ``application/pdf``,
       ``text/csv``, etc.) from a server-side curated database.
    3. **Fallback** ``application/octet-stream``: truly unknown extensions
       (e.g. ``.totallymadeup``, ``.xyz``).

    The ``client_mime`` parameter is accepted for API compatibility but is
    intentionally ignored — this prevents a browser or script from labelling
    arbitrary content as ``text/html`` or another sensitive type (F-04-04).
    """
    ext = PurePosixPath(filename).suffix.lower()
    if ext in _EXTENSION_OVERRIDES:
        return _EXTENSION_OVERRIDES[ext]
    guess, _ = mimetypes.guess_type(filename)
    if guess is not None:
        return guess
    return "application/octet-stream"
