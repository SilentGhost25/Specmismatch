"""Generate the synthetic benchmark.  python scripts/generate_dataset.py --out data/synthetic"""

import argparse
import time

from specmismatch.render.dataset import generate_dataset, validate_dataset


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/synthetic")
    ap.add_argument("--templates", type=int, default=150)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--workers", type=int, default=4, help="processes for validation")
    ap.add_argument("--skip-validate", action="store_true")
    a = ap.parse_args()
    t0 = time.time()
    generate_dataset(a.out, a.templates, a.seed,
                     progress=lambda n, t: print(f"\rrendered {n}/{t} templates", end=""))
    print(f"\ngenerated in {time.time() - t0:.0f}s -> {a.out}")
    if not a.skip_validate:
        errs = validate_dataset(a.out, a.workers)
        print("VALID" if not errs else f"{len(errs)} problems; first 10:\n" + "\n".join(errs[:10]))
        raise SystemExit(1 if errs else 0)


if __name__ == "__main__":
    main()
