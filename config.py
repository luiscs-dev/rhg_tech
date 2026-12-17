"""
Cleaning rules for the procurement export.

Edit this if new fields or rules are needed.

Per-row pipeline:  

reject_rules -> parse (+post) each field -> unit_conversion -> checks -> dedupe -> sort

Anything that fails is sent to `rejects` with a reason.
"""

CONFIG = {
    # Whole-row rules evaluated on RAW values first. ops: equals, matches (regex), is_empty
    "reject_rules": [
        {"column": "Supplier ID", "op": "equals", "value": "TOTAL", "reason": "aggregate row"},
        # {"column": "Supplier Name", "op": "matches", "value": "(?i)^test", "reason": "test record"},
    ],
    # Output schema, in output column order.
    #   source : raw column      
    #   parse  : registered parser (+ "params")
    #   post   : steps after parsing, e.g. "lower" or ["map", {"a": "b"}]
    #   checks : validations on the final value, e.g. ["gt", 0] or ["regex", "^SUP-\\d{3}$"]
    "fields": {
        "supplier_id": {
            "source": "Supplier ID",
            "parse": "text",   
            "checks": [["non_empty"]]
        },
        "supplier_name": {
            "source": "Supplier Name",
            "parse": "text",   
            "checks": [["non_empty"]]
        },
        "material": {
            "source": "Material", 
            "parse": "text",   
            "post": ["lower"],
            "checks": [["non_empty"]]
        },
        "quantity_kg": {
            "source": "Quantity",
            "parse": "number", 
            "checks": [["gt", 0]]
        },
        "unit_price_usd": {
            "source": "Unit Price",
            "parse": "number", 
            "checks": [["ge", 0]]
        },
        "purchase_date": {
            "source": "Purchase Date",
            "parse": "date",
            "params": {
                "formats": ["%Y-%m-%d", "%Y/%m/%d", "%B %d %Y", "%b %d %Y", "%d/%m/%Y"],
                "ambiguous_formats": [],
            }}
    },
    # Convert quantity (and rescale price) using the unit column.
    "unit_conversion": {
        "unit_column": "Unit",
        "factors": {"kg": 1, "g": 0.001, "t": 1000, "tonne": 1000, "tonnes": 1000, "KG": 1,},
        "multiply": ["quantity_kg"],      # value * kg_per_unit
        "divide": ["unit_price_usd"],     # price per source unit -> price per kg
    },
    "dedupe": {"keys": None},   # None = all output fields; or a list of field names. First row wins.
    "sort_by": ["purchase_date", "supplier_id", "material"],
    "round_floats": 6,
}