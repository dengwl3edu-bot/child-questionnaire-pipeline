"""Quality checks. Every check only *reports*; nothing here changes data.

Each flag is one row: child_id, check, column, value, detail.
"""
from __future__ import annotations

import pandas as pd

from .scales import Scale

FLAG_COLS = ["row", "child_id", "check", "column", "value", "detail"]


def _flags(rows: list[dict]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=FLAG_COLS)


def item_range_flags(df: pd.DataFrame, scale: Scale) -> pd.DataFrame:
    """Item values outside the legal response options (e.g. 7 on a 0-3 item)."""
    rows = []
    for col in scale.item_cols():
        x = pd.to_numeric(df[col], errors="coerce")
        present = x.notna()
        bad = present & ~(x.between(scale.item_min, scale.item_max) & (x % 1 == 0))
        # a non-numeric string is also an impossible value, not a missing one
        bad |= df[col].notna() & ~present
        for idx in df.index[bad]:
            rows.append(dict(row=idx, child_id=df.at[idx, "child_id"], check="item_out_of_range",
                             column=col, value=df.at[idx, col],
                             detail=f"legal values {scale.item_min}-{scale.item_max}; excluded from scoring"))
    return _flags(rows)


def score_range_flags(scores: pd.DataFrame, scale: Scale) -> pd.DataFrame:
    """Scores outside the theoretical min/max. Should never fire; it is the last line of defence."""
    rows = []
    checks = [(f"{scale.code}_{s.name}", scale.subscale_range(s)) for s in scale.subscales]
    checks.append((f"{scale.code}_Total", scale.total_range()))
    for col, (lo, hi) in checks:
        v = scores[col]
        bad = v.notna() & ~v.between(lo, hi)
        for idx in scores.index[bad]:
            rows.append(dict(row=idx, child_id=scores.at[idx, "child_id"], check="score_out_of_range",
                             column=col, value=v.at[idx], detail=f"theoretical range {lo}-{hi}"))
    return _flags(rows)


def unscorable_flags(scores: pd.DataFrame, scale: Scale) -> pd.DataFrame:
    """Subscales left missing because too many items were blank."""
    rows = []
    for s in scale.subscales:
        col = f"{scale.code}_{s.name}"
        n_miss = scores[f"{col}_n_missing"]
        bad = scores[col].isna() & (n_miss > 0)
        for idx in scores.index[bad]:
            rows.append(dict(row=idx, child_id=scores.at[idx, "child_id"], check="too_many_missing",
                             column=col, value=int(n_miss.at[idx]),
                             detail=f"{int(n_miss.at[idx])} of {len(s.items)} items missing; limit {s.max_missing}"))
    return _flags(rows)


def duplicate_id_flags(df: pd.DataFrame) -> pd.DataFrame:
    """The same child_id appearing more than once (e.g. a form submitted twice)."""
    dup = df["child_id"].duplicated(keep=False)
    rows = [dict(row=idx, child_id=df.at[idx, "child_id"], check="duplicate_id",
                 column="child_id", value=df.at[idx, "child_id"],
                 detail="child_id appears more than once; resolve by hand")
            for idx in df.index[dup]]
    return _flags(rows)


def run_all(df: pd.DataFrame, scores: pd.DataFrame, scales) -> pd.DataFrame:
    parts = [duplicate_id_flags(df)]
    for s in scales:
        parts += [item_range_flags(df, s), unscorable_flags(scores, s), score_range_flags(scores, s)]
    parts = [p for p in parts if not p.empty]
    if not parts:
        return _flags([])
    return pd.concat(parts, ignore_index=True)
