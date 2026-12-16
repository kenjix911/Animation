"""Every place a story can be filmed in. A place module provides the same things the bedroom does:
COLLECTION, ROOM (camera bounds), BEDS, STAND, CONFRONT, LURK, INSERTS, choose(seed), build(), lights(scary).
Add a place here and in assets/vocabulary.json (places + world_objects), and the writer can use it."""

import backyard
import bedroom
import canyon
import cave

REGISTRY = {"bedroom": bedroom, "backyard": backyard, "cave": cave, "canyon": canyon}


def for_story(story):
    """The place of the story (one per video for now): story.setting, else the first shot's place."""
    names = [sh.get("place") for b in story.get("beats", []) for sh in b.get("shots", []) if sh.get("place")]
    name = story.get("setting") or (names[0] if names else "bedroom")
    place = REGISTRY.get(name, bedroom)
    if hasattr(place, "SCARY"):
        place.SCARY = story.get("preset") == "scary"
    return place
