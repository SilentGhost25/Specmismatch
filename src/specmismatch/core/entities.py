"""Entity matching for component IDs. Anything that cannot be matched strictly returns None."""

from __future__ import annotations

import re

# Only these prefixes are accepted as beams. Extend deliberately (e.g. ("B", "GB")) in DECISIONS.md.
BEAM_PREFIXES = ("B", "1B", "2B", "3B", "GB", "PB", "CB", "SB", "TB", "UB", "UC", "W")

_SPLIT = re.compile(r"^\s*([A-Za-z0-9]*[A-Za-z]+)\s*[-_]?\s*(\d{1,3})\s*$")


def normalize_beam_id(raw: str | None, prefixes: tuple[str, ...] = BEAM_PREFIXES) -> str | None:
    """'b-12', 'B 12', 'B12' -> 'B12'; 'B1' -> 'B01'. Returns None if the text is not a beam ID.

    Deliberately does NOT repair OCR confusions (I/1, O/0): 'BI2' is not a known prefix + number,
    so it surfaces as an UNRESOLVED_MATCH finding for human review instead of being "fixed".
    """
    if raw is None:
        return None
    m = _SPLIT.match(raw)
    if not m or m.group(1).upper() not in prefixes:
        return None
    return f"{m.group(1).upper()}{int(m.group(2)):02d}"
