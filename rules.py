"""
All cleaning rules. 

To add one: write a function and put the matching decorator line above it.
config.py refers to rules by the name inside that decorator.

Rule types and their signatures:
    parser    fn(raw_value, **params) -> clean value     (raise Reject if it cannot be read)
    post step fn(value, *args)        -> new value       (runs after the parser)
    check     fn(value, *args)        -> None            (raise Reject if the value is not acceptable)
    row rule  fn(raw_value, arg)      -> True to reject the whole row
"""
from __future__ import annotations

import re
from datetime import datetime

from registry import Reject, parser, post_step, check, row_rule


# ---- Parsers: turn raw text into a clean value -----------------------------------------
@parser("text")
def parse_text(value, **_):
    return " ".join(str(value).split())  # trim and collapse repeated spaces


@parser("number")
def parse_number(value, strip="$,", **_):
    text = str(value).strip()
    for char in strip:
        text = text.replace(char, "")
    try:
        return float(text)
    except ValueError:
        raise Reject("not a number", repr(value)) from None


@parser("date")
def parse_date(value, formats=(), ambiguous_formats=(), **_):
    text = " ".join(str(value).replace(",", " ").split())

    def try_format(fmt):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            return None

    for fmt in formats:
        if (iso := try_format(fmt)):
            return iso
    # Formats like DD/MM vs MM/DD: accept only if every format that fits gives the same date.
    candidates = {iso for fmt in ambiguous_formats if (iso := try_format(fmt))}
    if len(candidates) == 1:
        return candidates.pop()
    if len(candidates) > 1:
        raise Reject("ambiguous date", repr(value))
    raise Reject("unparseable date", repr(value))


# ---- Post steps: adjust a parsed value --------------------------------------------------
@post_step("lower")
def post_lower(value):
    return value.lower()


@post_step("upper")
def post_upper(value):
    return value.upper()


@post_step("map")
def post_map(value, table):
    """Replace values using an explicit table from the config (e.g. spelling variants)."""
    return table.get(value, value)


# ---- Checks: validate a final value -----------------------------------------------------
@check("non_empty")
def check_non_empty(value):
    if value in ("", None):
        raise Reject("empty")


@check("gt")
def check_gt(value, limit):
    if not value > limit:
        raise Reject(f"must be > {limit}", f"got {value}")


@check("ge")
def check_ge(value, limit):
    if not value >= limit:
        raise Reject(f"must be >= {limit}", f"got {value}")


@check("lt")
def check_lt(value, limit):
    if not value < limit:
        raise Reject(f"must be < {limit}", f"got {value}")


@check("one_of")
def check_one_of(value, allowed):
    if value not in allowed:
        raise Reject("not an allowed value", repr(value))


@check("regex")
def check_regex(value, pattern):
    if not re.search(pattern, str(value)):
        raise Reject(f"must match {pattern}", repr(value))


# ---- Row rules: reject a whole row based on a raw column ---------------------------------
@row_rule("equals")
def rowrule_equals(value, expected):
    return str(value).strip() == expected


@row_rule("matches")
def rowrule_matches(value, pattern):
    return re.search(pattern, str(value)) is not None


@row_rule("is_empty")
def rowrule_is_empty(value, _unused=None):
    return str(value).strip() == ""