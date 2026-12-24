"""Scale definitions.

Both scales are invented for this demo. They mimic the *structure* of real
parent-report instruments (Likert items, reverse-keyed items, subscales,
a manual rule for missing items) without reproducing any copyrighted item
wording or scoring key.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Subscale:
    name: str
    items: tuple[int, ...]          # 1-based item numbers
    max_missing: int                # prorate if missing <= this, else score is missing


@dataclass(frozen=True)
class Scale:
    code: str                       # column prefix, e.g. "ESC" -> ESC_1 ... ESC_12
    label: str
    n_items: int
    item_min: int
    item_max: int
    reverse_items: tuple[int, ...]
    subscales: tuple[Subscale, ...]
    higher_is: str = "more difficulty"
    notes: str = field(default="")

    def item_cols(self) -> list[str]:
        return [f"{self.code}_{i}" for i in range(1, self.n_items + 1)]

    def col(self, item: int) -> str:
        return f"{self.code}_{item}"

    def subscale_range(self, sub: Subscale) -> tuple[float, float]:
        n = len(sub.items)
        return n * self.item_min, n * self.item_max

    def total_range(self) -> tuple[float, float]:
        return self.n_items * self.item_min, self.n_items * self.item_max


ESC = Scale(
    code="ESC",
    label="Example Social Communication scale",
    n_items=12,
    item_min=0,
    item_max=3,
    reverse_items=(3, 8, 11),
    subscales=(
        Subscale("Interaction", items=(1, 2, 3, 4, 5, 6), max_missing=2),
        Subscale("Communication", items=(7, 8, 9, 10, 11, 12), max_missing=2),
    ),
    notes="0 = never ... 3 = very often; items 3, 8, 11 are positively worded.",
)

EDB = Scale(
    code="EDB",
    label="Example Daily Behaviour scale",
    n_items=10,
    item_min=1,
    item_max=5,
    reverse_items=(2, 7),
    subscales=(
        Subscale("Routine", items=(1, 2, 3, 4, 5), max_missing=1),
        Subscale("Regulation", items=(6, 7, 8, 9, 10), max_missing=1),
    ),
    notes="1 = not at all ... 5 = always; items 2 and 7 are positively worded.",
)

SCALES: tuple[Scale, ...] = (ESC, EDB)
