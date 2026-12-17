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
