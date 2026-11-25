"""Parse OCR/vector text into values. Anything that does not parse cleanly returns None (never guessed)."""

from __future__ import annotations

import re

from .core.units import normalize_unit, parse_aisc_w_shape, parse_compound_ft_in_mm

_NUM = r"(\d+(?:\.\d+)?)"
_DIM = re.compile(rf"^\s*{_NUM}\s*[xX×]\s*{_NUM}\s*$")
_ONE = re.compile(rf"^\s*{_NUM}\s*$")
_REV = re.compile(r"^\s*([Rr])\s*(\d{1,2})\s*$")
_UNIT = re.compile(r"(?:\(\s*([A-Za-z]{1,3})\s*\)|\bIN\s+([A-Za-z]{1,3})\b)", re.IGNORECASE)

# Character sets handed to the OCR engine per region class (known from labels now, CNN later).
WHITELIST = {
    "dimension": "0123456789xX.'\"- ",
    "beam_id": "BbCcGgWw0123456789-_ ",
    "revision": "R0123456789",
}


def parse_dimension_pair(text: str) -> tuple[float, float] | None:
    m = _DIM.match(text)
    if m:
        return (float(m.group(1)), float(m.group(2)))
    aisc = parse_aisc_w_shape(text)
    if aisc:
        return (aisc[0], aisc[1])
    return None


def parse_number(text: str) -> float | None:
    m = _ONE.match(text)
    if m:
        return float(m.group(1))
    return None


def parse_number_with_unit(text: str, default_unit: str | None) -> tuple[float, str | None] | None:
    """Parse plain number or compound feet-inches ('1'-8\"') returning (value, unit)."""
    ft_mm = parse_compound_ft_in_mm(text)
    if ft_mm is not None:
        return (ft_mm, "mm")
    num = parse_number(text)
    if num is not None:
        return (num, default_unit)
    return None


def parse_revision(text: str) -> str | None:
    m = _REV.match(text)
    return f"R{int(m.group(2))}" if m else None


def parse_unit(text: str) -> str | None:
    """'DIMENSIONS IN mm' / 'Width (m)' -> 'mm' / 'm'; unknown text -> None."""
    m = _UNIT.search(text)
    if not m:
        return None
    return normalize_unit(m.group(1) or m.group(2))


def parse_beam_id(text: str) -> str | None:
    t = text.strip()
    return t or None  # kept raw; core.entities decides whether it matches
