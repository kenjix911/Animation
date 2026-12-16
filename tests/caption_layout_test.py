"""Captions never sit on each other (the London fire review, 2026-12-10: "imFIRE a" at 0:00, two captions at 0:35).
Run: python3 tests/caption_layout_test.py"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "blender"))
from caption_layout import FRAME_H, MID, POP, chunk_frames, line_ys  # noqa: E402

# the two lines: the biggest sizes compose.py uses, and smaller ones
for lead, key in ((74, 118), (74, 90), (60, 118), (40, 60)):
    y1, y2 = line_ys(lead, key)
    apart = (y1 - y2) * FRAME_H
    need = 0.5 * lead * 1.0 + 0.5 * key * POP * 0.72  # the glyphs alone, no outline: the lines must be further than this
    assert apart > need + 8, f"{lead}/{key}: lines {apart:.0f} px apart, the glyphs need {need:.0f}"
    assert abs((y1 + y2) / 2 - MID) < 1e-9, "the pair stays centred where it was"
    assert apart >= 0.055 * FRAME_H - 1e-6, "never closer than before"
    assert y2 > 0.25, "clear of the buttons at the bottom"

# quick captions: the second starts 2 frames after the first (the old code held each at least 3 frames)
fps = 30
starts = [0.00, 0.07, 0.10, 1.00, 1.02]
ends = [0.05, 0.09, 0.80, 1.01, 1.60]
spans = chunk_frames(starts, ends, fps)
for (a0, a1), (b0, b1) in zip(spans, spans[1:]):
    assert a1 <= b0, f"two captions at once: {spans}"
for f0, f1 in spans:
    assert f1 - f0 >= 2, f"a caption too short to read: {spans}"
# normal captions keep their times: start on the first word, end when the next starts
spans = chunk_frames([0.5, 1.5], [1.2, 2.0], fps)
assert spans[0] == (16, 46) and spans[1] == (46, 76), spans
print("PASS caption layout")
