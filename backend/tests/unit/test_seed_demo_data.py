from __future__ import annotations

import importlib

def test_seed_module_exposes_entrypoints():
    mod = importlib.import_module("scripts.seed_demo_data")
    assert hasattr(mod, "seed")          # async def seed(reset: bool = False)
    assert hasattr(mod, "_truncate_all")

def test_no_real_lab_identifiers_in_source():
    import pathlib
    src = pathlib.Path("scripts/seed_demo_data.py").read_text()
    for banned in ("Lovelace", "Turing", "Hopper", "Johnson"):
        assert banned not in src, f"demo seed must not reference {banned}"
