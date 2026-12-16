"""Where the two caption lines go and when each caption shows, with no Blender in it (so it can be tested alone).

The London fire review (2026-12-10): at 0:00 the captions read "imFIRE a" and at 0:35 two captions sat on top of each
other. Two causes: the white line and the big coloured line were a fixed 105 px apart, less than the two lines need
once the big word pops to 108% with its outline; and a caption was held at least 3 frames, so a quick next caption
started before it ended and both showed at once.
Run: python3 tests/caption_layout_test.py
"""

FRAME_H = 1920
MID = (0.355 + 0.300) / 2  # where the pair of lines was centred before (VSE y, from the bottom)
POP = 1.08                 # the big line pops to 108% before settling
MARGIN_PX = 16             # clear space between the two lines


def line_ys(lead_size, key_size, frame_h=FRAME_H, mid=MID):
    """(y of the white line, y of the big line) for these font sizes, centred where the pair always was.
    A lowercase line with its outline is about 1.15 x its font size tall (ascenders, descenders); a capitals line
    about 0.95 x, popped to 108%."""
    half_lead = 0.5 * lead_size * 1.15
    half_key = 0.5 * key_size * POP * 0.95
    gap = max(0.055, (half_lead + half_key + MARGIN_PX) / frame_h)
    return mid + gap / 2, mid - gap / 2


def chunk_frames(starts, ends, fps, hold=0.5, min_frames=2):
    """[(f0, f1)] per caption: each starts on its first word and ends when the next starts (or `hold` s after its last
    word), never overlapping the next. starts/ends are the first word's start and the last word's end, in seconds.
    A caption that would get under min_frames pushes the next one later by the frames it needs."""
    out = []
    n = len(starts)
    f0s = [int(round(s * fps)) + 1 for s in starts]
    for i in range(1, n):  # never two captions starting on one frame
        f0s[i] = max(f0s[i], f0s[i - 1] + min_frames)
    for i in range(n):
        nxt = starts[i + 1] if i + 1 < n else ends[i] + hold
        f1 = max(f0s[i] + min_frames, int(round(min(nxt, ends[i] + hold) * fps)) + 1)
        if i + 1 < n:
            f1 = min(f1, f0s[i + 1])
        out.append((f0s[i], f1))
    return out
