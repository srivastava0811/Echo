"""Output value normalization and numeric/currency parsing for historical comparison."""

from __future__ import annotations

import re
from typing import Any

_NUMERIC_RE = re.compile(r"^[\$\u20ac\u00a3\u00a5]?\s*([+-]?\d{1,3}(?:,\d{3})*(?:\.\d+)?|[+-]?\d+(?:\.\d+)?)\s*%?$")


def normalize_text_value(value: Any) -> str:
    """Normalize whitespace and casing only when comparing formatting-tolerant text."""
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip())


def parse_numeric_value(value: Any) -> float | None:
    """Extract a clean float from numeric values or formatted prices/percentages (e.g. '$199.99')."""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if not isinstance(value, str):
        return None
    cleaned = value.strip()
    if not cleaned:
        return None
    match = _NUMERIC_RE.match(cleaned)
    if not match:
        return None
    try:
        return float(match.group(1).replace(",", ""))
    except ValueError:
        return None


def values_semantically_equal(prev: Any, curr: Any) -> bool:
    """Compare two extracted field values ignoring pure whitespace/formatting differences."""
    if prev == curr:
        return True
    prev_num = parse_numeric_value(prev)
    curr_num = parse_numeric_value(curr)
    if prev_num is not None and curr_num is not None and unit_token(prev) == unit_token(curr):
        return abs(prev_num - curr_num) < 1e-9
    if isinstance(prev, str) and isinstance(curr, str):
        return normalize_text_value(prev) == normalize_text_value(curr)
    return False


def unit_token(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    for symbol, code in (("$", "USD"), ("€", "EUR"), ("£", "GBP"), ("%", "%")):
        if symbol in value:
            return code
    match = re.search(r"\b(USD|EUR|GBP|CAD|JPY|kg|ms|cm)\b", value)
    return match.group(1) if match else None
