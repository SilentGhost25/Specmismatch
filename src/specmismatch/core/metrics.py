"""Metrics used by experiments. All numbers in the final report must come from these."""

from __future__ import annotations

import random
import re
from collections.abc import Sequence

from .schemas import ExpectedFinding, Finding


def edit_distance(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def cer(ref: str, hyp: str) -> float:
    """Character error rate."""
    return edit_distance(ref, hyp) / max(len(ref), 1)


def _digits(s: str) -> str:
    return "".join(re.findall(r"\d", s))


def restoration_effect(truth: Sequence[str], before: Sequence[str], after: Sequence[str]) -> dict:
    """Did restoration help or harm exact reading? 'broken' = was right, now wrong (e.g. 500->600).

    Exact-value comparison on digit strings; the headline safety number is `broken_rate`.
    """
    fixed = broken = same_ok = same_bad = 0
    for t, b, a in zip(truth, before, after, strict=True):
        ok_b, ok_a = _digits(b) == _digits(t), _digits(a) == _digits(t)
        if not ok_b and ok_a:
            fixed += 1
        elif ok_b and not ok_a:
            broken += 1
        elif ok_b:
            same_ok += 1
        else:
            same_bad += 1
    n = max(len(truth), 1)
    return {"n": len(truth), "fixed": fixed, "broken": broken, "unchanged_correct": same_ok,
            "unchanged_wrong": same_bad, "fixed_rate": fixed / n, "broken_rate": broken / n}


def finding_key(f: Finding | ExpectedFinding) -> tuple[str, str]:
    return (f.type.value, f.subject)


def score_findings(pred: Sequence[Finding], expected: Sequence[ExpectedFinding]) -> dict:
    p, e = {finding_key(x) for x in pred}, {finding_key(x) for x in expected}
    return {"tp": len(p & e), "fp": len(p - e), "fn": len(e - p)}


def prf(tp: int, fp: int, fn: int) -> dict:
    prec = tp / (tp + fp) if tp + fp else 1.0
    rec = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": prec, "recall": rec, "f1": f1}


def bootstrap_ci(values: Sequence[float], n_boot: int = 2000, alpha: float = 0.05,
                 seed: int = 0) -> tuple[float, float, float]:
    """(mean, lo, hi) percentile bootstrap over per-template values."""
    if not values:
        raise ValueError("no values")
    rng = random.Random(seed)
    k = len(values)
    means = sorted(sum(rng.choices(values, k=k)) / k for _ in range(n_boot))
    return (sum(values) / k, means[int(alpha / 2 * n_boot)], means[int((1 - alpha / 2) * n_boot) - 1])


def confusion_matrix(y_true: Sequence[int], y_pred: Sequence[int], n: int):
    m = [[0] * n for _ in range(n)]
    for t, p in zip(y_true, y_pred, strict=True):
        m[t][p] += 1
    return m


def macro_f1(y_true: Sequence[int], y_pred: Sequence[int], n: int) -> dict:
    """Macro F1 over classes that occur in y_true, plus per-class P/R/F1."""
    cm = confusion_matrix(y_true, y_pred, n)
    per, f1s = {}, []
    for c in range(n):
        tp, fp = cm[c][c], sum(cm[r][c] for r in range(n)) - cm[c][c]
        fn = sum(cm[c]) - tp
        m = prf(tp, fp, fn)
        per[c] = {**m, "support": sum(cm[c])}
        if sum(cm[c]):
            f1s.append(m["f1"])
    acc = sum(cm[i][i] for i in range(n)) / max(len(y_true), 1)
    return {"macro_f1": sum(f1s) / max(len(f1s), 1), "accuracy": acc, "per_class": per}
