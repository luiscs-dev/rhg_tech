"""
Provided tests. These must pass on the merit of your solution — do not weaken or delete them.
Run with:  pytest -q
Add at least two tests of your own (the module docstring and the task note say which cases).
"""
import pandas as pd
from pipeline import conform

RAW = pd.read_csv("messy_procurement.csv", dtype=str)


def _clean():
    return conform(RAW).clean


def test_every_input_row_is_accounted_for():
    r = conform(RAW)
    # no row vanishes without a trace: clean + rejects together cover every input row
    assert len(r.clean) + len(r.rejects) >= len(RAW)


def test_units_are_normalized_to_kg():
    clean = _clean()
    # GreenPoly bought 2 t -> 2000 kg ; Nord Timber 500000 g -> 500 kg
    poly = clean[clean["supplier_id"] == "SUP-002"]["quantity_kg"].iloc[0]
    timber = clean[clean["supplier_id"] == "SUP-003"]["quantity_kg"].iloc[0]
    assert float(poly) == 2000.0
    assert float(timber) == 500.0


def test_invalid_quantities_are_not_in_clean_output():
    clean = _clean()
    # a negative quantity (SUP-005) and a zero quantity (SUP-007) must not pass as clean
    assert (clean["quantity_kg"].astype(float) > 0).all()


def test_duplicate_row_is_quarantined_once_not_dropped():
    r = conform(RAW)
    # Acme Steel appears twice (source rows 0 and 2) once it is normalized.
    acme = r.clean[(r.clean["supplier_id"] == "SUP-001") & (r.clean["material"] == "steel")]
    assert len(acme) == 1                                    # only the first copy is kept
    dup = r.rejects[r.rejects["source_row"] == 2]
    assert len(dup) == 1                                     # the second copy is quarantined...
    assert "duplicate" in dup["reason"].iloc[0]              # ...with a reason...
    assert "source_row 0" in dup["reason"].iloc[0]           # ...pointing at the row it duplicates
    # nothing is lost or double-counted: every input row lands in exactly one place
    assert len(r.clean) + len(r.rejects) == len(RAW)


def test_unit_conversion_keeps_total_spend_and_handles_case_and_formatting():
    clean = _clean().set_index("supplier_id")
    # price is per source unit, so it must be rescaled to per-kg along with the quantity:
    # 2 t @ 1200/t -> 2000 kg @ 1.20/kg ; 500000 g @ 0.02/g -> 500 kg @ 20/kg
    assert clean.loc["SUP-002", "unit_price_usd"] == 1.2
    assert clean.loc["SUP-003", "unit_price_usd"] == 20.0


def test_total_row_is_rejected_as_aggregate_not_a_purchase():
    r = conform(RAW)
    # The "TOTAL" footer row is not a real purchase: it must not be in clean...
    assert "TOTAL" not in set(r.clean["supplier_id"])
    # ...and it is quarantined with one clear reason, not a pile of unrelated field errors.
    total = r.rejects[r.rejects["Supplier ID"] == "TOTAL"]
    assert len(total) == 1
    assert total["reason"].iloc[0] == "aggregate row"


def test_supplier_id_pattern_is_optional_and_configurable():
    import copy
    from config import CONFIG

    odd = RAW.copy()
    odd.loc[len(odd)] = ["ACME-9", "Odd Id Co", "steel", "10", "kg", "1", "2024-03-12"]

    # Default config does not impose an ID format (the contract only says "non-empty"):
    assert "ACME-9" in set(conform(odd).clean["supplier_id"])

    # A team can switch the pattern on with one config line, no code changes:
    strict = copy.deepcopy(CONFIG)
    strict["fields"]["supplier_id"]["checks"].append(["regex", r"^SUP-\d{3}$"])
    r = conform(odd, strict)
    assert "ACME-9" not in set(r.clean["supplier_id"])
    bad = r.rejects[r.rejects["Supplier ID"] == "ACME-9"]
    assert "supplier_id: must match" in bad["reason"].iloc[0]
    assert set(r.clean["supplier_id"]) == {"SUP-001", "SUP-002", "SUP-004", "SUP-003", "SUP-008"}  # real ones unaffected
