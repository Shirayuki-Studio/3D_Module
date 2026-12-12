"""05_Legs: Legs & shoes with exact floor_y contact (verified by check.py)."""

from __future__ import annotations
from form import SIDES, part, sections, COLORS as C


def build(config: dict) -> None:
    part("05_Legs")
    floor_y = float(config.get("drafting", {}).get("floor_y", 998.0))
    for s in SIDES:
        leg_rows = [
            [495.0, s * 28.0,  -2.0, 28.0, 28.0],
            [610.0, s * 30.0,   0.0, 24.0, 24.5],
            [725.0, s * 31.0,  -2.0, 18.5, 19.0],
            [820.0, s * 32.0,  -5.0, 19.0, 20.0],
            [935.0, s * 32.0,  -6.0, 12.5, 13.0],
            [965.0, s * 32.0,  -4.0, 13.5, 15.0],
        ]
        sections("skin", leg_rows, C["skin"], n=28, m=36)

        # Shoe base landing exactly at floor_y
        shoe_rows = [
            [952.0, s * 32.0,   0.0, 15.0, 18.0],
            [978.0, s * 32.0,  10.0, 16.5, 29.0],
            [floor_y, s * 32.0, 12.0, 16.0, 31.0],
        ]
        sections("silk", shoe_rows, C["cloth_dark"], n=24, m=12)
