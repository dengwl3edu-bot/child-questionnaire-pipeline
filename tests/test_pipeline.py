import math

import numpy as np
import pandas as pd
import pytest

from src import qc
from src.reliability import cronbach_alpha
from src.scales import ESC, EDB, SCALES
from src.scoring import reverse_score, score_all, score_scale, valid_items


def frame(scale, rows):
    """Build a raw frame for one scale from a list of item lists."""
    df = pd.DataFrame(rows, columns=scale.item_cols(), dtype="float")
    df.insert(0, "child_id", [f"T{i}" for i in range(len(rows))])
    return df


# --- reverse scoring ---------------------------------------------------------

def test_reverse_items_are_flipped_and_others_untouched():
    df = frame(ESC, [[0] * 12, [3] * 12])
    out = reverse_score(valid_items(df, ESC), ESC)
    for i in range(1, 13):
        expected = (3, 0) if i in ESC.reverse_items else (0, 3)
        assert tuple(out[ESC.col(i)]) == expected


def test_reverse_uses_scale_min_and_max():
    df = frame(EDB, [[1] * 10])                     # 1-5 scale: 1 -> 5
    out = reverse_score(valid_items(df, EDB), EDB)
    assert out.at[0, EDB.col(2)] == 5 and out.at[0, EDB.col(1)] == 1


def test_reverse_keeps_missing_missing():
    row = [1.0] * 12
    row[2] = np.nan                                  # item 3 is a reverse item
    out = reverse_score(valid_items(frame(ESC, [row]), ESC), ESC)
    assert pd.isna(out.at[0, ESC.col(3)])


# --- missing-item rule -------------------------------------------------------

def test_prorated_when_missing_within_limit():
    row = [2.0] * 12
    for i in (1, 2):                                 # 2 missing in Interaction, limit is 2
        row[i - 1] = np.nan
    s = score_scale(frame(ESC, [row]), ESC)
    # answered: items 3-6 -> reverse(2)=1 for item 3, else 2 -> mean 1.75 x 6
    assert s.at[0, "ESC_Interaction"] == pytest.approx(10.5)
    assert s.at[0, "ESC_Interaction_n_missing"] == 2


def test_missing_when_over_limit_and_total_follows():
    row = [2.0] * 12
    for i in (1, 2, 4):                              # 3 missing > limit 2
        row[i - 1] = np.nan
    s = score_scale(frame(ESC, [row]), ESC)
    assert pd.isna(s.at[0, "ESC_Interaction"])
    assert pd.isna(s.at[0, "ESC_Total"])            # never sum a partial set of subscales
    assert not pd.isna(s.at[0, "ESC_Communication"])


def test_all_missing_is_missing_not_zero():
    s = score_scale(frame(ESC, [[np.nan] * 12]), ESC)
    assert pd.isna(s.at[0, "ESC_Total"])


def test_why_isna_not_float_check():
    """The bug this project guards against: NaN survives float() and fails every comparison."""
    x = float("nan")
    assert not (x > 3) and not (x <= 3)             # a range check written this way silently passes NaN
    assert pd.isna(x)


# --- range checks: flag, never fix ------------------------------------------

def test_out_of_range_item_is_flagged_and_excluded_but_raw_untouched():
    row = [1.0] * 12
    row[0] = 7                                       # impossible on a 0-3 item
    df = frame(ESC, [row])
    before = df.copy()

    flags = qc.item_range_flags(df, ESC)
    assert list(flags["column"]) == ["ESC_1"] and flags.at[0, "value"] == 7

    s = score_scale(df, ESC)
    assert s.at[0, "ESC_Interaction_n_missing"] == 1  # treated as missing for scoring
    pd.testing.assert_frame_equal(df, before)         # raw data not modified


def test_non_integer_and_text_values_are_flagged():
    df = frame(ESC, [[1.0] * 12])
    df["ESC_5"] = df["ESC_5"].astype(object)
    df.at[0, "ESC_4"] = 1.5
    df.at[0, "ESC_5"] = "sometimes"
    cols = set(qc.item_range_flags(df, ESC)["column"])
    assert cols == {"ESC_4", "ESC_5"}


def test_score_range_flag_fires_on_impossible_score():
    scores = pd.DataFrame({"child_id": ["X"], "ESC_Interaction": [19.0], "ESC_Communication": [0.0],
                           "ESC_Total": [19.0]})
    flags = qc.score_range_flags(scores, ESC)
    assert set(flags["column"]) == {"ESC_Interaction"}


def test_duplicate_ids_flagged():
    df = pd.DataFrame({"child_id": ["A", "B", "A"]})
    assert list(qc.duplicate_id_flags(df)["row"]) == [0, 2]


# --- end to end on synthetic data -------------------------------------------

@pytest.mark.parametrize("seed", [1, 2, 3, 2026])
def test_synthetic_end_to_end(seed):
    from src.make_synthetic import make_synthetic
    raw = make_synthetic(n=200, seed=seed, n_out_of_range=6)
    scores = score_all(raw, SCALES)
    flags = qc.run_all(raw, scores, SCALES)

    assert len(scores) == len(raw) == 201
    # every injected error must be caught - ">= 1" once hid a value (4) that was legal on the 1-5 scale
    assert (flags["check"] == "item_out_of_range").sum() == 6
    assert (flags["check"] == "duplicate_id").sum() == 2
    assert (flags["check"] == "score_out_of_range").sum() == 0
    for s in SCALES:
        lo, hi = s.total_range()
        assert scores[f"{s.code}_Total"].dropna().between(lo, hi).all()


def test_alpha_on_perfectly_parallel_items_is_one():
    items = pd.DataFrame({"a": [0, 1, 2, 3], "b": [0, 1, 2, 3], "c": [0, 1, 2, 3]})
    a, n = cronbach_alpha(items)
    assert math.isclose(a, 1.0) and n == 4
