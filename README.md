# Procurement Data Conforming Pipeline

Reproducible pipeline that conforms raw procurement exports (`messy_procurement.csv`) into a standardized, deterministic schema while quarantining invalid or duplicate rows into `rejects` with explicit reasons—never silently dropping or guessing values.

## Quickstart

All tasks use a local `.venv` virtual environment and pinned dependencies in `requirements.txt`.

```bash
make install   # Create .venv and install pinned dependencies
make test      # Run the test suite (pytest -q)
make run       # Run pipeline.py against messy_procurement.csv
make clean     # Remove .venv and Python/pytest caches
```

Run `make` or `make help` to list all targets.

## Customizing Rules & Field Names with `config.py`

Data scientists can adjust column mappings, cleaning steps, validation thresholds, unit conversions, and row-rejection rules directly in `config.py` (`CONFIG`) without modifying `pipeline.py` or `registry.py`.

Every row flows through `CONFIG` in this order:

```text
reject_rules -> parse (+ post) per field -> unit_conversion -> checks -> dedupe -> sort_by
```

### 1. Renaming Output Columns or Source Headers

Under `CONFIG["fields"]`, each dictionary key is the **output column name** (and sets the output column order), while `"source"` is the **raw CSV column name**:

```python
"fields": {
    "vendor_id": {              # renamed output column
        "source": "VendorCode", # updated raw CSV header
        "parse": "text",
        "checks": [["non_empty"]],
    },
    ...
}
```

> **Note:** If you rename an output field that is referenced by `"unit_conversion"` (`"multiply"` / `"divide"`), `"dedupe"` (`"keys"`), or `"sort_by"`, update those field names in `config.py` to match.

### 2. Adding Whole-Row Reject Rules (`reject_rules`)

`reject_rules` run on raw values before field parsing. Supported `"op"` values are `"equals"`, `"matches"` (regex), and `"is_empty"`:

```python
"reject_rules": [
    {"column": "Supplier ID", "op": "equals", "value": "TOTAL", "reason": "aggregate row"},
    {"column": "Supplier Name", "op": "matches", "value": "(?i)^test", "reason": "test record"},
],
```

### 3. Adding Field Transformations (`parse` and `post`) and Validations (`checks`)

Each entry in `CONFIG["fields"]` supports:

- **`parse`** (plus optional **`params`**):
  - `"text"`: trims and collapses repeated whitespace.
  - `"number"`: strips characters (default `"$,"`) and parses as `float`.
  - `"date"`: parses `formats` (and optional `ambiguous_formats`) into ISO `YYYY-MM-DD`.
- **`post`** (ordered list of steps applied after parsing):
  - `"lower"` / `"upper"`
  - `["map", {"alum": "aluminium"}]` — normalize spelling variants or aliases right in `config.py`.
- **`checks`** (list of validations applied after unit conversion; all failing checks on a row are reported):
  - `["non_empty"]`
  - `["gt", limit]`, `["ge", limit]`, `["lt", limit]`
  - `["one_of", ["steel", "polymer", "copper"]]`
  - `["regex", "^SUP-\\d{3}$"]`

Example—enforcing a supplier ID format and mapping material aliases in `config.py`:

```python
"supplier_id": {
    "source": "Supplier ID",
    "parse": "text",
    "checks": [["non_empty"], ["regex", r"^SUP-\d{3}$"]],
},
"material": {
    "source": "Material",
    "parse": "text",
    "post": ["lower", ["map", {"alum": "aluminium"}]],
    "checks": [["non_empty"]],
},
```

### 4. Adding Units (`unit_conversion`)

Add new unit-to-kg multipliers in `CONFIG["unit_conversion"]["factors"]` (keys are matched case-insensitively via `unit.lower()`):

```python
"unit_conversion": {
    "unit_column": "Unit",
    "factors": {"kg": 1, "g": 0.001, "t": 1000, "tonne": 1000, "tonnes": 1000, "lb": 0.45359237},
    "multiply": ["quantity_kg"],
    "divide": ["unit_price_usd"],
},
```

### 5. Deduplication, Sorting, and Rounding

- **`dedupe`**: `{"keys": None}` deduplicates on all output fields (first row wins); pass a list of field names (e.g. `{"keys": ["supplier_id", "purchase_date", "material"]}`) to deduplicate on a subset, or set to `None` to disable.
- **`sort_by`**: list of output field names for deterministic stable sorting.
- **`round_floats`**: decimal precision for float outputs (or `None` to skip rounding).

## Adding Custom Rule Functions (`rules.py`)

If you need a new rule beyond what is already registered, define it in `rules.py` using a decorator from `registry.py`, then reference its name in `config.py` (you do not need to edit `registry.py` or `pipeline.py`):

- `@parser("name")` — `fn(raw_value, **params) -> value` (raise `Reject(code, detail)` on failure)
- `@post_step("name")` — `fn(value, *args) -> new_value`
- `@check("name")` — `fn(value, *args) -> None` (raise `Reject(code, detail)` on failure)
- `@row_rule("name")` — `fn(raw_value, arg) -> bool` (return `True` to reject the row)

## Project Structure

- `config.py` — Declarative `CONFIG` defining field mappings, rules, unit factors, deduplication, and sorting.
- `rules.py` — Registered parsers, post-processing steps, checks, and row rules.
- `registry.py` — Lookup tables, rule decorators, and `Reject` exception.
- `pipeline.py` — Core `conform(raw)` implementation and CLI entry point.
- `test_pipeline.py` — Pytest suite.
- `messy_procurement.csv` — Sample raw procurement export.
- `requirements.txt` — Pinned Python dependencies (`pandas`, `pytest`, and transitive packages).
- `Makefile` — Reproducible `install`, `test`, `run`, and `clean` targets using `.venv`.
