"""Live, machine-readable progress for a job: jobs/<id>/progress.json.

The Mac app (and anyone with `cat`) can see exactly where a render is: which stage, which
frame, how fast, how long is left, the latest frame, and the visual-check result.
Written atomically (temp file + rename) so readers never see half a file.
"""

import json
import os
import time

STAGES = [
    ("voice", "Voice"),
    ("timing", "Timing"),
    ("build", "Build scene"),
    ("check", "Visual check"),
    ("render", "Render frames"),
    ("effects", "Effects"),
    ("compose", "Captions, sound and encode"),
    ("done", "Done"),
]


class Progress:
    def __init__(self, job_dir, total_frames, label="", keep_earlier=True):
        self.path = os.path.join(job_dir, "progress.json")
        os.makedirs(job_dir, exist_ok=True)
        earlier = None
        if keep_earlier and os.path.exists(self.path):  # make.ts already ran voice + timing
            try:
                with open(self.path, encoding="utf-8") as fh:
                    earlier = json.load(fh)
            except (OSError, ValueError):
                earlier = None
        self.state = {
            "label": label,
            "pid": os.getpid(),
            "stages": [{"id": s, "title": t, "status": "pending"} for s, t in STAGES],
            "stage": None,
            "frame": 0,
            "total_frames": total_frames,
            "fps": None,
            "eta_seconds": None,
            "latest_frame": None,
            "message": "",
            "check": None,
            "started_at": time.time(),
            "updated_at": time.time(),
            "status": "running",
        }
        self._render_t0 = None
        self._rendered = 0
        if earlier and earlier.get("status") == "running":
            done = {s["id"]: s["status"] for s in earlier.get("stages", [])}
            for s in self.state["stages"]:
                if done.get(s["id"]) == "done":
                    s["status"] = "done"
            self.state["started_at"] = earlier.get("started_at", self.state["started_at"])
            self.state["pid"] = earlier.get("pid", self.state["pid"])  # the make.ts process owns the job
        self.write()

    def write(self):
        """Progress is for the app's live view: it must never stop a render. On Windows the app reading the file
        at the same moment blocks a replace for a few milliseconds (WinError 5), so retry, then write in place,
        then give up quietly until the next update."""
        self.state["updated_at"] = time.time()
        tmp = f"{self.path}.{os.getpid()}.tmp"  # two runs never share a temp file
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.state, fh)
            for attempt in range(8):
                try:
                    os.replace(tmp, self.path)
                    return
                except PermissionError:
                    time.sleep(0.05 * (attempt + 1))
            with open(self.path, "w", encoding="utf-8") as fh:  # still busy: write it directly this once
                json.dump(self.state, fh)
        except OSError as e:
            print(f"PROGRESS couldn't update progress.json this time: {e}", flush=True)
        finally:
            try:
                if os.path.exists(tmp):
                    os.remove(tmp)
            except OSError:
                pass

    def stage(self, sid, message=""):
        found = False
        for s in self.state["stages"]:
            if s["id"] == sid:
                s["status"] = "active"
                s["started_at"] = time.time()
                found = True
            elif not found:
                if s["status"] in ("pending", "active"):
                    s["status"] = "done"
        self.state["stage"] = sid
        self.state["message"] = message
        if sid == "done":
            for s in self.state["stages"]:
                s["status"] = "done"
            self.state["status"] = "done"
        self.write()

    def frame(self, f, path):
        """f: frames done so far, by every Blender process (two render together on a strong PC). The speed is all of
        them over the time since this run's first frame: counting only this process's own frames halved it, and the
        time left came out double (owner, 2026-12-08: "it's going to take over 2 hours")."""
        now = time.time()
        if self._render_t0 is None:
            self._render_t0, self._f0 = now, f
        self._rendered += 1
        elapsed = max(1e-6, now - self._render_t0)
        fps = (f - self._f0) / elapsed if f - self._f0 >= 2 else None
        self.state.update(frame=f, latest_frame=path, fps=fps,
                          eta_seconds=(self.state["total_frames"] - f) / fps if fps else None,
                          message=f"Frame {f} of {self.state['total_frames']}")
        self.write()

    def checked(self, report):
        self.state["check"] = {"pass": report["pass"], "errors": report["errors"], "warnings": report["warnings"],
                               "issues": report["issues"][:50]}
        self.write()

    def finish_check(self, message, mode="check"):
        """Check-only or storyboard run: build and check are done, the rest never ran (shown as skipped, not done).
        mode "storyboard": the stills are made and wait for the owner (owner, 2026-12-08: the storyboard's stills
        left "Render frames" marked as running, and a finished storyboard looked stuck)."""
        for s in self.state["stages"]:
            if s["id"] in ("build", "check"):
                s["status"] = "done"
            elif s["status"] in ("pending", "active"):
                s["status"] = "skipped"
        self.state.update(stage="check", status="done", message=message, mode=mode)
        self.write()

    def fail(self, message):
        for s in self.state["stages"]:
            if s["status"] == "active":
                s["status"] = "failed"
        self.state["status"] = "failed"
        self.state["message"] = message
        self.write()
