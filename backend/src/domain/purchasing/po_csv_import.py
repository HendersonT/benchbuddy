"""full-export PO CSV importer.

Ports the logic from `data/inventree-import/convert_po_to_inventree.py` into
the domain layer. Reads a single CSV with one row per PO line and creates
suppliers, parts, supplier-parts, purchase orders, and PO lines, all
idempotently keyed on stable natural keys (supplier name, PO #,
(SKU, supplier)).
"""
from __future__ import annotations

import csv
import io
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from uuid import UUID

from src.domain.inventory.entities import Category, Part
from src.domain.inventory.ports import InventoryRepository
from src.domain.purchasing.entities import (
    POLine,
    PurchaseOrder,
    Supplier,
    SupplierPart,
)
from src.domain.purchasing.ports import PurchaseRepository


# ---------------------------------------------------------------------------
# Cleanup maps (lifted from the original converter)
# ---------------------------------------------------------------------------

SUPPLIER_NAME_MAP: dict[str, str] = {
    "LIFE TECHNOLOGIES CORP THERMOFISHER SCI": "Thermo Fisher Scientific",
    "AMAZON.COM": "Amazon",
    "VWR FUNDING INC": "VWR International",
    "BIOLEGEND INC": "BioLegend",
    "GENESEE SCIENTIFIC CORP": "Genesee Scientific",
    "SIGMA-ALDRICH, INC": "Sigma-Aldrich (MilliporeSigma)",
    "NEW ENGLAND BIOLABS INC": "New England Biolabs",
    "MEDLINE INDUSTRIES INC": "Medline Industries",
    "TAKARA BIO USA INC": "Takara Bio USA",
    "FISHER SCIENTIFIC": "Fisher Scientific",
    "CELL SIGNALING TECHNOLOGY": "Cell Signaling Technology",
    "BECKMAN COULTER INC": "Beckman Coulter",
    "SANTA CRUZ BIOTECHNOLOGY INC": "Santa Cruz Biotechnology",
    "GENERAL STORES": "University General Stores",
    "PLASMIDSAURUS INC": "Plasmidsaurus",
    "USA SCIENTIFIC INC": "USA Scientific",
    "STEMCELL TECHNOLOGIES": "STEMCELL Technologies",
    "JACKSON IMMUNORESEARCH LABS INC": "Jackson ImmunoResearch",
    "ACROBIOSYSTEMS INC": "ACROBiosystems",
    "ABCAM INC": "Abcam",
    "SCILOGEX LLC": "Scilogex",
    "BIO-TECHNE SALES CORPORATION": "Bio-Techne (R&D Systems)",
    "INTEGRATED DNA TECHNOLOGIES INC": "Integrated DNA Technologies (IDT)",
    "AZENTA US INC": "Azenta (Genewiz)",
    "ADDGENE": "Addgene",
    "BECTON DICKINSON-BD BIO/ BARD PERIPHERAL": "BD Biosciences",
    "AMERICAN TYPE CULTURE COLLECTION (ATCC)": "ATCC",
    "POLYSCIENCES INC": "Polysciences",
    "STAPLES ADVANTAGE, BUSINESS INTERIORS": "Staples",
    "SONY BIOTECHNOLOGY INC": "Sony Biotechnology",
    "SINO BIOLOGICAL US INC": "Sino Biological",
    "OFFICE DEPOT": "Office Depot",
    "GSL BIOTECH LLC DBA SNAPGENE": "SnapGene (GSL Biotech)",
    "TAKARA SCHEID": "Takara Bio USA",
    "AGILENT TECHNOLOGIES INC": "Agilent Technologies",
    "GENSCRIPT USA INCORPORATED": "GenScript",
    "QIAGEN INC": "Qiagen",
    "MEDCHEMEXPRESS LLC": "MedChemExpress",
    "ZYMO RESEARCH CORPORATION": "Zymo Research",
    "KYFORA BIO LLC": "Kyfora Bio",
    "R&D SYSTEMS INC": "R&D Systems (Bio-Techne)",
    "CORNING INC": "Corning",
    "BIO-RAD ABD SEROTEC INC": "Bio-Rad",
    "MILTENYI BIOTEC INC": "Miltenyi Biotec",
    "RAYBIOTECH INC": "RayBiotech",
    "INVIVOGEN": "InvivoGen",
    "TWIST BIOSCIENCE CORPORATION": "Twist Bioscience",
}

BAD_MANUFACTURERS: set[str] = {"Janitorial Supplies", "Unknown", "National", ""}

SUPPLIER_IS_MANUFACTURER: set[str] = {
    "BioLegend", "Takara Bio USA", "Cell Signaling Technology",
    "STEMCELL Technologies", "Jackson ImmunoResearch", "ACROBiosystems",
    "Abcam", "Bio-Techne (R&D Systems)", "Addgene", "BD Biosciences",
    "ATCC", "Polysciences", "Sino Biological", "GenScript", "Qiagen",
    "MedChemExpress", "Zymo Research", "Kyfora Bio",
    "R&D Systems (Bio-Techne)", "Bio-Rad", "Miltenyi Biotec", "RayBiotech",
    "InvivoGen", "Twist Bioscience", "New England Biolabs", "Plasmidsaurus",
    "Beckman Coulter", "Santa Cruz Biotechnology", "Sony Biotechnology",
    "Integrated DNA Technologies (IDT)", "Azenta (Genewiz)",
    "Agilent Technologies", "Sigma-Aldrich (MilliporeSigma)",
    "Genesee Scientific", "USA Scientific", "Scilogex", "Corning",
    "SnapGene (GSL Biotech)", "Thermo Fisher Scientific",
    "Fisher Scientific",
}

MANUFACTURER_NAME_MAP: dict[str, str] = {
    "BD": "BD (Becton Dickinson)",
    "SIGMA": "Sigma-Aldrich",
    "SIGALD": "Sigma-Aldrich",
    "ALDRICH": "Sigma-Aldrich",
    "SIAL": "Sigma-Aldrich",
    "VWR": "VWR International",
    "MEDLINE": "Medline",
    "Thermo Scientific": "Thermo Fisher Scientific",
    "ROCHE": "Roche",
    "GLOBE SCIENTIFIC INC": "Globe Scientific",
    "EISCO": "EISCO Scientific",
    "EISCO SCIENTIFIC LLC": "EISCO Scientific",
    "KIMBERLY-CLARK CORP (WIPERS)": "Kimberly-Clark",
    "KIMBERLY-CLARK": "Kimberly-Clark",
    "KIMBERLY CLARK GLOBAL SALES LLC": "Kimberly-Clark",
    "BEMIS COMPANY, INC.": "Bemis (Parafilm)",
    "CELLTREAT Scientific Products": "CellTreat",
    "Pepro Tech Inc": "PeproTech (Thermo Fisher)",
    "TAKARA BIO USA INC MS": "Takara Bio",
    "Stemcell Technologies Inc": "STEMCELL Technologies",
    "MP BIOMEDICALS (FKA ICN BIOMED": "MP Biomedicals",
    "MilliporeSigma": "Sigma-Aldrich",
    "MTC BIO, INC.": "MTC Bio",
    "GREINER BIO-ONE": "Greiner Bio-One",
    "QUALITY BIOLOGICAL, INC.": "Quality Biological",
    "HAUSSER SCIENTIFIC": "Hausser Scientific",
    "ELECTRONIC INSTRUMENTATION": "Electronic Instrumentation",
    "BIOSEAL": "BioSeal",
    "Decon Laboratories, Inc.": "Decon Labs",
    "Advanced Biomatrix": "Advanced BioMatrix",
    "Chem Impex International, Inc.": "Chem-Impex International",
    "Invivogen": "InvivoGen",
    "RECKITT BENCKISER, LLC": "Reckitt Benckiser",
    "Rubbermaid Commercial Products": "Rubbermaid",
    "PYREX": "Pyrex (Corning)",
    "IBI": "IBI Scientific",
    "TISCH T 703791940394": "Tisch Scientific",
    "Cardinal": "Cardinal Health",
    "Dixon Valve & Coupling": "Dixon Valve",
    "Bel-Art Products, a Part of SP": "Bel-Art (SP Industries)",
}

# Maps converter's (top, sub) classification onto the live flat category names
# present in production. Anything not mapped falls through to the converter's
# sub-category name, which gets created on first encounter.
LIVE_CATEGORY_MAP: dict[str, str] = {
    # Reagents
    "Flow Cytometry Antibodies & Dyes": "Flow Cytometry Antibodies & Dyes",
    "Antibodies": "Functional Antibodies",
    "Cell Isolation & Separation": "Cell Activation, Isolation & Beads",
    "Cell Culture Media & Supplements": "Cell Culture Media & Supplements",
    "Cytokines & Growth Factors": "Recombinant Proteins & Cytokines",
    "Enzymes & Molecular Biology": "Molecular Biology Reagents",
    "Molecular Biology Reagents": "Molecular Biology Reagents",
    "Assay Kits": "Cell Viability & Assay Kits",
    "Beads & Magnetic Separation": "Cell Activation, Isolation & Beads",
    "Stains & Dyes": "Cell Viability & Assay Kits",
    # Consumables
    "Pipette Tips": "Tubes, Plates & Consumables",
    "Cell Culture Plasticware": "Cell Culture Plasticware",
    "Cryogenic Storage": "Tubes, Plates & Consumables",
    "Tubes & Plates": "Tubes, Plates & Consumables",
    "Filters & Filtration": "Filters & Filtration",
    "Syringes & Needles": "Syringes & Needles",
    "Lab Supplies & Accessories": "Lab Supplies & Accessories",
    # Safety/Cleaning
    "PPE & Gloves": "PPE, Safety & Cleaning",
    "Cleaning Supplies": "PPE, Safety & Cleaning",
    # Equipment
    "Lab Equipment": "Equipment & Instruments",
    "Pipettes & Dispensers": "Pipettes & Dispensers",
    # Chemicals
    "Laboratory Chemicals": "Laboratory Chemicals & Buffers",
    "Buffers & Solutions": "Laboratory Chemicals & Buffers",
    # Office/General
    "Office Supplies": "Office Supplies",
    "General Supplies": "Office Supplies",
}

# IPN prefix per converter top-level category
IPN_PREFIX: dict[str, str] = {
    "Reagents": "REA",
    "Consumables": "CON",
    "Equipment": "EQP",
    "Chemicals": "CHM",
    "Safety/Cleaning": "SAF",
    "Office/General": "OFF",
}

UOM_MAP: dict[str, str] = {
    "EA": "Each", "1/EA": "Each", "6/EA": "Pack of 6",
    "100/EA": "Pack of 100", "CS": "Case", "BX": "Box",
    "PK": "Pack", "CT": "Carton", "UN": "Unit",
}

# Sentinel names — presence of any of these means it's a real
# full-export CSV (not the legacy reference,supplier,... format).
PO_CSV_SENTINEL_COLUMNS: set[str] = {
    "PO #", "Supplier Name", "Product Description", "SKU/Catalog #",
}


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------


def decode_csv_bytes(content: bytes) -> str:
    """Decode CSV bytes — try UTF-8 then fall back to cp1252 (Windows/Excel)."""
    try:
        return content.decode("utf-8-sig")
    except UnicodeDecodeError:
        return content.decode("cp1252")


def is_po_csv_format(fieldnames: list[str] | None) -> bool:
    if not fieldnames:
        return False
    return any(name in PO_CSV_SENTINEL_COLUMNS for name in fieldnames)


def clean_supplier_name(raw: str) -> str:
    raw = (raw or "").strip()
    return SUPPLIER_NAME_MAP.get(raw, raw)


def clean_manufacturer(mfr_raw: str, clean_supplier: str) -> str:
    mfr = (mfr_raw or "").strip()
    if not mfr or mfr in BAD_MANUFACTURERS:
        if clean_supplier in SUPPLIER_IS_MANUFACTURER:
            return clean_supplier
        return ""
    return MANUFACTURER_NAME_MAP.get(mfr, mfr)


def clean_description(desc: str) -> str:
    if not desc:
        return "Unknown Product"
    parts = [p.strip() for p in desc.split(",")]
    if len(parts) == 2 and parts[0].lower() == parts[1].lower():
        desc = parts[0]
    desc = re.sub(r"^\([^)]+\)\s*", "", desc)
    desc = desc.replace("�", "").replace("â€™", "'")
    desc = re.sub(r"\s+", " ", desc).strip()
    if desc and desc == desc.upper():
        desc = desc.title()
    return desc


def parse_price(s: str) -> Decimal:
    if not s:
        return Decimal("0")
    try:
        return Decimal(s.replace(",", "").replace("$", "").strip())
    except Exception:
        return Decimal("0")


def parse_quantity(s: str) -> int:
    if not s:
        return 0
    try:
        return int(float(s.replace(",", "").strip()))
    except (ValueError, TypeError):
        return 0


def parse_us_date(s: str) -> datetime | None:
    """Parse 'M/D/YYYY' common in PO exports."""
    if not s:
        return None
    try:
        return datetime.strptime(s.strip(), "%m/%d/%Y")
    except ValueError:
        return None


def normalize_uom(uom: str) -> str:
    if not uom:
        return "Each"
    u = uom.strip().upper()
    if "/" in u and u not in UOM_MAP:
        return "Each"
    return UOM_MAP.get(u, uom.strip())


def map_status(line_status: str) -> str:
    s = (line_status or "").strip().lower()
    if s == "approved":
        return "complete"
    if s == "cancelled":
        return "cancelled"
    return "pending"


def classify_product(row: dict, clean_supplier: str) -> tuple[str, str]:
    """Return (top_category, sub_category). Mirrors the converter's heuristics."""
    desc = (row.get("Product Description") or "").lower()
    cat1 = (row.get("Category Level 1") or "").lower()
    cat2 = (row.get("Category Level 2") or "").lower()
    supplier = clean_supplier.lower()

    antibody_kw = ["antibody", "antibodies", "anti-human", "anti-mouse",
                   "anti-rat", "isotype control", "conjugate", "ultra-leaf",
                   "brilliant violet", "apc", "pe/cy", "fitc", "percp",
                   "alexa fluor", "pacific blue", "zombie"]
    if any(kw in desc for kw in antibody_kw):
        if any(t in desc for t in ("conjugat", "brilliant violet", "apc",
                                    "pe/", "fitc", "percp", "alexa",
                                    "pacific blue", "zombie", "viability")):
            return ("Reagents", "Flow Cytometry Antibodies & Dyes")
        return ("Reagents", "Antibodies")

    if "panel" in desc and ("color" in desc or "flow" in desc):
        return ("Reagents", "Flow Cytometry Antibodies & Dyes")
    if "compensation bead" in desc or "compbead" in desc:
        return ("Reagents", "Flow Cytometry Antibodies & Dyes")

    if any(t in desc for t in ("isolation kit", "mojosort", "easysep",
                                "cell separation", "selection kit")):
        return ("Reagents", "Cell Isolation & Separation")

    media_kw = ["medium", "media", "rpmi", "dmem", "imdm", "x-vivo",
                "immunocult", "stemspan", "fbs", "fetal bovine", "serum",
                "supplement", "pen strep", "penicillin", "streptomycin",
                "glutamax", "l-glutamine", "hepes", "sodium pyruvate",
                "mem non-essential", "2-mercaptoethanol", "beta-mercapto"]
    if any(kw in desc for kw in media_kw):
        return ("Reagents", "Cell Culture Media & Supplements")

    cytokine_kw = ["cytokine", "interleukin", "il-", "ifn-", "tnf",
                   "growth factor", "recombinant human", "recombinant mouse",
                   "gm-csf", "tgf", "peprotech", "pepro tech"]
    if any(kw in desc for kw in cytokine_kw):
        return ("Reagents", "Cytokines & Growth Factors")

    enzyme_kw = ["enzyme", "polymerase", "ligase", "nuclease", "protease",
                 "dnase", "rnase", "trypsin", "collagenase", "restriction",
                 "hifi", "phusion", "taq", "reverse transcriptase",
                 "recombinase", "cas9", "cas12"]
    if any(kw in desc for kw in enzyme_kw) or "new england biolabs" in supplier:
        if "new england biolabs" in supplier:
            if "marker" in desc or "ladder" in desc or "buffer" in desc:
                return ("Reagents", "Molecular Biology Reagents")
            return ("Reagents", "Enzymes & Molecular Biology")
        return ("Reagents", "Enzymes & Molecular Biology")

    molbio_kw = ["pcr", "primer", "oligonucleotide", "dna ", "rna ",
                 "plasmid", "vector", "cloning", "ligation", "gibson",
                 "transformation", "competent cell", "gel extraction",
                 "miniprep", "maxiprep", "midiprep", "purification kit",
                 "sequencing", "nucleotide", "dntp", "buffer",
                 "agarose", "gel loading", "ladder", "marker",
                 "lenti-x", "lentiviral", "retroviral", "viral",
                 "transfection", "lipofectamine", "transduction"]
    if any(kw in desc for kw in molbio_kw):
        return ("Reagents", "Molecular Biology Reagents")

    if any(t in desc for t in ("elisa", "assay kit", "detection kit",
                                "quantification", "titer kit", "luminex",
                                "multiplex")):
        return ("Reagents", "Assay Kits")

    if "dynabead" in desc or "magnetic bead" in desc or "streptavidin" in desc:
        return ("Reagents", "Beads & Magnetic Separation")

    stain_kw = ["stain", "dye", "trypan blue", "propidium iodide",
                "hoechst", "dapi", "sytox", "calcein", "cfse",
                "cell trace", "celltrace"]
    if any(kw in desc for kw in stain_kw):
        return ("Reagents", "Stains & Dyes")

    chem_kw = ["sodium chloride", "ethanol", "methanol", "isopropanol",
               "dmso", "formaldehyde", "paraformaldehyde", "pfa",
               "hydrochloric", "sulfuric", "acetic acid", "sodium hydroxide",
               "edta", "tris", "glycerol", "glycine", "sds",
               "polyethylenimine", "pei", "pbs", "phosphate buffered"]
    if any(kw in desc for kw in chem_kw) or (row.get("CAS #") or "").strip():
        if (row.get("CAS #") or "").strip():
            return ("Chemicals", "Laboratory Chemicals")
        return ("Chemicals", "Buffers & Solutions")

    if "biolegend" in supplier or "cell signaling" in supplier:
        return ("Reagents", "Antibodies")

    pipette_kw = ["pipet", "pipette", "tip ", "tips ", "tipack",
                  "filter tip", "repeating pipette", "repeater", "serological"]
    if any(kw in desc for kw in pipette_kw):
        if "tip" in desc or "tipack" in desc:
            return ("Consumables", "Pipette Tips")
        return ("Equipment", "Pipettes & Dispensers")

    plastic_kw = ["tube", "flask", "plate", "dish", "well plate",
                  "microplate", "centrifuge tube", "conical",
                  "eppendorf", "microcentrifuge", "cryovial",
                  "cryogenic", "cell culture", "tissue culture",
                  "reservoir", "stripette"]
    if any(kw in desc for kw in plastic_kw):
        if any(t in desc for t in ("cell culture", "tissue culture", "flask", "dish")):
            return ("Consumables", "Cell Culture Plasticware")
        if "cryo" in desc:
            return ("Consumables", "Cryogenic Storage")
        return ("Consumables", "Tubes & Plates")

    if any(t in desc for t in ("filter", "filtration", "syringe filter",
                                "steriflip", "steritop", "bottle-top",
                                "vacuum filter")):
        return ("Consumables", "Filters & Filtration")

    if "syringe" in desc or "needle" in desc or "luer" in desc:
        return ("Consumables", "Syringes & Needles")

    if any(t in desc for t in ("glove", "ppe", "safety glass", "goggles",
                                "face shield", "lab coat", "shoe cover",
                                "mask ", "respirator")):
        return ("Safety/Cleaning", "PPE & Gloves")

    clean_kw = ["bleach", "ethanol", "disinfect", "sanitiz", "wipe",
                "cleaner", "cleaning", "soap", "detergent", "decontam",
                "lysol", "spray", "mop", "broom", "trash bag",
                "garbage bag", "paper towel"]
    if any(kw in desc for kw in clean_kw):
        return ("Safety/Cleaning", "Cleaning Supplies")

    equip_kw = ["incubator", "centrifuge", "microscope", "vortex",
                "water bath", "heat block", "thermocycler", "pcr machine",
                "electrophoresis", "power supply", "freezer", "refrigerator",
                "balance", "scale", "timer", "thermometer", "ph meter",
                "spectrophotometer", "hood", "biosafety cabinet",
                "hemocytometer", "counting chamber"]
    if any(kw in desc for kw in equip_kw):
        return ("Equipment", "Lab Equipment")

    supply_kw = ["tape", "marker", "label", "pen ", "pens ", "sharpie",
                 "parafilm", "aluminum foil", "kimwipe", "kimtech",
                 "wiper", "absorbent pad"]
    if any(kw in desc for kw in supply_kw):
        return ("Consumables", "Lab Supplies & Accessories")

    office_kw = ["binder", "folder", "notebook", "notepad", "sticky note",
                 "post-it", "stapler", "staples", "paper clip", "scissor",
                 "calculator", "desk", "organizer", "pen holder",
                 "whiteboard", "dry erase", "expo"]
    if any(kw in desc for kw in office_kw):
        return ("Office/General", "Office Supplies")

    if "cleaning" in cat1 or "cleaning" in cat2 or "janitorial" in cat2:
        return ("Safety/Cleaning", "Cleaning Supplies")
    if "safety" in cat1 or "safety" in cat2 or "protection" in cat2:
        return ("Safety/Cleaning", "PPE & Gloves")
    if "office" in cat1 or "paper" in cat1:
        return ("Office/General", "Office Supplies")
    if "laboratory" in cat1:
        if "supplies" in cat2 or "fixture" in cat2:
            return ("Consumables", "Lab Supplies & Accessories")
        if "equipment" in cat2 or "instrument" in cat2:
            return ("Equipment", "Lab Equipment")
        return ("Consumables", "Lab Supplies & Accessories")
    if "chemical" in cat1:
        return ("Chemicals", "Laboratory Chemicals")
    if "drug" in cat1 or "pharmaceutical" in cat1:
        return ("Chemicals", "Laboratory Chemicals")

    if "amazon" in supplier:
        return ("Office/General", "General Supplies")

    return ("Office/General", "General Supplies")


# ---------------------------------------------------------------------------
# Result type
# ---------------------------------------------------------------------------


@dataclass
class PoCsvImportResult:
    rows_processed: int = 0
    rows_skipped: int = 0
    suppliers_created: int = 0
    categories_created: int = 0
    parts_created: int = 0
    supplier_parts_created: int = 0
    purchase_orders_created: int = 0
    purchase_orders_skipped: int = 0
    po_lines_created: int = 0
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "rows_processed": self.rows_processed,
            "rows_skipped": self.rows_skipped,
            "suppliers_created": self.suppliers_created,
            "categories_created": self.categories_created,
            "parts_created": self.parts_created,
            "supplier_parts_created": self.supplier_parts_created,
            "purchase_orders_created": self.purchase_orders_created,
            "purchase_orders_skipped": self.purchase_orders_skipped,
            "po_lines_created": self.po_lines_created,
            "errors": self.errors,
        }


# ---------------------------------------------------------------------------
# Importer
# ---------------------------------------------------------------------------


class PoCsvImporter:
    """Imports full-export PO CSVs into the system idempotently."""

    def __init__(
        self,
        purchase_repo: PurchaseRepository,
        inventory_repo: InventoryRepository,
        actor: str = "po-csv-import",
    ):
        self._purchase = purchase_repo
        self._inventory = inventory_repo
        self._actor = actor

    async def run(self, csv_content: str) -> PoCsvImportResult:
        result = PoCsvImportResult()

        reader = csv.DictReader(io.StringIO(csv_content))
        rows = list(reader)
        result.rows_processed = len(rows)

        if not rows:
            return result

        # Pre-load existing state for fast lookups -----------------------
        suppliers_by_name: dict[str, Supplier] = {
            s.name: s for s in await self._purchase.list_suppliers(include_archived=True)
        }
        categories_by_name: dict[str, Category] = {
            c.name: c for c in await self._inventory.list_categories(include_all=True)
        }
        # Build (sku, supplier_id) -> SupplierPart for every supplier we've
        # touched. Lazy-loaded per supplier as we encounter them.
        supplier_parts_by_key: dict[tuple[str, UUID], SupplierPart] = {}
        for supplier in suppliers_by_name.values():
            for sp in await self._purchase.get_supplier_parts(supplier.id):
                supplier_parts_by_key[(sp.sku, sp.supplier_id)] = sp

        # part_id -> Part (so we can fetch by id when we already know it
        # via supplier_parts)
        existing_parts: dict[UUID, Part] = {}
        all_parts_seen: list[Part] = []
        cursor: str | None = None
        while True:
            parts, cursor = await self._inventory.list_parts(
                include_archived=True, cursor=cursor, limit=200
            )
            all_parts_seen.extend(parts)
            if not cursor:
                break
        for p in all_parts_seen:
            existing_parts[p.id] = p

        # Compute next IPN counters per prefix from existing parts.
        ipn_counters: dict[str, int] = defaultdict(int)
        ipn_re = re.compile(r"^([A-Z]+)-(\d+)$")
        for p in all_parts_seen:
            m = ipn_re.match(p.ipn or "")
            if m:
                prefix, num = m.group(1), int(m.group(2))
                if num > ipn_counters[prefix]:
                    ipn_counters[prefix] = num

        # Track PO numbers we've already emitted in this run to dedupe
        # within the file (an export has many lines per PO #).
        existing_po_refs: set[str] = set()
        for s in suppliers_by_name.values():
            orders, _ = await self._purchase.list_purchase_orders(
                supplier_id=s.id, limit=10000
            )
            for o in orders:
                if o.reference:
                    existing_po_refs.add(o.reference)

        po_created_in_run: dict[str, PurchaseOrder] = {}
        # POs skipped because they already existed before this run — count
        # each unique PO # once even though it spans many CSV rows.
        po_skipped_seen: set[str] = set()

        # Walk every row -----------------------------------------------------
        for row in rows:
            try:
                await self._process_row(
                    row,
                    suppliers_by_name=suppliers_by_name,
                    categories_by_name=categories_by_name,
                    supplier_parts_by_key=supplier_parts_by_key,
                    existing_parts=existing_parts,
                    ipn_counters=ipn_counters,
                    existing_po_refs=existing_po_refs,
                    po_created_in_run=po_created_in_run,
                    po_skipped_seen=po_skipped_seen,
                    result=result,
                )
            except Exception as exc:  # noqa: BLE001
                # Don't let a single bad row kill the whole import.
                result.rows_skipped += 1
                result.errors.append(
                    f"row PO#{row.get('PO #', '?')} L{row.get('PO Line #', '?')}: {exc}"
                )

        return result

    async def _process_row(
        self,
        row: dict,
        *,
        suppliers_by_name: dict[str, Supplier],
        categories_by_name: dict[str, Category],
        supplier_parts_by_key: dict[tuple[str, UUID], SupplierPart],
        existing_parts: dict[UUID, Part],
        ipn_counters: dict[str, int],
        existing_po_refs: set[str],
        po_created_in_run: dict[str, PurchaseOrder],
        po_skipped_seen: set[str],
        result: PoCsvImportResult,
    ) -> None:
        po_number = (row.get("PO #") or "").strip()
        if not po_number:
            result.rows_skipped += 1
            return

        # Skip the entire PO if it already existed before this import — we
        # don't want to add new lines onto an existing PO and confuse counts.
        already_in_db = po_number in existing_po_refs
        if already_in_db and po_number not in po_created_in_run:
            if po_number not in po_skipped_seen:
                result.purchase_orders_skipped += 1
                po_skipped_seen.add(po_number)
            result.rows_skipped += 1
            return

        # Resolve supplier ----------------------------------------------------
        clean_supplier = clean_supplier_name(row.get("Supplier Name", ""))
        if not clean_supplier:
            result.rows_skipped += 1
            return

        supplier = suppliers_by_name.get(clean_supplier)
        if supplier is None:
            supplier = Supplier(
                name=clean_supplier,
                description=(
                    f"Supplier ID: {row.get('Supplier ID', '')}; "
                    f"Number: {row.get('Supplier Number', '')}"
                ).strip(),
                phone=("" if (row.get("Supplier Phone") or "").strip()
                        in ("", "+1 000-000-0000") else row["Supplier Phone"].strip()),
                created_by=self._actor,
                updated_by=self._actor,
            )
            supplier = await self._purchase.create_supplier(supplier)
            suppliers_by_name[clean_supplier] = supplier
            result.suppliers_created += 1

        # Resolve category ---------------------------------------------------
        top_cat, sub_cat = classify_product(row, clean_supplier)
        live_cat_name = LIVE_CATEGORY_MAP.get(sub_cat, sub_cat)
        category = categories_by_name.get(live_cat_name)
        if category is None:
            category = Category(
                name=live_cat_name,
                description=f"Auto-created from PO CSV import (top: {top_cat})",
                created_by=self._actor,
                updated_by=self._actor,
            )
            category = await self._inventory.create_category(category)
            categories_by_name[live_cat_name] = category
            result.categories_created += 1

        # Resolve / create part via supplier-part match ----------------------
        sku = (row.get("SKU/Catalog #") or "").strip()
        if not sku:
            line_no = (row.get("PO Line #") or "").strip() or "X"
            sku = f"NOSKU-{po_number}-L{line_no}"

        sp_key = (sku, supplier.id)
        supplier_part = supplier_parts_by_key.get(sp_key)
        unit_price = parse_price(row.get("Unit Price", ""))
        desc = row.get("Product Description", "")
        mfr_clean = clean_manufacturer(row.get("Manufacturer", ""), clean_supplier)
        mpn = (row.get("Mfr Catalog #") or "").strip()
        uom = normalize_uom(row.get("Amount/UOM & UOM", ""))
        cas = (row.get("CAS #") or "").strip()

        if supplier_part is None:
            # Need to create a Part first.
            prefix = IPN_PREFIX.get(top_cat, "GEN")
            ipn_counters[prefix] += 1
            ipn = f"{prefix}-{ipn_counters[prefix]:04d}"
            part_name = clean_description(desc)
            notes_parts: list[str] = []
            if cas:
                notes_parts.append(f"CAS: {cas}")
            size = (row.get("Product Size") or "").strip()
            if size:
                notes_parts.append(f"Size: {size}")
            part = Part(
                ipn=ipn,
                name=part_name,
                description=part_name,
                category_id=category.id,
                units=uom,
                cas_number=cas or None,
                notes="; ".join(notes_parts),
                created_by=self._actor,
                updated_by=self._actor,
            )
            part = await self._inventory.create_part(part)
            existing_parts[part.id] = part
            result.parts_created += 1

            supplier_part = SupplierPart(
                part_id=part.id,
                supplier_id=supplier.id,
                sku=sku,
                manufacturer=mfr_clean,
                mpn=mpn,
                price=unit_price,
                pack_size=uom,
                note="Imported from PO CSV",
                created_by=self._actor,
                updated_by=self._actor,
            )
            supplier_part = await self._purchase.create_supplier_part(supplier_part)
            supplier_parts_by_key[sp_key] = supplier_part
            result.supplier_parts_created += 1

        part_id = supplier_part.part_id

        # Get or create the PO header (idempotent for this run) --------------
        po = po_created_in_run.get(po_number)
        if po is None:
            po = PurchaseOrder(
                supplier_id=supplier.id,
                reference=po_number,
                order_date=parse_us_date(row.get("Creation Date", "")),
                status=map_status(row.get("Line Status", "")),
                notes=(f"PO ID: {row.get('PO ID', '')}").strip(),
                created_by=self._actor,
                updated_by=self._actor,
            )
            po = await self._purchase.create_purchase_order(po)
            po_created_in_run[po_number] = po
            existing_po_refs.add(po_number)
            result.purchase_orders_created += 1

        # Create the line ---------------------------------------------------
        qty = parse_quantity(row.get("Quantity", "1"))
        qty_received = parse_quantity(row.get("Qty Net Received", "0"))
        line_notes_parts: list[str] = []
        if (ls := (row.get("Line Status") or "").strip()):
            line_notes_parts.append(f"Status: {ls}")
        if (rs := (row.get("Receive Status") or "").strip()) and rs.lower() != "none":
            line_notes_parts.append(f"Received: {rs}")
        if (inv := (row.get("Invoice Status") or "").strip()) and inv.lower() != "none":
            line_notes_parts.append(f"Invoiced: {inv}")

        line = POLine(
            purchase_order_id=po.id,
            part_id=part_id,
            quantity=qty,
            price=unit_price,
            received=qty_received,
            notes="; ".join(line_notes_parts),
            created_by=self._actor,
            updated_by=self._actor,
        )
        await self._purchase.create_po_line(line)
        result.po_lines_created += 1
