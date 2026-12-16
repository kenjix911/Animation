"""Turns a scene plan's character look (assets/kit.json names) into an avatar spec for avatar.build().

A look: {body, height, skin, top, bottom, shoes, trim, outfit: [{item, color, trim}], headwear: {item, color, trim},
hair: {style, color}, beard: {style, color}, special, face_style}. Anything missing gets a sensible default; unknown
names are ignored (the validator reports them earlier)."""

from common import load_json

KIT = load_json("assets/kit.json")
FACES = {k: v for k, v in load_json("assets/face-styles.json").items() if not k.startswith("_")}
SPECIAL_SKIN = {"skeleton": "#ECE6D6", "ghost": "#EEF4FF", "zombie": "#86A870", "robot": "#9AA3AD", "vampire": "#ECE4EC", "alien": "#86D07E"}
SPECIAL_FACE = {"skeleton": "skeleton", "ghost": "ghost", "zombie": "zombie", "robot": "robot", "vampire": "vampire", "alien": "alien"}
LONG_SLEEVES = {"shirt", "hoodie", "jacket", "suit", "robe", "toga", "cloak", "armor", "lab-coat", "uniform"}
FULL_BODY = {"robe", "toga"}  # the colour of the whole body, legs included
# how near the skin each thing is worn (inner first, outer over it, then what hangs on top); src/lib/dress.ts reads
# the same order to know which colour shows
LAYER = {"t-shirt": 0, "shirt": 0, "dress": 0, "overalls": 0, "hoodie": 1, "jacket": 1, "suit": 1, "uniform": 1, "lab-coat": 1,
         "armor": 1, "robe": 1, "toga": 1, "cloak": 1}
# the boy and girl rigs are exactly as tall as the man and woman (5.05, the same head): at 1.0 a twelve-year-old read
# as a grown-up beside an adult (the Blackwood video, 2026-12-08). 0.85: a child about 150 cm next to 175. The classic
# "kid" (Starter 2.0, the bedroom preset's sleepers) stays as it is: its beds and shots are fitted to it.
SCALE = {"kid": 1.0, "boy": 0.85, "girl": 0.85, "man": 1.0, "woman": 1.0, "blocky": 1.0, "strong": 1.2}


def _shade(hex_color, f):
    h = hex_color.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    c = [max(0, min(255, int(v * f if f < 1 else v + (255 - v) * (f - 1)))) for v in c]
    return "#%02X%02X%02X" % tuple(c)


def _hex(v, default):
    return v if isinstance(v, str) and v.startswith("#") and len(v) == 7 else default


def spec_for(look):
    look = look or {}
    body = look.get("body") if look.get("body") in KIT["bodies"] else "man"
    special = look.get("special") if look.get("special") in KIT["specials"] else "none"
    skin = _hex(look.get("skin"), SPECIAL_SKIN.get(special, "#F1C27D"))
    if special in SPECIAL_SKIN and not look.get("skin"):
        skin = SPECIAL_SKIN[special]
    outfit = [{"item": o["item"], "color": _hex(o.get("color"), "#FFFFFF"), **({"trim": o["trim"]} if _hex(o.get("trim"), None) else {})}
              for o in (look.get("outfit") or []) if isinstance(o, dict) and o.get("item") in KIT["outfits"]]  # bad colours never reach Blender
    top = _hex(look.get("top"), skin if special == "skeleton" and not outfit else "#2F7DE1")
    bottom = _hex(look.get("bottom"), skin if special == "skeleton" and not outfit else "#2B3245")
    stripe = _hex(look.get("trim"), top)
    details, dc, skirt_to = [], {}, 0.48
    # worn in layers whatever the plan's order: what goes over (a jacket, a uniform) covers what goes under (a t-shirt).
    # The facts plan listed jacket then t-shirt for all three men and the t-shirts won: three men in one orange
    outfit.sort(key=lambda o: LAYER.get(o["item"], 2))
    for o in outfit:
        c = _hex(o.get("color"), "#FFFFFF")
        tr = _hex(o.get("trim"), None)
        it = o["item"]
        if it in FULL_BODY:  # robe or toga: one colour head to toe, a trim band down the front, a V neck, cuffs, a hem
            top = bottom = c
            stripe = tr or "#D4AF37"
            details += ["front_stripe", "collar_v", "cuffs", "hem"]
        elif it == "dress":
            top = c
            stripe = tr or _shade(c, 0.75)
            details += ["skirt", "bare_shins", "hem", "belt"]
            dc.update(belt=tr or _shade(c, 0.7), buckle=tr or _shade(c, 0.6))
        elif it == "lab-coat":
            top = c
            stripe = _shade(c, 0.8)
            details += ["skirt", "front_stripe", "pocket", "buttons"]
            skirt_to = 0.5
        elif it == "suit":
            top = bottom = c
            details += ["v_neck", "tie", "buttons"]
            dc.update(under="#F4F4F4", tie=tr or "#B3122E", button=_shade(c, 0.7))
        elif it == "jacket":
            dc["under"] = _hex(look.get("top"), top if any(x["item"] in ("t-shirt", "shirt") for x in outfit) else "#F4F4F4")
            top = c
            details += ["v_neck"]
        elif it == "hoodie":
            top = c
            details += ["zip", "pouch"]
        elif it == "shirt":
            top = c
            details += ["buttons", "pocket"]
        elif it == "t-shirt":
            top = c
        elif it == "uniform":
            top = c
            stripe = tr or "#D4AF37"
            details += ["buttons", "belt", "pocket", "pant_stripe"]
            dc.update(button=stripe, belt="#2A2A2A", buckle=stripe)
        elif it == "armor":
            top = c
            details += ["plates"]
        elif it == "apron":
            details += ["apron"]
            dc["apron"] = c
        elif it == "overalls":
            bottom = c
            details += ["bib"]
        elif it == "sash":
            details += ["sash"]
            dc["sash"] = c
        elif it == "belt":
            details += ["belt"]
            dc.update(belt=c if c != "#FFFFFF" else _hex(o.get("trim"), "#3A2A1E"), buckle="#D4AF37")
    dc.setdefault("shade", _shade(top, 0.9))  # pockets and seams: a gentle shade of the cloth, not a grey patch
    head = look.get("headwear") or {}
    if isinstance(head, str):
        head = {"item": head}
    hat = head.get("item") if head.get("item") in KIT["headwear"] else None
    hair = look.get("hair") or {}
    if isinstance(hair, str):
        hair = {"style": hair}
    beard = look.get("beard") or {}
    if isinstance(beard, str):
        beard = {"style": beard}
    # half-filled by the plan (a colour, no style): a plain choice for the body, never a bald head by accident.
    # "none" stays none: that one was asked for.
    if not hair.get("style") and special == "none":
        hair = {"color": beard.get("color"), **hair, "style": "long" if body in ("woman", "girl") else "short"}  # (the beard's colour)
    if beard.get("color") and not beard.get("style") and body in ("man", "strong", "blocky"):
        beard = {**beard, "style": "short"}
    style = look.get("face_style") if look.get("face_style") in FACES else SPECIAL_FACE.get(special) or (
        "kid" if body in ("kid", "boy", "girl") else "woman" if body == "woman" else "man")
    try:
        h = max(0.8, min(1.3, float(look.get("height") or 1.0)))
    except (TypeError, ValueError):
        h = 1.0
    return {
        "rig": KIT["bodies"][body],
        "scale": SCALE[body] * h,
        "colors": {"skin": skin, "shirt": top, "stripe": stripe, "pants": bottom, "shoes": _hex(look.get("shoes"), "#2A2A2A" if special != "skeleton" else skin)},
        "hair": None if hair.get("style") in (None, "none") or special in ("skeleton", "robot") else
                {"style": hair["style"] if hair["style"] in KIT["hair"] else "short", "color": _hex(hair.get("color"), "#3A2418")},
        "beard": {"style": beard["style"], "color": _hex(beard.get("color"), "#6A5A4A")} if beard.get("style") in KIT["beards"] and beard.get("style") != "none" else None,
        "accessory": hat if hat and hat != "none" else None,
        "accessory_color": _hex(head.get("color"), "#FFFFFF"),
        "accessory_trim": _hex(head.get("trim"), None) if head.get("trim") else None,
        "outfit_items": [o for o in outfit if o["item"] in ("robe", "toga", "cape", "cloak", "collar")],  # the rest is painted on
        "wearing": [o["item"] for o in outfit],  # everything worn (the shoes go with it: boots with a uniform)
        "details": details,
        "detail_colors": dc,
        "skirt_to": skirt_to,
        "sleeves": "long" if any(o["item"] in LONG_SLEEVES for o in outfit) or look.get("sleeves") == "long" else "short",
        "special": special,
        "glow_shoes": False,
        "face_ink": None,
        "faces": dict(FACES[style]),
    }
