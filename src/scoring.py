"""Scoring: reverse keying, invalid-value exclusion, prorating rule.

Missing values are always detected with ``pd.isna`` / ``Series.notna``.
A pattern like ``try: float(x)`` is deliberately avoided: ``float('nan')``
succeeds, and every comparison with NaN (``nan > 3``, ``nan <= 3``) is False,
so a missing cell silently passes as "nothing to do".
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .scales import Scale, Subscale


def valid_items(df: pd.DataFrame, scale: Scale) -> pd.DataFrame:
    """Return the scale's item block with impossible values set to NaN.

    The raw frame is not modified; this is a scoring-only view. Every value
    excluded here is also reported by ``qc.item_range_flags``.
    """
    items = df[scale.item_cols()].apply(pd.to_numeric, errors="coerce")
    in_range = items.ge(scale.item_min) & items.le(scale.item_max) & (items % 1 == 0)
    return items.where(in_range)


def reverse_score(items: pd.DataFrame, scale: Scale) -> pd.DataFrame:
    """Reverse-key the scale's reverse items: x -> (min + max) - x. NaN stays NaN."""
    out = items.copy()
    for i in scale.reverse_items:
        col = scale.col(i)
        out[col] = (scale.item_min + scale.item_max) - out[col]
    return out


def score_subscale(items: pd.DataFrame, scale: Scale, sub: Subscale) -> pd.DataFrame:
    """Prorated subscale sum.

    Rule (stated in each scale's definition): if at most ``sub.max_missing``
    items are missing, the score is mean(answered items) x n_items;
    otherwise the score is missing. Never imputed from other children.
    """
    block = items[[scale.col(i) for i in sub.items]]
    n_answered = block.notna().sum(axis=1)
    n_missing = len(sub.items) - n_answered
    prorated = block.mean(axis=1, skipna=True) * len(sub.items)
    score = prorated.where(n_missing <= sub.max_missing)
    return pd.DataFrame({
        f"{scale.code}_{sub.name}": score.round(2),
        f"{scale.code}_{sub.name}_n_missing": n_missing,
    })


def score_scale(df: pd.DataFrame, scale: Scale) -> pd.DataFrame:
    items = reverse_score(valid_items(df, scale), scale)
    parts = [score_subscale(items, scale, sub) for sub in scale.subscales]
    out = pd.concat(parts, axis=1)
    sub_cols = [f"{scale.code}_{s.name}" for s in scale.subscales]
    # total only when every subscale is scorable (min_count avoids NaN -> 0)
    out[f"{scale.code}_Total"] = out[sub_cols].sum(axis=1, min_count=len(sub_cols))
    out.loc[out[sub_cols].isna().any(axis=1), f"{scale.code}_Total"] = np.nan
    return out


def score_all(df: pd.DataFrame, scales) -> pd.DataFrame:
    keys = df[["child_id", "group", "age_months"]].reset_index(drop=True)
    scored = [score_scale(df, s).reset_index(drop=True) for s in scales]
    return pd.concat([keys, *scored], axis=1)
