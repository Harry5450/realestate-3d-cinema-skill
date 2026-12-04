"""Production entry point for an authorized Google 3D property film (Python 3.11+)."""

import argparse
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from film_edit import compose
from render_checks import (
    BASE,
    CANDIDATE,
    PROOF,
    SHEET,
    TRACKS,
    FPS,
    check_capture,
    check_video,
    digest,
    load,
    require,
    save,
    verify_run,
)

HERE = Path(__file__).resolve().parent


def capture(args):
    require(args.rights_reference.strip(), "Enter the reference for your applicable video rights.")
    require("GOOGLE_MAPS_API_KEY" in os.environ, "Google 3D credential unavailable.")
    require(
        math.isfinite(args.ground_h) and math.isfinite(args.bearing), "Invalid camera height or bearing."
    )
    project = load(args.pois)
    prop = project["property"]
    require(-90 < prop["lat"] < 90 and -180 <= prop["lon"] <= 180, "Invalid coordinates.")
    candidates = list(project["highlights"])
    for item in sorted(project.get("all_pois", []), key=lambda p: p["dist_m"]):
        if not any(p["name"] == item["name"] for p in candidates):
            candidates.append(item)
    require(candidates, "Select at least one verified landmark before capture.")
    project["highlights"] = candidates[:8]
    folder = args.run.resolve()
    folder.mkdir(parents=True, exist_ok=False)
    save(folder / "project.json", project)
    subprocess.run(
        [
            sys.executable,
            str(HERE / "capture_realestate3d.py"),
            "--pois",
            str(folder / "project.json"),
            "--source",
            "google3d",
            "--segments",
            "1",
            "--aspect",
            args.aspect,
            "--duration",
            "30",
            "--fps",
            str(FPS),
            "--bearing",
            str(args.bearing),
            "--ground-h",
            str(args.ground_h),
            "--out-dir",
            str(folder),
        ],
        check=True,
    )
    tracks = check_capture(folder, project)
    require(
        (tracks["width"] > tracks["height"]) == (args.aspect == "16:9"),
        "Requested aspect differs from capture.",
    )
    proof = {
        "version": 1,
        "provider": "Google Maps Photorealistic 3D Tiles",
        "rights_reference": args.rights_reference,
        "aspect": args.aspect,
        "bearing": args.bearing,
        "ground_h": args.ground_h,
        "coordinates": [prop["lat"], prop["lon"]],
        "files": {name: digest(folder / name) for name in (BASE, TRACKS, "project.json")},
    }
    proof["edit"] = compose(folder, tracks, proof, args.contact, args.pin_label)
    check_video(folder / CANDIDATE, tracks["width"], tracks["height"])
    proof["files"].update({name: digest(folder / name) for name in (CANDIDATE, SHEET)})
    save(folder / PROOF, proof)
    print(f"Review {folder / SHEET} and {folder / CANDIDATE}. Review ID: {digest(folder / PROOF)}")


def publish(args):
    folder = args.run.resolve()
    proof = verify_run(folder, args.review_id)
    dest = args.delivery.resolve()
    require(not dest.exists(), "Choose an unused delivery directory.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as temp:
        staged = Path(temp) / "delivery"
        staged.mkdir()
        shutil.copyfile(folder / CANDIDATE, staged / "final.mp4")
        require(
            digest(staged / "final.mp4") == proof["files"][CANDIDATE],
            "Candidate changed during delivery.",
        )
        shutil.copyfile(folder / SHEET, staged / SHEET)
        require(digest(staged / SHEET) == proof["files"][SHEET], "Review sheet changed during delivery.")
        save(
            staged / "render-report.json",
            {
                **proof,
                "review_id": args.review_id,
                "visual_review": args.review_note,
                "final_sha256": proof["files"][CANDIDATE],
            },
        )
        staged.rename(dest)
    print(dest / "final.mp4")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    cap = sub.add_parser("capture", help="Capture, edit and prepare a review sheet.")
    cap.add_argument("--pois", type=Path, required=True)
    cap.add_argument("--run", type=Path, required=True, help="New run directory")
    cap.add_argument(
        "--ground-h", required=True, type=float, help="Site ground elevation, WGS84 ellipsoid metres"
    )
    cap.add_argument(
        "--bearing", required=True, type=float, help="Initial camera position azimuth viewed from site"
    )
    cap.add_argument("--aspect", choices=["9:16", "16:9"], default="9:16")
    cap.add_argument(
        "--rights-reference",
        required=True,
        help="Non-secret reference for confirmed property video rights",
    )
    cap.add_argument("--pin-label", default="本案")
    cap.add_argument("--contact", default="")
    pub = sub.add_parser("publish", help="Publish the exact visually reviewed cut.")
    pub.add_argument("--run", type=Path, required=True)
    pub.add_argument("--delivery", type=Path, required=True)
    pub.add_argument("--review-id", required=True)
    pub.add_argument(
        "--review-note",
        required=True,
        help="Record observed facade, parallax, POI legibility and attribution",
    )
    args = parser.parse_args()
    if args.action == "capture":
        capture(args)
    else:
        require(args.review_note.strip(), "Visual review required.")
        publish(args)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit(f"Production stopped: {exc}")
