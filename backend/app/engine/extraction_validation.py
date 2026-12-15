"""Strict normalization: never guess locale, currency, boolean, or missing values."""
from datetime import date
import math
import re
from urllib.parse import urlparse

from app.schemas.action import ExtractionField


def normalize_field(raw: str, spec: ExtractionField):
    value = raw.strip()
    if not value:
        raise ValueError("missing value")
    if spec.type == "text":
        return value
    if spec.type == "boolean":
        if value.lower() not in {"true", "false", "yes", "no"}:
            raise ValueError("expected explicit boolean")
        return value.lower() in {"true", "yes"}
    if spec.type == "url":
        parsed = urlparse(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("expected public http(s) URL")
        return value
    if spec.type == "date":
        return date.fromisoformat(value).isoformat()
    if spec.type == "currency":
        if not spec.currency:
            raise ValueError("currency code must be declared")
        symbol = {"USD": "$", "EUR": "€", "GBP": "£"}.get(spec.currency)
        if value.startswith(spec.currency):
            value = value[len(spec.currency):].strip()
        elif symbol and value.startswith(symbol):
            value = value[len(symbol):].strip()
        else:
            raise ValueError("missing or incompatible currency")
    if spec.unit:
        if not value.endswith(spec.unit):
            raise ValueError("missing or incompatible unit")
        value = value[:-len(spec.unit)].strip()
    if not re.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", value):
        raise ValueError("expected unambiguous decimal number")
    number = float(value.replace(",", ""))
    if not math.isfinite(number):
        raise ValueError("nonfinite number")
    if spec.type == "integer":
        if not number.is_integer():
            raise ValueError("expected integer")
        return int(number)
    return number
