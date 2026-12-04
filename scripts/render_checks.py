"""Integrity and delivery checks for a single locally controlled production run."""

import hashlib
import json
import math
import subprocess
from fractions import Fraction
from pathlib import Path

FPS = 24
DURATION = 30
BASE = "base_30s.avi"
TRACKS = "poi_tracks.json"
CANDIDATE = "candidate.mp4"
SHEET = "review.jpg"
PROOF = "render.json"


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def save(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_video(path, width, height):
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-count_frames",
        "-show_entries",
        "stream=width,height,avg_frame_rate,nb_read_frames,duration",
        "-of",
        "json",
        str(path),
    ]
    stream = json.loads(subprocess.check_output(cmd))["streams"][0]
    require((stream["width"], stream["height"]) == (width, height), "Video dimensions differ.")
    require(
        Fraction(stream["avg_frame_rate"]) == FPS
        and int(stream["nb_read_frames"]) == FPS * DURATION
        and abs(float(stream["duration"]) - DURATION) < 0.001,
        "Video timeline differs.",
    )


def check_capture(folder, project):
    tracks = load(folder / TRACKS)
    require(tracks["source"] == "google3d", "Photorealistic 3D capture required.")
    require(tracks["property"] == project["property"], "Property mismatch.")
    require(
        [{k: v for k, v in p.items() if k != "id"} for p in tracks["pois"]] == project["highlights"],
        "Landmarks differ from the capture request.",
    )
    size = (tracks["width"], tracks["height"])
    require(size in [(720, 1280), (1280, 720)], "Unexpected capture dimensions.")
    frames = tracks["frames"]
    require(
        len(frames) == FPS * DURATION and tracks["fps"] == FPS and tracks["duration_s"] == DURATION,
        "Capture timeline differs.",
    )
    for n, frame in enumerate(frames):
        require(
            frame["frame"] == n and abs(frame["t"] - n / FPS) < 0.001,
            "Missing or misordered track frame.",
        )
        require(
            frame["loaded"] and frame["visible_tiles"] > 0 and frame["credits_visible"],
            f"Missing visible 3D geometry or attribution at frame {n}.",
        )
        require(
            len(frame["camera"]) == 3 and all(map(math.isfinite, frame["camera"])),
            "Invalid camera pose.",
        )
    first, middle, last = [frames[i]["camera"] for i in (0, len(frames) // 2, -1)]
    require(
        last[2] - first[2] > 80 and len({tuple(p[:2]) for p in (first, middle, last)}) == 3,
        "An ascending, moving camera is required.",
    )
    check_video(folder / BASE, *size)
    return tracks


def require_capture_pair(folder, proof):
    for name in (BASE, TRACKS, "project.json"):
        require(digest(folder / name) == proof["files"][name], f"Capture mismatch: {name}")


def verify_run(folder, review_id):
    proof = load(folder / PROOF)
    require(
        proof["version"] == 1 and review_id == digest(folder / PROOF),
        "Review ID does not match this render.",
    )
    require_capture_pair(folder, proof)
    tracks = check_capture(folder, load(folder / "project.json"))
    for name in (CANDIDATE, SHEET):
        require(digest(folder / name) == proof["files"][name], f"Reviewed media changed: {name}")
    check_video(folder / CANDIDATE, tracks["width"], tracks["height"])
    return proof
