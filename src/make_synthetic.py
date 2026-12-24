"""Generate a synthetic raw questionnaire export.

No real child contributed to this file. Responses are simulated from a
latent trait so that the items correlate the way real scale items do,
then three kinds of realistic data problems are injected on purpose:

* ~5% of item cells left blank (missing at random)
* one duplicated child_id (the same child submitted twice)
* a handful of impossible values (data-entry errors such as 7 or 99)

Usage:
    python -m src.make_synthetic --n 200 --seed 2026 --out data/synthetic/raw.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from .scales import SCALES, Scale


def _simulate_items(scale: Scale, trait: np.ndarray, rng: np.random.Generator) -> pd.DataFrame:
    n_levels = scale.item_max - scale.item_min + 1
    cols = {}
    for item in range(1, scale.n_items + 1):
        loading = rng.uniform(0.6, 0.9)
        signal = loading * trait + rng.normal(0, np.sqrt(1 - loading**2), size=trait.size)
        if item in scale.reverse_items:
            signal = -signal                      # positively worded: high trait -> low raw
        # cut the continuous signal into ordered categories
        cuts = np.quantile(signal, np.linspace(0, 1, n_levels + 1)[1:-1])
        cols[scale.col(item)] = np.digitize(signal, cuts) + scale.item_min
    return pd.DataFrame(cols)


def make_synthetic(n: int = 200, seed: int = 2026, missing_rate: float = 0.05,
                   n_out_of_range: int = 6) -> pd.DataFrame:
    rng = np.random.default_rng(seed)

    group = rng.choice(["A", "B"], size=n)
    trait = rng.normal(0, 1, size=n) + np.where(group == "B", 0.6, 0.0)

    frames = [pd.DataFrame({
        "child_id": [f"SYN_{i:03d}" for i in range(1, n + 1)],
        "group": group,
        "age_months": rng.integers(24, 73, size=n),
    })]
    for scale in SCALES:
        frames.append(_simulate_items(scale, trait, rng))
    df = pd.concat(frames, axis=1)

    item_cols = [c for s in SCALES for c in s.item_cols()]
    df[item_cols] = df[item_cols].astype("float")

    # 1) missing at random
    mask = rng.random((n, len(item_cols))) < missing_rate
    df[item_cols] = df[item_cols].mask(mask)

    # 2) one duplicated submission (before step 3, so the copy never doubles an injected error)
    dup = df.iloc[[rng.integers(0, n)]].copy()
    df = pd.concat([df, dup], ignore_index=True)

    # 3) impossible values (entry errors) - the pipeline must flag, not fix, these
    bad_values = [7, 99, -1, 9, 12, 66]   # impossible on every scale here
    # distinct cells, so every injected error is a separate, countable flag
    cells = rng.choice(n * len(item_cols), size=n_out_of_range, replace=False)
    for k, cell in enumerate(cells):
        r, c = divmod(int(cell), len(item_cols))
        df.loc[r, item_cols[c]] = bad_values[k % len(bad_values)]

    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--out", type=Path, default=Path("data/synthetic/raw.csv"))
    args = ap.parse_args()

    df = make_synthetic(n=args.n, seed=args.seed)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)
    print(f"wrote {len(df)} rows x {df.shape[1]} cols -> {args.out}")


if __name__ == "__main__":
    main()
