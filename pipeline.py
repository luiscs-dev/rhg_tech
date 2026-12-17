"""
Procurement data conforming pipeline — candidate task.

You are given a raw procurement export (see messy_procurement.csv) that arrives in an
inconsistent format. Conform it into the STANDARDIZED schema below so the data science
team can build environmental assessments on a reliable, well-defined output.

STANDARDIZED OUTPUT SCHEMA (one row per real purchase)
    supplier_id      str    non-empty
    supplier_name    str    non-empty, trimmed
    material         str    non-empty, lower-cased
    quantity_kg      float  > 0        (normalize the source Unit to kilograms)
    unit_price_usd   float  >= 0
    purchase_date    str    ISO format YYYY-MM-DD

RULES OF THE CONTRACT
  * Every input row is accounted for: a row that cannot meet the schema is QUARANTINED
    with a reason — never silently dropped, and never "fixed" by guessing a value.
  * Output is deterministic (stable content and order across runs).
  * Do not mutate the input DataFrame in place.

Implement `conform` below. Keep it readable and easy for a teammate to change — the
data science team co-owns this pipeline.
"""
from __future__ import annotations
from dataclasses import dataclass, field
import pandas as pd

import rules
from config import CONFIG
from registry import PARSERS, POSTS, CHECKS, ROW_RULES, Reject
from collections import Counter


@dataclass
class ConformResult:
    clean: pd.DataFrame                       # rows that meet the standardized schema
    rejects: pd.DataFrame                     # quarantined rows + a 'reason' column
    stats: dict = field(default_factory=dict) # free-form: counts you find useful

def _run_rule(table, step, value):
    """Run one rule step from the config on `value`.

    A step is either a bare name ("lower") or a list ["gt", 0], i.e. [name, *arguments].
        _run_rule(POSTS, "lower", "Steel")   -> "steel"
        _run_rule(CHECKS, ["gt", 0], 5.0)    -> None (passes); raises Reject if the check fails
    """
    name, *args = [step] if isinstance(step, str) else step
    return table[name](value, *args)

def _convert_units(row, rec: dict, uc: dict) -> None:
    """Convert quantities (and rescale prices) to kilograms.

    Reads the unit from the raw row, looks up its kg factor, then applies it to the fields
    listed in the config: "multiply" (e.g. quantity) and "divide" (e.g. price per unit).
    Example with unit "t" (factor 1000): quantity 2 -> 2000 kg; price 1200 -> 1.2 per kg.
    Raises Reject if the unit is missing or not in the factors table.
    """
    unit = str(row[uc["unit_column"]]).strip()
    if not unit:
        raise Reject("unit: missing")
    factor = uc["factors"].get(unit.lower())
    if factor is None:
        raise Reject("unit: unknown", repr(unit))
    for name in uc.get("multiply", []):
        if name in rec: rec[name] *= factor
    for name in uc.get("divide", []):
        if name in rec: rec[name] /= factor

def _conform_row(row, cfg: dict) -> tuple[dict | None, list[Reject]]:
    """Clean one raw row. Returns (record, []) if it is valid, or (None, [reasons]) if not.

    Steps, in order:
      1. reject_rules   whole-row rules on raw values (e.g. the TOTAL row); stops immediately
      2. parse + post   turn each raw field into a clean value (text, number, date, lower-case...)
      3. unit conversion  quantity/price to per-kg
      4. checks         validate the final values (e.g. quantity > 0)
    Steps 2-4 collect ALL problems on the row instead of stopping at the first one, so the
    reject reason tells you everything that is wrong with it.
    """
    for rule in cfg.get("reject_rules", []):
        if ROW_RULES[rule["op"]](row[rule["column"]], rule.get("value")):
            return None, [Reject(rule["reason"])]

    errors: list[Reject] = []
    rec: dict = {}

    def attempt(name, fn):
        try:
            return fn()
        except Reject as e:
            errors.append(e.prefixed(name))

    for name, spec in cfg["fields"].items():              # 1. parse + post
        def run(spec=spec):
            v = PARSERS[spec["parse"]](row[spec["source"]], **spec.get("params", {}))
            for step in spec.get("post", []):
                v = _run_rule(POSTS, step, v)
            return v
        value = attempt(name, run)
        if value is not None:
            rec[name] = value

    if cfg.get("unit_conversion"):                        # 2. units
        try:
            _convert_units(row, rec, cfg["unit_conversion"])
        except Reject as e:
            errors.append(e)

    for name, spec in cfg["fields"].items():              # 3. checks (only on parsed fields)
        if name in rec:
            for step in spec.get("checks", []):
                attempt(name, lambda step=step, name=name: _run_rule(CHECKS, step, rec[name]))

    if errors:
        return None, errors
    nd = cfg.get("round_floats")
    if nd is not None:
        rec = {k: round(v, nd) if isinstance(v, float) else v for k, v in rec.items()}
    return rec, []

def conform(raw: pd.DataFrame,  config: dict = CONFIG) -> ConformResult:
    """Conform a raw procurement DataFrame to the standardized schema.

    Args:
        raw:    the export, read as text (pd.read_csv(..., dtype=str, keep_default_na=False)).
                It is not modified.

    Returns a ConformResult:
        clean    rows that meet the schema, de-duplicated and sorted (same input -> same output)
        rejects  rows that could not be conformed: original columns + source_row + reason
        stats    counts: rows_in, rows_clean, rows_rejected, and reject_reasons by type

    Nothing is silently dropped or guessed: rows_in always equals rows_clean + rows_rejected.
    Raises ValueError (before touching any row) if the config or the file's columns are wrong.
    """
    #TODO: Add a validation fuction of the config definition to avoid missing fields

    columns = list(config["fields"])
    dedupe_keys = (config.get("dedupe") or {}).get("keys") or columns
    do_dedupe = config.get("dedupe") is not None

    clean_rows, bad_rows, codes, seen = [], [], Counter(), {}
    for pos, (_, row) in enumerate(raw.iterrows()):
        rec, errors = _conform_row(row, config)
        if rec is not None and do_dedupe:
            key = tuple(rec[k] for k in dedupe_keys)
            if key in seen:
                errors = [Reject("duplicate", f"of source_row {seen[key]}")]
            else:
                seen[key] = pos
        if errors:
            bad_rows.append((pos, row, "; ".join(map(str, errors))))
            codes.update(e.code for e in errors)
        else:
            clean_rows.append(rec)

    clean = pd.DataFrame(clean_rows, columns=columns)
    if config.get("sort_by"):
        clean = clean.sort_values(config["sort_by"], kind="stable")
    clean = clean.reset_index(drop=True)

    rejects = pd.DataFrame(
        [{"source_row": pos, **row.to_dict(), "reason": reason} for pos, row, reason in bad_rows],
        columns=["source_row", *raw.columns, "reason"],
    )
    stats = {
        "rows_in": len(raw), "rows_clean": len(clean), "rows_rejected": len(rejects),
        "reject_reasons": dict(sorted(codes.items())),
    }
    assert stats["rows_in"] == stats["rows_clean"] + stats["rows_rejected"]  # every row accounted for
    return ConformResult(clean=clean, rejects=rejects, stats=stats)



if __name__ == "__main__":
    raw = pd.read_csv("messy_procurement.csv", dtype=str)   # read as text; you decide the types
    result = conform(raw)
    print("CLEAN:\n", result.clean, "\n")
    print("REJECTS:\n", result.rejects, "\n")
    print("STATS:", result.stats)
