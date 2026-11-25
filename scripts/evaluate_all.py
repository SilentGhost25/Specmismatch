"""Final ablation on unlabelled-PDF input (the real pipeline; no ground-truth boxes).

  python scripts/evaluate_all.py --data data/synthetic --templates-per-split 3 --out reports/ablation

Configs (each differs from its neighbour by one thing):
  A_exact    regex on detector text, exact-string rules      (straw baseline: ignores ID/unit variants)
  A_matched  regex on detector text, normalising rules
  B          CNN region classifier + crop re-read
  C          B + denoising autoencoder on crops
  D          B + DocDiff (pretrained) init-stage restoration on crops
  E          B with a CNN trained with GAN line-work augmentation
  F_full     B + Tesseract verifier (flags disagreement) + normalising rules
Mismatch metrics count only the 3 mismatch types; review flags are reported separately.
Held-out templates only (test + OOD splits).
"""

from __future__ import annotations

import argparse
import csv
from collections import defaultdict
from pathlib import Path

from specmismatch.core.metrics import bootstrap_ci, prf
from specmismatch.core.rules import RuleConfig
from specmismatch.core.schemas import FindingType
from specmismatch.pipeline import PipelineConfig, analyze_documents
from specmismatch.render.dataset import load_manifest, load_sample, pdf_path

MISMATCH = {FindingType.DIMENSION_CONFLICT, FindingType.UNRESOLVED_REFERENCE, FindingType.REVISION_INCONSISTENCY}
CONDITIONS = {"clean": None, "blur3": ("blur", 3), "lowcontrast3": ("low_contrast", 3), "noise3": ("gaussian_noise", 3)}


def build_configs(models: Path, only: set[str] | None) -> dict[str, PipelineConfig]:
    from specmismatch.ml import autoencoder as A, cnn
    base = cnn.load(models / "cnn.pt")
    exact = RuleConfig(normalize_ids=False, convert_units=False)
    cfgs = {"A_exact": PipelineConfig(classifier="regex", reread=False, rules=exact),
            "A_matched": PipelineConfig(classifier="regex", reread=False),
            "B": PipelineConfig(cnn=base),
            "C": PipelineConfig(cnn=base, restorer=A.make_restorer(A.load(models / "dae.pt")), restorer_name="dae")}
    dd = models / "docdiff"
    if (dd / "init.pth").exists():
        import torch
        from specmismatch.restore.docdiff import DocDiffRestorer
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        cfgs["D"] = PipelineConfig(cnn=base, restorer=DocDiffRestorer(str(dd), device=dev, mode="init").restore,
                                   restorer_name="docdiff-init")
    else:
        print("D skipped: no DocDiff weights in", dd)
    if (models / "cnn_gan.pt").exists():
        cfgs["E"] = PipelineConfig(cnn=cnn.load(models / "cnn_gan.pt"))
    else:
        print("E skipped: models/cnn_gan.pt not found")
    cfgs["F_full"] = PipelineConfig(cnn=base, verify=True)
    return {k: v for k, v in cfgs.items() if not only or k in only}


def pick(root: Path, per_split: int) -> list[str]:
    seen: dict[str, list] = defaultdict(list)
    for r in load_manifest(root):
        if r["split"] in ("test", "ood") and r["template_id"] not in seen[r["split"]] and len(seen[r["split"]]) < per_split:
            seen[r["split"]].append(r["template_id"])
    return [t for ts in seen.values() for t in ts]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/synthetic")
    ap.add_argument("--models", default="models")
    ap.add_argument("--templates-per-split", type=int, default=3)
    ap.add_argument("--conditions", default="clean,blur3,lowcontrast3")
    ap.add_argument("--configs", default="")
    ap.add_argument("--out", default="reports/ablation")
    a = ap.parse_args()
    root = Path(a.data)
    templates = pick(root, a.templates_per_split)
    manifest = [r for r in load_manifest(root) if r["template_id"] in templates]
    split_of = {r["template_id"]: r["split"] for r in manifest}
    cfgs = build_configs(Path(a.models), set(filter(None, a.configs.split(","))) or None)
    rows = []
    for cond in a.conditions.split(","):
        for name, cfg in cfgs.items():
            cfg.degradation = CONDITIONS[cond]
            cache: dict = {}
            for r in manifest:
                rec = load_sample(root, r["sample_id"])
                paths = {d: pdf_path(root, rec, d) for d in rec.documents}
                res = analyze_documents(paths, cfg, cache)
                pred = {(f.type.value, f.subject) for f in res.findings}
                exp = {(e.type.value, e.subject) for e in rec.expected}
                mm = {(f.type.value, f.subject) for f in res.findings if f.type in MISMATCH}
                rows.append({"condition": cond, "config": name, "split": split_of[rec.template_id],
                             "template": rec.template_id, "kind": rec.kind, "mm_tp": len(mm & exp),
                             "mm_fp": len(mm - exp), "mm_fn": len(exp - mm), "flags": len(pred) - len(mm),
                             "alarm_on_no_mismatch": int(not exp and bool(mm))})
            print(cond, name, "done", flush=True)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)  # noqa: E702
    groups = defaultdict(list)
    for r in rows:
        groups[(r["condition"], r["config"])].append(r)
        groups[(r["condition"], r["config"], "split", r["split"])].append(r)
    summary = []
    for key, rs in groups.items():
        cond, cfg = key[0], key[1]
        scope = key[3] if len(key) > 2 else "all"
        s = {k: sum(r[k] for r in rs) for k in ("mm_tp", "mm_fp", "mm_fn", "flags")}
        per_t = defaultdict(lambda: [0, 0, 0])
        for r in rs:
            t = per_t[r["template"]]; t[0] += r["mm_tp"]; t[1] += r["mm_fp"]; t[2] += r["mm_fn"]  # noqa: E702
        mean, lo, hi = bootstrap_ci([prf(*v)["f1"] for v in per_t.values()])
        m = prf(s["mm_tp"], s["mm_fp"], s["mm_fn"])
        neg = [r for r in rs if r["kind"] in ("clean", "unit_variation")]
        summary.append({"condition": cond, "config": cfg, "scope": scope, "templates": len(per_t),
                        "precision": round(m["precision"], 3), "recall": round(m["recall"], 3), "f1": round(m["f1"], 3),
                        "f1_ci_lo": round(lo, 3), "f1_ci_hi": round(hi, 3),
                        "false_alarm_rate": round(sum(r["alarm_on_no_mismatch"] for r in neg) / max(len(neg), 1), 3),
                        "review_flags_per_set": round(s["flags"] / len(rs), 2)})
    for name, data in (("summary", summary), ("samples", rows)):
        with open(out / f"{name}.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(data[0])); w.writeheader(); w.writerows(data)  # noqa: E702
    for r in summary:
        if r["scope"] == "all":
            print(r)


if __name__ == "__main__":
    main()
