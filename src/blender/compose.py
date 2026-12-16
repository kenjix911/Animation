"""Final stage: frames + word-by-word captions + voice + music + sound effects → video.mp4.

Runs in Blender's video sequencer, headless, the same on Mac and Windows (no browser, no display).
blender --background --python src/blender/compose.py -- <props.json> <out.mp4>
props.json is written by src/encode.ts after its safety gates pass.
"""

import json
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from caption_layout import chunk_frames, line_ys  # noqa: E402
import plan4_helpers as P4  # noqa: E402  (round 4: the plan's captions, labels, effects, grade, music and sounds)

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def caption_font():
    """Arial Black ships with macOS and Windows; Inter (in assets/fonts) is the fallback."""
    for p in ("/System/Library/Fonts/Supplemental/Arial Black.ttf", "C:\\Windows\\Fonts\\ariblk.ttf",
              os.path.join(ROOT, "assets", "fonts", "Inter.woff2")):
        if os.path.exists(p):
            return bpy.data.fonts.load(p, check_existing=True), p.endswith(".woff2")
    return None, True


def card_font():
    """A serif for place-and-date cards (Georgia ships with macOS and Windows); the caption font otherwise."""
    for p in ("/System/Library/Fonts/Supplemental/Georgia Bold.ttf", "C:\\Windows\\Fonts\\georgiab.ttf"):
        if os.path.exists(p):
            return bpy.data.fonts.load(p, check_existing=True)
    return caption_font()[0]


def main(props_path, out_path):
    with open(props_path, encoding="utf-8") as fh:
        p = json.load(fh)
    fps = p["fps"]
    frames = p["frames"]
    bpy.ops.wm.read_homefile(use_empty=True)
    sc = bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 100
    sc.render.fps = fps
    # the frames are already graded (AgX in render.py): pass them through untouched, or the colours wash out
    sc.view_settings.view_transform = "Standard"
    try:
        sc.view_settings.look = "None"
    except TypeError:
        pass
    sc.frame_start, sc.frame_end = 1, frames
    sed = sc.sequence_editor_create()
    strips = sed.strips

    # picture: the rendered frames
    fdir = p["frames_dir"]
    files = sorted(f for f in os.listdir(fdir) if f.endswith(".png"))[:frames]
    img = strips.new_image("frames", os.path.join(fdir, files[0]), channel=1, frame_start=1, fit_method="FIT")
    for f in files[1:]:
        img.elements.append(f)

    # captions: one word at a time, popping in, clear of YouTube's buttons
    style = p["style"]
    font, synthetic_bold = caption_font()
    upper = style.get("position", "").startswith("upper")
    words = p["captions"]
    shots = p.get("shots", [])
    # round 4 (src/lib/plan4.ts): without a plan, everything below is as before
    p4 = P4.load_plan4(p, fdir)
    cstyle = P4.caption_style(p4)
    CAP = 60 if p4 else 0  # with the plan, captions and cards sit above the effect layers (channels 50-57)

    def shot_at(t):
        cur = shots[0]["type"] if shots else "wide-player"
        for s in shots:
            if s["start"] <= t + 1e-6:
                cur = s["type"]
        return cur

    # Captions in the channel style (docs/10-channel-style.md): 1-4 words at a time, the small connecting
    # words on a white line, the key word(s) below in big UPPERCASE colour. Lower-middle, above YouTube's buttons.
    STOP = {"a", "an", "the", "and", "but", "so", "or", "of", "to", "in", "on", "at", "for", "with", "his", "her", "their", "its",
            "he", "she", "they", "it", "him", "them", "was", "were", "is", "are", "be", "been", "had", "has", "have", "did", "do",
            "that", "this", "then", "when", "just", "into", "from", "up", "out", "as", "by", "if", "not", "no", "all", "every",
            "one", "you", "your", "we", "our", "i", "my", "me", "what", "who", "why", "how", "there", "here", "very", "even"}
    PALETTE = [(1.0, 0.85, 0.24, 1), (0.30, 1.0, 0.42, 1), (0.24, 0.86, 1.0, 1), (1.0, 0.37, 0.82, 1), (1.0, 0.62, 0.11, 1)]
    clean = lambda w: "".join(ch for ch in w.lower() if ch.isalnum() or ch == "'")  # noqa: E731
    is_content = lambda w: (clean(w) not in STOP and len(clean(w)) >= 3) or any(ch.isdigit() for ch in w)  # noqa: E731
    chunks, cur = [], []
    for i, w in enumerate(words):
        cur.append(w)
        nxt = words[i + 1] if i + 1 < len(words) else None
        punct = w["w"].rstrip()[-1:] in ".,!?;:…"
        gap = (nxt["start"] - w["end"]) if nxt else 9
        too_long = w["end"] - cur[0]["start"] > 1.3
        speaker_changes = nxt is not None and nxt.get("character", "narrator") != w.get("character", "narrator")
        end_here = punct or gap > 0.35 or too_long or len(cur) >= 4 or nxt is None or speaker_changes
        if not end_here and is_content(w["w"]) and len(cur) >= 2 and not speaker_changes:
            end_here = not (nxt and is_content(nxt["w"]) and len(cur) < 4)  # "SMALLER KID", "3 DAYS" stay together
        if end_here:
            chunks.append(cur)
            cur = []
    LINE1_Y, LINE2_Y = 0.355, 0.300  # VSE y from the bottom: about 65-70% down the frame
    color_i = 0

    def text_strip(name, text, frame_start, length, size, color, y, channel):
        s = strips.new_effect(name=name, type="TEXT", channel=channel, frame_start=frame_start, length=length)
        s.text = text
        if font:
            s.font = font
        s.use_bold = synthetic_bold
        s.font_size = size
        s.color = color
        s.location = (0.5, y)  # centred (owner, 2026-11-30); fit() keeps lines short enough to stay out of the right 12%
        s.anchor_x, s.anchor_y = "CENTER", "CENTER"
        s.alignment_x = "CENTER"
        s.wrap_width = 0.98  # sizes below are chosen so a line never wraps
        s.use_outline = True
        s.outline_color = (0, 0, 0, 1)
        s.outline_width = 0.14
        s.use_shadow = True
        s.shadow_color = (0, 0, 0, 0.8)
        s.shadow_offset = 0.06
        s.shadow_blur = 0.0
        return s

    # each caption until the next one starts, never two at once (caption_layout.py: they overlapped at 0:00 and 0:35)
    spans = chunk_frames([c[0]["start"] for c in chunks], [c[-1]["end"] for c in chunks], fps)
    for ci, ch in enumerate(chunks if cstyle == "channel" else []):
        f0, f1 = spans[ci]
        # the key words: the run of content words at the end of the chunk (at most two)
        k = len(ch)
        while k > 0 and is_content(ch[k - 1]["w"]) and len(ch) - k < 2:
            k -= 1
        key = [w["w"] for w in ch[k:]]
        lead = [w["w"] for w in ch[:k]]
        strip_p = lambda ws: " ".join(ws).strip(".,!?;:…\"'")  # noqa: E731
        # one line always: Arial Black is about 0.72 x the font size per capital letter. Centred at x=540, a line up to
        # 820 px wide ends at 950, clear of YouTube's buttons (the right 12%)
        fit = lambda text, biggest: int(min(biggest, 820 / (0.72 * max(1, len(text)))))  # noqa: E731
        # a character's own words (talking characters) read as speech: in quote marks
        q0, q1 = ("\u201c", "\u201d") if ch[0].get("character", "narrator") != "narrator" else ("", "")
        if key:
            color = PALETTE[color_i % len(PALETTE)]
            color_i += 1
            ktext = ("" if lead else q0) + strip_p(key).upper() + q1
            ksize = fit(ktext, 118)
            if lead:
                lsize = min(74, fit(q0 + strip_p(lead), 74) + 20)
                y1, y2 = line_ys(lsize, ksize)  # far enough apart for these sizes, the big word popped
                text_strip(f"cap{ci}a", q0 + strip_p(lead).lower(), f0, f1 - f0, lsize, (1, 1, 1, 1), y1, 3 + CAP)
            big = text_strip(f"cap{ci}b", ktext, f0, f1 - f0, ksize, color, y2 if lead else (LINE1_Y + LINE2_Y) / 2, 4 + CAP)
        else:
            ltext = q0 + strip_p(lead).lower() + q1
            big = text_strip(f"cap{ci}a", ltext, f0, f1 - f0, min(84, fit(ltext, 84) + 20), (1, 1, 1, 1), (LINE1_Y + LINE2_Y) / 2, 3 + CAP)
        # pop: 70% -> 108% -> 100% over 4 frames
        for df, sc_ in ((0, 0.7), (2, 1.08), (4, 1.0)):
            big.transform.scale_x = big.transform.scale_y = sc_
            big.transform.keyframe_insert("scale_x", frame=f0 + df)
            big.transform.keyframe_insert("scale_y", frame=f0 + df)

    # place-and-date cards (owner, 2026-12-02, history channels' style): "Königsberg, January 1945" the first time a
    # place appears, upper part of the frame, on a dark band, fading in and out
    cfont = card_font()
    for k, c in enumerate(p.get("cards", [])):
        f0 = int(round(c["start"] * fps)) + 1
        n = max(int(fps * 1.2), int(round(c["seconds"] * fps)))
        if f0 >= frames:
            continue
        n = min(n, frames + 1 - f0)
        st = strips.new_effect(name=f"card{k}", type="TEXT", channel=5 + CAP, frame_start=f0, length=n)
        st.text = c["text"].upper()
        if cfont:
            st.font = cfont
        st.font_size = 54 if len(c["text"]) < 26 else 44
        st.color = (1, 1, 1, 1)
        st.location = (0.5, 0.80)
        st.anchor_x, st.anchor_y = "CENTER", "CENTER"
        st.alignment_x = "CENTER"
        st.wrap_width = 0.9
        for attr, val in (("use_box", True), ("box_color", (0.05, 0.05, 0.06, 0.62)), ("box_margin", 0.022), ("use_shadow", False)):
            try:
                setattr(st, attr, val)
            except (AttributeError, TypeError):
                pass
        for f, a in ((f0, 0.0), (f0 + 8, 1.0), (f0 + n - 9, 1.0), (f0 + n - 1, 0.0)):
            st.blend_alpha = a
            st.keyframe_insert("blend_alpha", frame=f)

    if p4:
        round4_picture(p4, p, strips, frames, fps, fdir, files, font, synthetic_bold, words, cstyle, text_strip)

    # voice lines
    speaking = []
    for i, a in enumerate(p["audio"]):
        f0 = int(round(a["start"] * fps)) + 1
        s = strips.new_sound(f"voice{i}", a["path"], channel=6 + (i % 2), frame_start=f0)
        s.volume = 1.0
        speaking.append((a["start"] - 0.1, a["start"] + a["duration"] + 0.15))

    # sound effects: under a narration they stay well below the voice (owner, 2026-11-30: the stomp was "extremely
    # loud and unneeded"); skits without a narrator keep them up front
    sfx_volume = 0.3 if p["audio"] else 0.55
    for i, fx in enumerate(p["sfx"]):
        ch = 9 + (i % 2) if "volume" not in fx else 20 + (i % 6)  # the actions' own sounds (footsteps) on channels of their own
        s = strips.new_sound(f"sfx{i}", fx["path"], channel=ch, frame_start=int(round(fx["start"] * fps)) + 1)
        s.volume = sfx_volume * fx.get("volume", 1.0)
    # round 4: sounds on story events (whoosh, puff, bell, cheer, the hit on the turn), each only if its file is there
    if p4:
        for i, (path, start, vol) in enumerate(P4.sfx_paths(p4.get("sfx"), os.path.join(ROOT, "assets", "audio", "sfx"))):
            try:
                s = strips.new_sound(f"p4sfx{i}", path, channel=26 + (i % 2), frame_start=int(round(start * fps)) + 1)
                s.volume = sfx_volume * vol
            except Exception as e:  # noqa: BLE001
                print(f"plan4 sound skipped: {e}", flush=True)

    # the place's own sound (fire, wind, rain, a crowd, footsteps): 20-second loops laid end to end over each stretch,
    # quiet under the narration and fading in and out at the cuts (owner, 2026-12-02: "sound that matches the picture")
    kinds = sorted({a["name"] for a in p.get("ambience", [])})
    for k, a in enumerate(p.get("ambience", [])):
        ch = 13 + kinds.index(a["name"])
        f_start = int(round(a["start"] * fps)) + 1
        f_end = min(frames + 1, int(round(a["end"] * fps)) + 1)
        f = f_start
        while f < f_end:
            st = strips.new_sound(f"amb{k}_{f}", a["path"], channel=ch, frame_start=f)
            if st.frame_final_end > f_end:
                st.frame_final_end = f_end
            for g in range(st.frame_final_start, st.frame_final_end, 3):
                t = (g - 1) / fps
                duck = 0.55 if any(x <= t <= y for x, y in speaking) else 1.0
                edge = min(1.0, (g - f_start) / (0.4 * fps), (f_end - g) / (0.4 * fps))
                st.volume = round(a["volume"] * duck * max(0.0, edge), 3)
                st.keyframe_insert("volume", frame=g)
            f = st.frame_final_end

    # music bed, ducked under speech, faded at the end
    if p.get("music"):
        m = strips.new_sound("music", p["music"], channel=12, frame_start=1)
        if m.frame_final_end > frames + 1:
            m.frame_final_end = frames + 1
        def vol(f):
            t = (f - 1) / fps
            if p4 and p4.get("music"):  # round 4: quiet setup, rising from the stakes, a hit on the turn, 9 dB under the voice
                return P4.music_level(t, p4["music"], speaking, frames / fps)
            v = 0.10 if any(a <= t <= b for a, b in speaking) else 0.22
            fade = min(1.0, max(0.0, (frames - f) / 14))
            return v * fade
        prev = None
        for f in range(1, frames + 1):
            v = round(vol(f), 3)
            if v != prev or f == frames:
                m.volume = v
                m.keyframe_insert("volume", frame=f)
                prev = v

    # encode
    r = sc.render
    r.use_sequencer = True
    r.use_compositing = False
    r.image_settings.media_type = "VIDEO"  # Blender 5.x: video is a media type, then FFMPEG
    r.image_settings.file_format = "FFMPEG"
    r.ffmpeg.format = "MPEG4"
    r.ffmpeg.codec = "H264"
    r.ffmpeg.constant_rate_factor = "HIGH"
    r.ffmpeg.ffmpeg_preset = "GOOD"
    r.ffmpeg.audio_codec = "AAC"
    r.ffmpeg.audio_bitrate = 192
    r.ffmpeg.audio_channels = "STEREO"
    r.ffmpeg.audio_mixrate = 48000
    r.filepath = out_path
    bpy.ops.render.render(animation=True)
    print(f"COMPOSE done {frames} frames, {len(words)} caption words -> {out_path}", flush=True)
    thumbnail(p, sc, strips, out_path, font, synthetic_bold)


def _fcurves_of(idb):
    """An ID's animation curves, in Blender before 5 (action.fcurves) and after (layers, strips, channel bags)."""
    ad = idb.animation_data
    act = ad.action if ad else None
    if act is None:
        return []
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        return list(act.fcurves)
    out = []
    for layer in getattr(act, "layers", []):
        for st in layer.strips:
            for bag in getattr(st, "channelbags", []):
                out.extend(bag.fcurves)
    return out


def round4_picture(p4, p, strips, frames, fps, fdir, files, font, synthetic_bold, words, cstyle, text_strip):
    """Round 4's layers on the picture (src/lib/plan4.ts): the grade per shot, effects, a held frame for each
    cross-dissolve, counters and signs, one word at a time captions, and a skit's premise. Each layer that fails is
    left out with a note; the video is still made."""
    img = strips["frames"]

    def guard(what, fn):
        try:
            fn()
        except Exception as e:  # noqa: BLE001
            print(f"plan4 {what} skipped: {e}", flush=True)

    def grade():  # fix 8: colour by time of day and mood, warmer where things burn (keys on the picture's own strip)
        runs = P4.grade_runs(p4.get("grade"), p4.get("shot_starts") or [], p4.get("shot_seconds") or [], fps)
        if not runs:
            return
        cb = img.modifiers.new("grade", type="COLOR_BALANCE").color_balance

        def key(f, mult, sat, lift):
            cb.gain = mult
            cb.lift = (1 + lift, 1 + lift, 1 + lift)
            img.color_saturation = sat
            cb.keyframe_insert("gain", frame=f)
            cb.keyframe_insert("lift", frame=f)
            img.keyframe_insert("color_saturation", frame=f)
        last = 1
        for f0, f1, mult, sat, lift in runs:
            if f0 > last:  # a shot between with no grade: the picture as rendered
                key(last, (1, 1, 1), 1, 0)
            key(f0, mult, sat, lift)
            last = f1
        if last <= frames:
            key(last, (1, 1, 1), 1, 0)
        for fc in _fcurves_of(img.id_data):  # a grade changes on the cut, it doesn't fade between shots
            if "color_saturation" in fc.data_path or "color_balance" in fc.data_path:
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"

    def effects():  # fix 7: puff, impact ring, sparks, embers, glow, red vignette, white flash, cross-dissolve
        from fx_sprites import make_sprites
        sprites = make_sprites(os.path.join(os.path.dirname(fdir.rstrip("/\\")), "fx"))
        ch = {}
        for k, e in enumerate(p4.get("effects") or []):
            name = e.get("name")
            if name == "white-flash":
                fk = P4.flash_keys(e, fps, frames)
                if not fk:
                    continue
                st = strips.new_effect(name=f"fx_{k}_flash", type="COLOR", channel=57, frame_start=fk[0], length=fk[1] - fk[0])
                st.color = (1, 1, 1)
                st.blend_type = "ALPHA_OVER"
                for f, a in fk[2]:
                    st.blend_alpha = a
                    st.keyframe_insert("blend_alpha", frame=f)
                continue
            if name == "cross-dissolve":
                dk = P4.dissolve_keys(e, fps, frames)
                if not dk or dk[2] >= len(files) or dk[2] < 0:
                    continue
                cut, n, idx = dk
                st = strips.new_image(f"fx_{k}_dissolve", os.path.join(fdir, files[idx]), channel=49, frame_start=cut, fit_method="FIT")
                st.frame_final_end = cut + n
                st.blend_type = "ALPHA_OVER"
                for f, a in ((cut, 1.0), (cut + n - 1, 0.0)):
                    st.blend_alpha = a
                    st.keyframe_insert("blend_alpha", frame=f)
                continue
            ek = P4.effect_keys(e, fps, frames)
            if not ek:
                continue
            f0, f1, keys, (dx, dy), (s0, s1) = ek
            sprite, (cx, cy), width, *_rest = P4.EFFECTS[name]
            c = 50 + sorted(P4.EFFECTS).index(name)  # one channel per kind of effect, so two kinds can overlap
            if any(a < f1 and f0 < b for a, b in ch.get(c, [])):
                continue  # the same effect already showing then
            ch.setdefault(c, []).append((f0, f1))
            st = strips.new_image(f"fx_{k}_{name}", sprites[sprite], channel=c, frame_start=f0, fit_method="FIT")
            # Blender 5 fits a strip by setting its scale (8 for a 135x240 sprite in a 1080x1920 frame): the effect's
            # own size is on top of that. Setting it outright drew every effect at the sprite's pixel size: the red
            # vignette was a small red box mid-frame (The Uninvited Guest, 2026-12-15). Where fitting is separate, 1.
            fit = st.transform.scale_x or 1.0
            st.frame_final_end = f1
            st.blend_type = "ALPHA_OVER"
            for f, a in keys:
                st.blend_alpha = a
                st.keyframe_insert("blend_alpha", frame=f)
            for f, t in ((f0, 0.0), (f1 - 1, 1.0)):
                sc_ = fit * width * (s0 + (s1 - s0) * t)
                st.transform.scale_x = st.transform.scale_y = sc_
                st.transform.offset_x = (cx - 0.5) * 1080 + dx * t
                st.transform.offset_y = (cy - 0.5) * 1920 + dy * t
                for attr in ("scale_x", "scale_y", "offset_x", "offset_y"):
                    st.transform.keyframe_insert(attr, frame=f)

    def labels():  # fix 5: numbers said aloud as counters, place names said aloud as signs
        for k, lab in enumerate(p4.get("labels") or []):
            color = P4.hex_rgba(lab.get("color", "#FFFFFF"))
            for j, (text, f0, f1) in enumerate(P4.count_up(lab, fps)):
                if f0 > frames:
                    continue
                st = text_strip(f"fx_{k}_label{j}", text, f0, min(f1, frames + 1) - f0, P4.label_size(lab["text"]), color, P4.LABEL_Y, 58)
                if lab.get("kind") == "sign":
                    for attr, val in (("use_box", True), ("box_color", (0.08, 0.06, 0.04, 0.7)), ("box_margin", 0.02)):
                        try:
                            setattr(st, attr, val)
                        except (AttributeError, TypeError):
                            pass

    def single_words():  # fix 9: one word at a time, white, bold, thick black outline, centred about 60% down
        for k, (text, f0, f1) in enumerate(P4.single_word_spans(words, fps)):
            if f0 > frames:
                continue
            st = text_strip(f"w{k}", text, f0, min(f1, frames + 1) - f0, P4.word_size(text), (1, 1, 1, 1), P4.WORD_Y, 61 + (k % 2))
            st.outline_width = 0.22
            for df, s_ in ((0, 0.85), (2, 1.04), (4, 1.0)):  # a small pop, no colour or capitals
                st.transform.scale_x = st.transform.scale_y = s_
                st.transform.keyframe_insert("scale_x", frame=f0 + df)
                st.transform.keyframe_insert("scale_y", frame=f0 + df)

    def premise():  # fix 10: a skit's premise in two rows at the top, about 20% down, for the whole video
        pr = p4.get("premise") or {}
        if not pr.get("text"):
            return
        rows = P4.premise_rows(pr["text"])
        size = P4.premise_size(rows)
        gap = size * 1.2 / 1920
        for j, row in enumerate(rows):
            y = P4.PREMISE_Y + (gap / 2 if len(rows) == 2 and j == 0 else -gap / 2 if len(rows) == 2 else 0)
            st = text_strip(f"premise{j}", row.upper(), 1, frames, size, (1, 1, 1, 1), y, 63 + j)
            st.outline_width = 0.2

    guard("grade", grade)
    guard("effects", effects)
    guard("labels", labels)
    if cstyle == "single-word":
        guard("captions", single_words)
    guard("premise", premise)


def thumbnail(p, sc, strips, out_path, font, synthetic_bold):
    """The video's thumbnail next to it: the chosen frame, no captions, the title big across the top."""
    th = p.get("thumb")
    if not th or not th.get("title"):
        return
    for st in list(strips):
        if st.type == "TEXT" or st.name.startswith("fx_"):  # no captions, labels or effects on the thumbnail
            st.mute = True
    t = strips.new_effect(name="thumb_title", type="TEXT", channel=30, frame_start=th["frame"], length=1)
    t.text = th["title"]
    if font:
        t.font = font
    t.use_bold = synthetic_bold
    t.font_size = 150 if len(th["title"]) <= 12 else 118 if len(th["title"]) <= 24 else 92
    t.color = (1.0, 0.85, 0.24, 1.0)
    t.location = (0.5, 0.79)
    t.anchor_x, t.anchor_y = "CENTER", "CENTER"
    t.alignment_x = "CENTER"
    t.wrap_width = 0.9
    t.use_outline = True
    t.outline_color = (0, 0, 0, 1)
    t.outline_width = 0.2
    t.use_shadow = True
    t.shadow_color = (0, 0, 0, 0.85)
    t.shadow_offset = 0.08
    sc.frame_set(th["frame"])
    r = sc.render
    r.image_settings.media_type = "IMAGE"
    r.image_settings.file_format = "PNG"
    name = "thumbnail.png" if os.path.basename(out_path) == "video.mp4" else os.path.splitext(os.path.basename(out_path))[0] + "-thumbnail.png"
    r.filepath = os.path.join(os.path.dirname(out_path), name)
    bpy.ops.render.render(write_still=True)
    print(f"THUMBNAIL {r.filepath} (frame {th['frame']})", flush=True)


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    main(a[0], a[1])
