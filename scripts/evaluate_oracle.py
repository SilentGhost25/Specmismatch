"""First working experiment: rule engine on ORACLE facts (no OCR yet).

Compares the exact-match baseline (Config A rules) against ID/unit normalisation (Config F rules).
Upper bound for what the rules can do; real OCR facts replace `oracle_facts` in Session 3-4.

Run: python scripts/evaluate_oracle.py [--templates 150] [--seed 0]
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

from specmismatch.core.metrics import bootstrap_ci, prf, score_findings
from specmismatch.core.rules import RuleConfig, detect_mismatches
from specmismatch.core.splits import assert_no_leakage, assign_splits
from specmismatch.synthetic import KINDS, generate_project, make_variant, oracle_facts

CONFIGS = {
    "A_exact": RuleConfig(normalize_ids=False, convert_units=False),
    "F_matched": RuleConfig(),
}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--templates", type=int, default=150)
    ap.add_argument("--seed", type=int, default=0)
    args = ap.parse_args()

    specs = [generate_project(i, args.seed) for i in range(args.templates)]
    splits = assign_splits({s.template_id: s.family for s in specs}, holdout_family="ledger",
                           seed=args.seed)
    assert_no_leakage((f"{s.template_id}-{k}", s.template_id, splits[s.template_id])
                      for s in specs for k in KINDS)

    rows = []
    for name, cfg in CONFIGS.items():
        for split in ("test", "ood"):
            per_template_f1, tp = [], [0, 0, 0]
            clean_fp_sets = clean_total = 0
            for s in (x for x in specs if splits[x.template_id] == split):
                t_tp = t_fp = t_fn = 0
                for kind in KINDS:
                    v = make_variant(s, kind, args.seed)
                    found = detect_mismatches(oracle_facts(s.project_id, v), cfg)
                    sc = score_findings(found, v.expected)
                    t_tp, t_fp, t_fn = t_tp + sc["tp"], t_fp + sc["fp"], t_fn + sc["fn"]
                    if not v.expected:
                        clean_total += 1
                        clean_fp_sets += bool(found)
                per_template_f1.append(prf(t_tp, t_fp, t_fn)["f1"])
                tp = [tp[0] + t_tp, tp[1] + t_fp, tp[2] + t_fn]
            if not per_template_f1:
                continue
            mean, lo, hi = bootstrap_ci(per_template_f1)
            m = prf(*tp)
            rows.append({"config": name, "split": split, "templates": len(per_template_f1),
                         "precision": round(m["precision"], 3), "recall": round(m["recall"], 3),
                         "f1_mean": round(mean, 3), "f1_ci_lo": round(lo, 3),
                         "f1_ci_hi": round(hi, 3),
                         "false_alarm_rate_on_no_mismatch_docs": round(clean_fp_sets / clean_total, 3)})

    out = Path("reports")
    out.mkdir(exist_ok=True)
    with open(out / "oracle_eval.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
