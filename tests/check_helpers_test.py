# Round 3 (2026-12-11): the picture check's new helpers, without Blender (bpy and mathutils stood in).
# Run: python tests/check_helpers_test.py
import os, sys, types
for name in ["bpy", "bpy_extras", "bpy_extras.object_utils", "mathutils", "mathutils.bvhtree"]:
    sys.modules[name] = types.ModuleType(name)
sys.modules["bpy_extras.object_utils"].world_to_camera_view = None
class V(tuple):
    def __new__(c, v=(0,0,0)): return tuple.__new__(c, v)
    def normalized(self): return self
sys.modules["mathutils"].Vector = V
sys.modules["mathutils.bvhtree"].BVHTree = object
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src", "blender"))
import check
assert check._name_words({"id": "king-reginald", "name": "King Reginald"}) == {"reginald"}, check._name_words({"id": "king-reginald", "name": "King Reginald"})
assert check._name_words({"id": "thomas", "name": "Thomas Farriner"}) == {"thomas", "farriner"}
assert check._name_words({"id": "kings-guard", "name": "The King's Guards"}) == {"kings", "guard", "guards"}, check._name_words({"id": "kings-guard", "name": "The King's Guards"})
assert check.FIRE_SAID.search("flames filled the lane")
assert not check.FIRE_SAID.search("the baker fired his oven")
# 2026-12-15: every place's set is checked on its own shots, whatever frame the check starts on (it checked only the
# place shown at the start: the marching statues' sunrise stalls shimmered unseen unless it started in the plaza)
runs = [[1, 100, "cellar"], [101, 300, "plaza"], [301, 400, "cellar"]]
assert [check._place_at(runs, f) for f in (0, 1, 100, 101, 300, 301, 999)] == ["cellar", "cellar", "cellar", "plaza", "plaza", "cellar", "cellar"]
assert check._place_at([], 5) is None
shots = [{"f0": 101, "n": 200, "index": 1}, {"f0": 1, "n": 100, "index": 0}, {"f0": 301, "n": 100, "index": 2}]
firsts = check._first_shots(runs, shots)
assert list(firsts) == ["cellar", "plaza"] and [s["index"] for s in firsts.values()] == [0, 1], firsts
assert check._first_shots([], shots) == {None: shots[1]}  # one place: its set is told on the first shot, as before
own = {"cellar": {"crate"}, "plaza": {"stall"}}
owned = {"crate", "stall"}
assert check._in_place("stall", True, "plaza", own, owned)  # hidden only because the check started in the cellar
assert not check._in_place("stall", False, "cellar", own, owned)
assert check._in_place("lamp", False, "cellar", own, owned) and not check._in_place("lamp", True, "cellar", own, owned)
assert check._in_place("bed", False, None, {}, set()) and not check._in_place("bed", True, None, {}, set())
assert check._saved_places({}) == ([], {})
assert check._saved_places({"place_runs": "[[1, 9, \"a\"]]", "place_own": "{\"a\": [\"x\"]}"}) == ([[1, 9, "a"]], {"a": {"x"}})
print("check helpers: ok")
