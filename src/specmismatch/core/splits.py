"""Template-level splits. Variants of one template must never straddle train and test."""

from __future__ import annotations

import random
from collections import defaultdict
from collections.abc import Iterable


def assign_splits(
    families: dict[str, str],
    ratios: tuple[float, float, float] = (0.70, 0.15, 0.15),
    holdout_family: str | None = None,
    seed: int = 0,
) -> dict[str, str]:
    """families: template_id -> layout family. Returns template_id -> train|val|test|ood.

    Every template of `holdout_family` goes to "ood" (out-of-distribution layout test). The rest
    are split by template using a seeded shuffle.
    """
    if abs(sum(ratios) - 1.0) > 1e-9:
        raise ValueError("ratios must sum to 1")
    out = {t: "ood" for t, fam in families.items() if fam == holdout_family}
    rest = sorted(t for t in families if t not in out)
    random.Random(seed).shuffle(rest)
    n = len(rest)
    n_train, n_val = round(n * ratios[0]), round(n * ratios[1])
    for i, t in enumerate(rest):
        out[t] = "train" if i < n_train else "val" if i < n_train + n_val else "test"
    return out


def assert_no_leakage(samples: Iterable[tuple[str, str, str]]) -> None:
    """samples: (sample_id, template_id, split). Raises if a template appears in >1 split."""
    seen: dict[str, set[str]] = defaultdict(set)
    for _, template_id, split in samples:
        seen[template_id].add(split)
    bad = {t: sorted(s) for t, s in seen.items() if len(s) > 1}
    if bad:
        raise AssertionError(f"template leakage across splits: {bad}")
