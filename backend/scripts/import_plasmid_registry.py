#!/usr/bin/env python3
"""Import plasmid registry from lab wiki into BenchBuddy.

Reads:
  - /path/to/plasmid-registry.md  (markdown table)
  - /path/to/genbank/             (GenBank .gb files)

Usage:
    cd /path/to/benchbuddy/backend
    python scripts/import_plasmid_registry.py [--dry-run] [--genbank-only]

Options:
    --dry-run      Parse and print what would be imported, but don't write
    --genbank-only Skip plasmid creation, only upload GenBank files to existing records
"""
from __future__ import annotations

import argparse
import asyncio
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import create_async_engine

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.adapters.postgres.tables import plasmids as plasmids_table
from src.config import Settings

# ── Config ────────────────────────────────────────────────────────────────────

REGISTRY_PATH = Path("/path/to/plasmid-registry.md")
SEQUENCES_DIR = Path("/path/to/genbank")
GENBANK_STORE_DIR = Path("data/genbank")  # matches FilesystemSequenceStore default


# ── Parsing ───────────────────────────────────────────────────────────────────

def parse_registry(path: Path) -> list[dict]:
    """Parse the markdown table and return list of plasmid dicts."""
    text = path.read_text(encoding="utf-8")
    records: list[dict] = []
    in_table = False
    header_seen = False

    for line in text.splitlines():
        line = line.strip()
        # Look for table header row
        if line.startswith("| #") or line.startswith("|#"):
            in_table = True
            header_seen = True
            continue
        # Skip the separator row (|---|---|...)
        if in_table and re.match(r"^\|[-: |]+\|$", line):
            continue
        # Parse data rows
        if in_table and line.startswith("|") and header_seen:
            if not line.strip("|").strip():
                break  # empty row = end of table
            parts = [p.strip() for p in line.strip("|").split("|")]
            if len(parts) < 5:
                continue
            number = parts[0]          # p1, p2, p3-1, etc.
            name = parts[1]            # display name
            size_raw = parts[2]        # "12747"
            topology = parts[3]        # "circular" / "linear"
            tags_raw = parts[4]        # "CAR; scFv; ..."

            size_bp = None
            try:
                size_bp = int(size_raw)
            except ValueError:
                pass

            # Parse tags from semicolon-separated string, skip empties
            tags = [t.strip() for t in tags_raw.split(";") if t.strip()]
            if topology:
                tags = [topology] + tags  # prepend topology as a tag

            records.append({
                "id": str(uuid4()),
                "lab_number": number,
                "name": name or number,
                "description": "",
                "backbone": "",
                "resistance": "",
                "insert_description": "",
                "creator": "",
                "size_bp": size_bp,
                "tags": tags,
                "is_archived": False,
            })
    return records


def find_genbank_file(lab_number: str, sequences_dir: Path) -> Path | None:
    """Find a GenBank file matching the lab number.

    File naming patterns observed:
      - "(P1) - example_plasmid.gb"
      - "(23) example_plasmid.gb"

    Match by extracting the number from the filename and comparing.
    """
    # Normalize lab_number: "p1" -> "1", "p3-1" -> "3-1", "p50" -> "50"
    num_str = lab_number.lstrip("pP")  # remove leading p/P

    for gb_file in sequences_dir.glob("*.gb"):
        fname = gb_file.name
        # Extract the number from parens at start of filename
        m = re.match(r"^\(P?(\S+?)\)", fname, re.IGNORECASE)
        if m:
            file_num = m.group(1).lstrip("0")  # strip leading zeros
            target_num = num_str.lstrip("0")
            if file_num.lower() == target_num.lower():
                return gb_file
    return None


# ── Main ──────────────────────────────────────────────────────────────────────

async def main(dry_run: bool, genbank_only: bool) -> None:
    settings = Settings()
    engine = create_async_engine(settings.database_url)

    records = parse_registry(REGISTRY_PATH)
    print(f"Parsed {len(records)} plasmids from registry")

    # Ensure genbank store dir exists
    GENBANK_STORE_DIR.mkdir(parents=True, exist_ok=True)

    async with engine.begin() as conn:
        # Fetch existing plasmids by name for deduplication
        existing = await conn.execute(
            sa.select(plasmids_table.c.id, plasmids_table.c.name)
        )
        existing_by_name = {row.name: str(row.id) for row in existing.fetchall()}
        print(f"Found {len(existing_by_name)} existing plasmids in DB")

        created = skipped = genbank_linked = 0

        for rec in records:
            plasmid_name = rec["name"]

            if genbank_only:
                # Just find and upload GenBank, don't touch DB records
                plasmid_id = existing_by_name.get(plasmid_name)
                if not plasmid_id:
                    continue
            elif plasmid_name in existing_by_name:
                skipped += 1
                plasmid_id = existing_by_name[plasmid_name]
                print(f"  SKIP  {plasmid_name}")
            else:
                plasmid_id = rec["id"]
                if not dry_run:
                    now = datetime.now(timezone.utc)
                    await conn.execute(plasmids_table.insert().values(
                        id=plasmid_id,
                        name=plasmid_name,
                        description=rec["description"],
                        backbone=rec["backbone"],
                        resistance=rec["resistance"],
                        insert_description=rec["insert_description"],
                        creator=rec["creator"],
                        size_bp=rec["size_bp"],
                        location_id=None,
                        genbank_filename=None,
                        is_archived=rec["is_archived"],
                        tags=rec["tags"],
                        created_at=now,
                        updated_at=now,
                        created_by="import_script",
                        updated_by="import_script",
                    ))
                created += 1
                print(f"  CREATE {plasmid_name}")

            # Try to link a GenBank file
            if SEQUENCES_DIR.exists():
                gb_path = find_genbank_file(rec["lab_number"], SEQUENCES_DIR)
                if gb_path:
                    dest = GENBANK_STORE_DIR / f"{plasmid_name}.gb"
                    if not dry_run and not dest.exists():
                        shutil.copy2(gb_path, dest)
                        # Update genbank_filename in DB
                        await conn.execute(
                            plasmids_table.update()
                            .where(plasmids_table.c.id == plasmid_id)
                            .values(genbank_filename=f"{plasmid_name}.gb")
                        )
                    genbank_linked += 1
                    status = "DRY-RUN" if dry_run else "LINKED"
                    print(f"    {status} GenBank: {gb_path.name}")

    print(f"\nDone: {created} created, {skipped} skipped, {genbank_linked} GenBank files linked")
    if dry_run:
        print("(DRY RUN — no changes written)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--genbank-only", action="store_true",
                        help="Only link GenBank files to existing plasmids")
    args = parser.parse_args()
    asyncio.run(main(dry_run=args.dry_run, genbank_only=args.genbank_only))
