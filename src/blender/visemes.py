"""Mouth shapes for spoken words (overhaul P2, talking characters; owner 2026-12-08: "mouth shapes per syllable").

A word's letters become a row of shapes over the time the voice takes to say it (the word timings come from Vosk, in
timeline.json's captions): open for "a", wide with teeth for "e" and "i", round for "o", small and round for "oo" and
"w", pressed shut for "m", "b" and "p", teeth on the lip for "f" and "v". The loudness of the line still says how far
the mouth opens; a shape says which way. Plain Python, no Blender: testable on its own.
"""

# shape: (open 0-1, width x the mouth's own, teeth 0-1)
SHAPES = {
    "A": (1.0, 1.05, 0.45),
    "E": (0.55, 1.28, 1.0),
    "I": (0.42, 1.22, 1.0),
    "O": (0.85, 0.72, 0.1),
    "U": (0.42, 0.55, 0.0),
    "W": (0.3, 0.55, 0.0),
    "MBP": (0.0, 1.0, 0.0),
    "FV": (0.16, 1.06, 1.0),
    "TH": (0.28, 1.0, 0.85),
    "SH": (0.3, 0.78, 0.9),
    "L": (0.36, 1.0, 0.6),
    "C": (0.3, 1.05, 0.7),  # the other consonants: the mouth nearly shut, teeth showing
    "REST": (0.0, 1.0, 0.0),
}
VOWELS = {"A", "E", "I", "O", "U"}
DIGRAPHS = {"th": ["TH"], "ph": ["FV"], "sh": ["SH"], "ch": ["SH"], "oo": ["U"], "ee": ["E"], "ea": ["E"], "ie": ["E"],
            "ou": ["O", "U"], "ow": ["O", "U"], "ai": ["A", "E"], "ay": ["A", "E"], "oa": ["O"], "oi": ["O", "E"], "oy": ["O", "E"],
            "qu": ["W"], "ng": ["C"], "ck": ["C"], "wh": ["W"]}
SINGLE = {"a": "A", "e": "E", "i": "I", "y": "I", "o": "O", "u": "U", "w": "W", "m": "MBP", "b": "MBP", "p": "MBP",
          "f": "FV", "v": "FV", "l": "L", "r": "C", "s": "C", "z": "C", "t": "C", "d": "C", "n": "C", "c": "C", "k": "C",
          "g": "C", "j": "SH", "x": "C", "h": None, "q": "C"}


def shapes_for(word):
    """The shapes of one word in order: [(shape, weight)]; vowels take longer than consonants."""
    w = "".join(ch for ch in word.lower() if ch.isalpha())
    if len(w) > 3 and w.endswith("e") and w[-2] not in "aeiouy":
        w = w[:-1]  # a silent final e ("wake", "fire")
    out, i = [], 0
    while i < len(w):
        two = w[i:i + 2]
        if two in DIGRAPHS:
            got, i = DIGRAPHS[two], i + 2
        else:
            s = SINGLE.get(w[i])
            got, i = ([s] if s else []), i + 1
        for s in got:
            if out and out[-1][0] == s:
                out[-1] = (s, out[-1][1] + 0.5)  # a doubled letter is one longer shape
            else:
                out.append((s, 2.0 if s in VOWELS else 1.3 if s == "MBP" else 1.0))
    return out or [("C", 1.0)]


def timeline(words):
    """[(start s, end s, text)] -> [(start, end, shape)]: each word's shapes share its time by weight."""
    out = []
    for start, end, text in words:
        parts = shapes_for(text)
        total = sum(wt for _s, wt in parts)
        t = start
        for s, wt in parts:
            d = (end - start) * wt / total
            out.append((t, t + d, s))
            t += d
    return out


def shape_at(spans, t):
    """The shape being said at time t (REST between words)."""
    for a, b, s in spans:
        if a <= t < b:
            return s
    return "REST"
