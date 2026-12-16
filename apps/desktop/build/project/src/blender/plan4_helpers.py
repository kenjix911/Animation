"""Round 4 (2026-12-11): compose.py's new layers, worked out with no Blender in them so they can be tested alone.

plan4 comes from stage 05 (src/lib/plan4.ts). Without it compose.py does what it did before.
Run: python3 tests/plan4_helpers_test.py
"""
import json
import os

from caption_layout import chunk_frames

# VSE y is measured from the bottom of the frame
WORD_Y = 0.40      # one word at a time, about 60% down (fix 9)
PREMISE_Y = 0.80   # a skit's premise, about 20% down (fix 10)
LABEL_Y = 0.70     # a counter or a sign, above the word captions
WIDTH_PX = 820     # a line this wide, centred, stays clear of YouTube's buttons (the right 12%)


def load_plan4(props, frames_dir=""):
    """The plan from the props, or jobs/<id>/plan4.json beside the frames folder; None when there is neither, or it
    can't be read (an old job: compose works as before)."""
    p4 = props.get("plan4")
    if isinstance(p4, dict):
        return p4
    if frames_dir:
        path = os.path.join(os.path.dirname(frames_dir.rstrip("/\\")), "plan4.json")
        try:
            with open(path, encoding="utf-8") as fh:
                p4 = json.load(fh)
            return p4 if isinstance(p4, dict) else None
        except (OSError, ValueError):
            return None
    return None


def caption_style(p4):
    """'single-word', 'channel' (the old two-line coloured captions) or 'none' (a wordless skit)."""
    if not p4:
        return "channel"
    st = (p4.get("captions") or {}).get("style") or "single-word"
    return st if st in ("single-word", "channel", "none") else "single-word"


def clean_word(w):
    """The word as it is said, with no caps added and no punctuation around it ("fire," -> "fire")."""
    w = w.strip().strip(".,!?;:…\"'“”—–-()")
    return w if any(ch.isalnum() for ch in w) else ""


def word_size(text, biggest=120):
    """Font size for one word on one line: Arial Black lowercase is about 0.62 x the size per letter."""
    return int(max(60, min(biggest, WIDTH_PX / (0.62 * max(1, len(text))))))


def single_word_spans(words, fps):
    """[(text, f0, f1)]: one word at a time, each until the next starts, never two at once. Words that are only
    punctuation are left out."""
    kept = [w for w in words if clean_word(w["w"])]
    spans = chunk_frames([w["start"] for w in kept], [w["end"] for w in kept], fps)
    return [(clean_word(w["w"]), f0, f1) for w, (f0, f1) in zip(kept, spans)]


def premise_rows(text, most=34):
    """A premise split into two rows of about equal length (one row when it is short)."""
    text = " ".join(text.split())
    if len(text) <= most // 2 + 4:
        return [text]
    words = text.split(" ")
    best, best_gap = None, None
    for k in range(1, len(words)):
        a, b = " ".join(words[:k]), " ".join(words[k:])
        gap = abs(len(a) - len(b))
        if best_gap is None or gap < best_gap:
            best, best_gap = [a, b], gap
    return best or [text]


def premise_size(rows):
    """One size for both rows, the longer one fitting the safe width (capitals about 0.72 x the size per letter)."""
    longest = max(len(r) for r in rows)
    return int(max(44, min(84, WIDTH_PX / (0.72 * max(1, longest)))))


def hex_rgba(h, a=1.0):
    h = h.lstrip("#")
    try:
        return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, a)
    except (ValueError, IndexError):
        return (1.0, 1.0, 1.0, a)


def _fmt(n):
    return f"{int(round(n)):,}"


def count_up(label, fps, steps=8, seconds=0.6):
    """[(text, f0, f1)] for a label: a number that counts up from zero over its first 0.6 s, then holds; any other
    label once, for its whole time. Frames are 1-based like the rest of the video."""
    f0 = int(round(label["start"] * fps)) + 1
    f1 = max(f0 + 1, int(round(label["end"] * fps)) + 1)
    text = label["text"]
    to = label.get("count_to")
    if not isinstance(to, (int, float)) or to < 10:
        return [(text, f0, f1)]
    first = text.split(" ")[0]
    rest = text[len(first):]
    run = min(f1 - f0 - 1, max(steps, int(round(seconds * fps))))
    out = []
    for k in range(steps):
        a = f0 + run * k // steps
        b = f0 + run * (k + 1) // steps
        if b > a:
            out.append((_fmt(to * (k + 1) / (steps + 1)) + rest, a, b))
    out.append((_fmt(to) + rest if first.replace(",", "").isdigit() else text, f0 + run, f1))
    return out


def label_size(text):
    return int(max(50, min(110, WIDTH_PX / (0.72 * max(1, len(text))))))


def grade_runs(grade, starts, seconds, fps):
    """[(f0, f1, mult, sat, lift)]: runs of shots with the same grade joined into one, so the grade only changes on
    a cut where it really changes. A shot with no grade leaves the picture as rendered."""
    out = []
    for i, g in enumerate(grade or []):
        if i >= len(starts) or not isinstance(g, dict):
            continue
        f0 = int(round(starts[i] * fps)) + 1
        f1 = int(round((starts[i] + seconds[i]) * fps)) + 1
        key = (tuple(g.get("mult") or (1, 1, 1)), g.get("sat", 1), g.get("lift", 0))
        if out and out[-1][1] == f0 and out[-1][2:] == key:
            out[-1] = (out[-1][0], f1) + key
        else:
            out.append((f0, f1) + key)
    return [r for r in out if not (r[2] == (1, 1, 1) and r[3] == 1 and r[4] == 0)]


def music_level(t, music, speaking, total):
    """The music's volume at t seconds: the plan's curve (quiet setup, rising, a dip and a hit at the turn), times
    the duck while anyone speaks (9 dB down), faded out over the last half second."""
    pts = (music or {}).get("points") or []
    if not pts:
        level = 0.22
    elif t <= pts[0]["t"]:
        level = pts[0]["level"]
    elif t >= pts[-1]["t"]:
        level = pts[-1]["level"]
    else:
        level = pts[-1]["level"]
        for a, b in zip(pts, pts[1:]):
            if a["t"] <= t <= b["t"]:
                span = b["t"] - a["t"]
                level = a["level"] if span <= 0 else a["level"] + (b["level"] - a["level"]) * (t - a["t"]) / span
                break
    if any(x <= t <= y for x, y in speaking):
        level *= (music or {}).get("duck", 0.355)
    fade = min(1.0, max(0.0, (total - t) / 0.47))
    return level * fade


def sfx_paths(sfx, sfx_dir):
    """[(path, start, volume)] for the plan's sounds whose file is there; a missing file is left out."""
    out = []
    for fx in sfx or []:
        path = os.path.join(sfx_dir, f"{fx.get('name', '')}.wav")
        if fx.get("name") and os.path.isfile(path):
            out.append((path, float(fx["start"]), float(fx.get("volume", 0.8))))
    return out


# where an effect sits and how it shows: sprite file, centre (x, y from the bottom), size as a share of the frame
# width, how its opacity runs (keys of (share of its time, opacity)), and whether it drifts (pixels over its time)
EFFECTS = {
    "puff": ("puff", (0.5, 0.36), 0.55, [(0, 0.0), (0.12, 0.95), (0.55, 0.7), (1, 0.0)], (0, 60), (0.6, 1.25)),
    "impact-ring": ("ring", (0.5, 0.30), 0.7, [(0, 0.0), (0.1, 0.9), (1, 0.0)], (0, 0), (0.4, 1.4)),
    "spark-fall": ("sparks", (0.5, 0.62), 1.0, [(0, 0.0), (0.15, 0.85), (0.85, 0.85), (1, 0.0)], (0, -380), (1, 1)),
    "ember-drift": ("embers", (0.5, 0.40), 1.0, [(0, 0.0), (0.15, 0.8), (0.85, 0.8), (1, 0.0)], (40, 420), (1, 1)),
    "glow-pulse": ("glow", (0.5, 0.48), 0.6, [(0, 0.0), (0.25, 0.7), (0.5, 0.35), (0.75, 0.7), (1, 0.0)], (0, 0), (0.95, 1.05)),
    "red-vignette": ("vignette", (0.5, 0.5), 1.0, [(0, 0.0), (0.15, 1.0), (0.85, 1.0), (1, 0.0)], (0, 0), (1, 1)),
}


def effect_keys(e, fps, frames):
    """(f0, f1, [(frame, opacity)], (dx, dy) drift, (scale0, scale1)) for one effect, or None when it falls outside
    the video. The opacity keys are scaled by the effect's strength (red vignette, glow)."""
    if e.get("name") not in EFFECTS:
        return None
    _s, _c, _w, keys, drift, scale = EFFECTS[e["name"]]
    f0 = max(1, int(round(e["start"] * fps)) + 1)
    f1 = min(frames + 1, int(round(e["end"] * fps)) + 1)
    if f1 - f0 < 3:
        return None
    k = e.get("strength", 1.0) if e["name"] in ("red-vignette", "glow-pulse") else 1.0
    out = []
    for share, a in keys:
        f = min(f1 - 1, f0 + int(round(share * (f1 - 1 - f0))))
        if not out or f > out[-1][0]:
            out.append((f, round(a * k, 3)))
    return f0, f1, out, drift, scale


def flash_keys(e, fps, frames):
    """A white flash at the turn: (f0, f1, keys) - full white for a frame or two, gone in about 0.15 s."""
    f0 = max(1, int(round(e["start"] * fps)) + 1)
    f1 = min(frames + 1, max(f0 + 4, int(round(e["end"] * fps)) + 1))
    if f1 - f0 < 2:
        return None
    return f0, f1, [(f0, 0.0), (f0 + 1, 0.85), (f1 - 1, 0.0)]


def dissolve_keys(e, fps, frames):
    """A cross-dissolve: the last frame before the cut held over the new shot, fading out over 0.4 s.
    (cut frame, number of frames, frame file index of the held picture)."""
    cut = int(round((e["start"] + e["end"]) / 2 * fps)) + 1
    n = int(round(0.4 * fps))
    if cut <= 2 or cut + n > frames + 1:
        return None
    return cut, n, cut - 2  # files are 0-based: frame f is file f-1, so the frame before the cut is file cut-2
