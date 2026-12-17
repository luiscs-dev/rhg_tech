"""
Create look up tables for cleaning steps.

Data scientists don't need to edit this file.

In rules.py, a decorator files a function under a name, e.g.
    @check("gt")
    def check_gt(...): ...
and config.py can then say ["gt", 0].
"""


class Reject(Exception):
    """Raised by any rule. `code` is stable (used for counting in stats); `detail` is row-specific."""

    def __init__(self, code: str, detail: str = ""):
        super().__init__(code, detail)
        self.code, self.detail = code, detail

    def __str__(self):
        return f"{self.code} ({self.detail})" if self.detail else self.code

    def prefixed(self, field_name: str) -> "Reject":
        return Reject(f"{field_name}: {self.code}", self.detail)


def make_rule_table():
    """Create an empty lookup table plus a decorator that adds functions to it.

    Example: 
        >>> parsers, parser = make_rule_table()
        >>> checks, check = make_rule_table()
        >>> @parser("clean_text")
        ... def clean_text(value):
        ...     return " ".join(str(value).split())
        >>> @check("clean_text")
        ... def check_is_clean(value):
        ...     if value != " ".join(value.split()): raise Reject("untidy spaces", repr(value))
        >>> sorted(parsers), sorted(checks)
        (['clean_text'], ['clean_text'])
        >>> parsers["clean_text"]("  Acme   Steel ")
        'Acme Steel'
    """
    table = {}

    def decorator_for(name):
        def store(fn):
            table[name] = fn
            return fn
        return store

    return table, decorator_for


PARSERS, parser = make_rule_table()        # fn(raw_value, **params) -> value
POSTS, post_step = make_rule_table()       # fn(value, *args) -> value
CHECKS, check = make_rule_table()          # fn(value, *args) -> None, or raise Reject
ROW_RULES, row_rule = make_rule_table()    # fn(raw_value, arg) -> True to reject the row