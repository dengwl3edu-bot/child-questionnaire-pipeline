"""Run the whole pipeline: read -> score -> QC -> reliability -> report -> audit log.

    python -m src.run --input data/synthetic/raw.csv
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from . import audit, qc
from .reliability import cronbach_alpha
from .scales import SCALES
from .scoring import reverse_score, score_all, valid_items


def summary_markdown(raw: pd.DataFrame, scores: pd.DataFrame, flags: pd.DataFrame) -> str:
    lines = ["# Pipeline summary", "",
             f"- Input rows: {len(raw)}",
             f"- Flags raised: {len(flags)} (see `flags.csv`; no value was altered)", ""]

    lines += ["## Flags by check", "", "| check | n |", "|---|---|"]
    for check, n in flags["check"].value_counts().items():
        lines.append(f"| {check} | {n} |")

    lines += ["", "## Descriptive statistics", "",
              "| score | n | mean | SD | min | max | theoretical range |", "|---|---|---|---|---|---|---|"]
    for s in SCALES:
        cols = [(f"{s.code}_{sub.name}", s.subscale_range(sub)) for sub in s.subscales]
        cols.append((f"{s.code}_Total", s.total_range()))
        for col, (lo, hi) in cols:
            v = scores[col].dropna()
            lines.append(f"| {col} | {len(v)} | {v.mean():.2f} | {v.std():.2f} | "
                         f"{v.min():.2f} | {v.max():.2f} | {lo:g}-{hi:g} |")

    lines += ["", "## Internal consistency (Cronbach's alpha, complete cases)", "",
              "| subscale | items | n | alpha |", "|---|---|---|---|"]
    for s in SCALES:
        items = reverse_score(valid_items(raw, s), s)
        for sub in s.subscales:
            a, n = cronbach_alpha(items[[s.col(i) for i in sub.items]])
            lines.append(f"| {s.code}_{sub.name} | {len(sub.items)} | {n} | {a:.2f} |")

    lines += ["", "## Group comparison (mean of totals)", "", "| score | group A | group B |", "|---|---|---|"]
    for s in SCALES:
        m = scores.groupby("group")[f"{s.code}_Total"].mean()
        lines.append(f"| {s.code}_Total | {m.get('A', float('nan')):.2f} | {m.get('B', float('nan')):.2f} |")
    return "\n".join(lines) + "\n"


def plot_distributions(scores: pd.DataFrame, out: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    import numpy as np
    rng = np.random.default_rng(0)
    fig, axes = plt.subplots(1, len(SCALES), figsize=(4.2 * len(SCALES), 3.2), constrained_layout=True)
    for ax, s in zip(axes, SCALES):
        col = f"{s.code}_Total"
        data = [scores.loc[scores["group"] == g, col].dropna() for g in ("A", "B")]
        ax.boxplot(data, tick_labels=["Group A", "Group B"], widths=0.5)
        for i, d in enumerate(data, start=1):
            ax.scatter(i + rng.uniform(-0.12, 0.12, len(d)), d, s=6, alpha=0.4)
        lo, hi = s.total_range()
        ax.set_ylim(lo - 1, hi + 1)
        ax.set_title(f"{s.code} total ({s.higher_is} ↑)", fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=200)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--input", type=Path, required=True)
    ap.add_argument("--outdir", type=Path, default=Path("reports"))
    ap.add_argument("--no-plot", action="store_true")
    args = ap.parse_args()

    raw = pd.read_csv(args.input)
    scores = score_all(raw, SCALES)
    flags = qc.run_all(raw, scores, SCALES)

    args.outdir.mkdir(parents=True, exist_ok=True)
    scores.to_csv(args.outdir / "scores.csv", index=False)
    flags.to_csv(args.outdir / "flags.csv", index=False)
    (args.outdir / "summary.md").write_text(summary_markdown(raw, scores, flags), encoding="utf-8")
    if not args.no_plot:
        plot_distributions(scores, args.outdir / "figures" / "totals_by_group.png")

    entry = audit.write_entry(args.outdir / "audit_log.jsonl", args.input, len(raw), flags)
    print(f"rows={entry['n_rows']}  flags={entry['n_flags']}  {entry['flags_by_check']}")
    print(f"outputs -> {args.outdir}/")


if __name__ == "__main__":
    main()
