"""Unit normalisation & compound architectural/AISC conversions. Units are converted, never guessed."""

from __future__ import annotations

import re


class UnitError(ValueError):
    """Raised when a unit is missing or unknown."""


_ALIASES = {
    "mm": "mm", "millimeter": "mm", "millimetre": "mm", "millimeters": "mm", "millimetres": "mm",
    "cm": "cm", "centimeter": "cm", "centimetre": "cm",
    "m": "m", "meter": "m", "metre": "m", "meters": "m", "metres": "m",
    "in": "in", "inch": "in", "inches": "in", '"': "in",
    "ft": "ft", "foot": "ft", "feet": "ft", "'": "ft",
}
_TO_MM = {"mm": 1.0, "cm": 10.0, "m": 1000.0, "in": 25.4, "ft": 304.8}

_FT_IN_RX = re.compile(
    r"^\s*(\d+)\s*'\s*-?\s*(\d+(?:\.\d+)?)(?:\s+(\d+)/(\d+))?\s*\"?\s*$"
)

# Canonical AISC Wide-Flange quick lookup (width_mm, depth_mm, lb_per_ft)
_AISC_W_SHAPES: dict[str, tuple[float, float, float]] = {
    "W12X26": (165.0, 310.0, 26.0),
    "W14X30": (171.0, 352.0, 30.0),
    "W16X36": (178.0, 403.0, 36.0),
    "W18X50": (190.0, 457.0, 50.0),
    "W21X62": (209.0, 533.0, 62.0),
    "W24X68": (228.0, 603.0, 68.0),
    "W24X84": (229.0, 612.0, 84.0),
}
_AISC_RX = re.compile(r"^\s*(W\d{1,2})\s*[xX×]\s*(\d{2,3})\s*$")


def normalize_unit(unit: str | None) -> str | None:
    if unit is None:
        return None
    return _ALIASES.get(unit.strip().lower().rstrip("."))


def to_mm(value: float, unit: str | None) -> float:
    canon = normalize_unit(unit)
    if canon is None:
        raise UnitError(f"unknown or missing unit: {unit!r}")
    return float(value) * _TO_MM[canon]


def parse_compound_ft_in_mm(text: str) -> float | None:
    """Convert compound architectural feet-inches ('1'-8\"', '1'-8 1/2\"') to millimeters."""
    m = _FT_IN_RX.match(text.strip())
    if not m:
        return None
    feet = float(m.group(1))
    inches = float(m.group(2))
    if m.group(3) and m.group(4):
        denom = float(m.group(4))
        if denom > 0:
            inches += float(m.group(3)) / denom
    return round((feet * 12.0 + inches) * 25.4, 2)


def parse_aisc_w_shape(text: str) -> tuple[float, float, float] | None:
    """Parse AISC W-shape ('W16x36') -> (width_mm, depth_mm, lb_per_ft)."""
    m = _AISC_RX.match(text.strip())
    if not m:
        return None
    key = f"{m.group(1).upper()}X{m.group(2)}"
    if key in _AISC_W_SHAPES:
        return _AISC_W_SHAPES[key]
    nom_d_in = float(m.group(1)[1:])
    wt = float(m.group(2))
    return (round(nom_d_in * 0.45 * 25.4, 1), round(nom_d_in * 25.4, 1), wt)


_DUAL_MM_IN_RX = re.compile(
    r"(?P<mm>\d+(?:\.\d+)?)\s*\[\s*(?P<in>\d+(?:\s+\d+/\d+|\.\d+)?)\s*\"?\s*\]"
)


def parse_dual_unit_mm_in(text: str) -> tuple[float, float] | None:
    """Parse inline dual-unit callout like '4330 [170 1/2\"]' -> (metric_mm, imperial_mm)."""
    m = _DUAL_MM_IN_RX.search(text or "")
    if not m:
        return None
    metric_mm = float(m.group("mm"))
    in_raw = m.group("in").strip()
    if " " in in_raw and "/" in in_raw:
        whole_s, frac_s = in_raw.split(None, 1)
        num_s, den_s = frac_s.split("/", 1)
        inches = float(whole_s) + (float(num_s) / max(float(den_s), 1.0))
    elif "/" in in_raw:
        num_s, den_s = in_raw.split("/", 1)
        inches = float(num_s) / max(float(den_s), 1.0)
    else:
        inches = float(in_raw)
    return (metric_mm, round(inches * 25.4, 2))
