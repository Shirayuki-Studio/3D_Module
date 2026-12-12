"""03_Body: Neck, torso, and upper arms lofted from cross-section tables."""

from __future__ import annotations
from form import SIDES, part, sections, sweep, COLORS as C

TORSO_ROWS = [
    [164.0, 0.0,  -4.0, 15.0, 14.5],
    [192.0, 0.0,  -4.5, 16.5, 15.5],
    [214.0, 0.0,  -4.0, 54.0, 25.0],
    [255.0, 0.0,   1.0, 51.0, 35.0],
    [305.0, 0.0,   4.0, 47.0, 36.0],
    [360.0, 0.0,  -2.0, 36.0, 26.0],
    [418.0, 0.0,  -4.0, 48.0, 33.0],
    [472.0, 0.0,  -3.0, 58.0, 38.0],
    [515.0, 0.0,  -2.0, 50.0, 32.0],
]


def build(config: dict) -> None:
    part("03_Body")
    sections("skin", TORSO_ROWS, C["skin"], n=40, m=44)
    # Arms connecting shoulders to wrists
    for s in SIDES:
        arm_path = [
            [s * 54.0, 226.0, -4.0, 18.0, 17.0],
            [s * 76.0, 310.0, -6.0, 14.5, 14.0],
            [s * 96.0, 395.0, -2.0, 12.5, 12.0],
            [s * 114.0, 478.0, 6.0, 10.5, 9.5],
        ]
        sweep("skin", arm_path, C["skin"], n=18, m=24)
