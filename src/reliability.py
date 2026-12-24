"""Internal-consistency reliability."""
from __future__ import annotations

import pandas as pd


def cronbach_alpha(items: pd.DataFrame) -> tuple[float, int]:
    """Cronbach's alpha on complete cases. Returns (alpha, n_complete).

    Items must already be reverse-keyed so that all point the same way.
    """
    complete = items.dropna()
    k = complete.shape[1]
    if k < 2 or len(complete) < 3:
        return float("nan"), len(complete)
    item_var = complete.var(axis=0, ddof=1).sum()
    total_var = complete.sum(axis=1).var(ddof=1)
    if total_var == 0:
        return float("nan"), len(complete)
    return k / (k - 1) * (1 - item_var / total_var), len(complete)
