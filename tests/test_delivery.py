import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
from film_edit import plan_cards
from produce import main
from render_checks import BASE, TRACKS, check_capture, digest, require_capture_pair, save


def fixture():
    prop = {"lat": 23.9, "lon": 120.68}
    poi = {"name": "Library", "dist_m": 200, "category": "library"}
    points = {"poi_0": {"x": 360, "y": 590, "visible": True}}
    frames = [
        {
            "t": round(i / 24, 3),
            "frame": i,
            "loaded": True,
            "visible_tiles": 2,
            "credits_visible": True,
            "points": points,
            "camera": [120 + i / 1e6, 24, 30 + i / 4],
        }
        for i in range(720)
    ]
    return (
        {"property": prop, "highlights": [poi]},
        {
            "source": "google3d",
            "width": 720,
            "height": 1280,
            "fps": 24,
            "duration_s": 30,
            "frames": frames,
            "property": prop,
            "pois": [dict(poi, id="poi_0")],
        },
    )


class DeliveryTests(unittest.TestCase):
    def test_render_gates(self):
        project, tracks = fixture()
        cases = [
            ("wrong provider", lambda t: t.update(source="nlsc-ortho")),
            ("portrait cropped", lambda t: t.update(height=720)),
            ("missing tile", lambda t: t["frames"][100].update(visible_tiles=0)),
            ("timeout", lambda t: t["frames"][200].update(loaded=False)),
            ("cropped attribution", lambda t: t["frames"][300].update(credits_visible=False)),
            ("different property", lambda t: t.update(property={"lat": 0, "lon": 0})),
            ("truncated tracks", lambda t: t["frames"].pop()),
            ("static camera", lambda t: [f.update(camera=[0, 0, 10]) for f in t["frames"]]),
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, mutate in cases:
                with self.subTest(name=name):
                    _, tracks = fixture()
                    mutate(tracks)
                    save(root / TRACKS, tracks)
                    with self.assertRaises(ValueError):
                        check_capture(root, project)

    def test_substituted_media(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name in (BASE, TRACKS, "project.json"):
                (root / name).write_bytes(name.encode())
            proof = {"files": {n: digest(root / n) for n in (BASE, TRACKS, "project.json")}}
            require_capture_pair(root, proof)
            for name in (BASE, TRACKS, "project.json"):
                with self.subTest(name=name):
                    (root / name).write_bytes(b"other material")
                    with self.assertRaises(ValueError):
                        require_capture_pair(root, proof)
                    (root / name).write_bytes(name.encode())

    def test_missing_credentials(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp) / "run"
            argv = [
                "produce.py",
                "capture",
                "--ground-h",
                "12",
                "--bearing",
                "45",
                "--run",
                str(folder),
                "--pois",
                "unused",
                "--rights-reference",
                "test fixture",
            ]
            with patch.dict(os.environ, clear=True), patch.object(sys, "argv", argv):
                with self.assertRaisesRegex(ValueError, "credential"):
                    main()
            self.assertFalse(folder.exists())

    def test_safe_labels(self):
        _, tracks = fixture()
        self.assertEqual(len(plan_cards(tracks)), 1)
        tracks["frames"][0]["points"]["poi_0"]["y"] = 1200
        with self.assertRaisesRegex(ValueError, "No landmark"):
            plan_cards(tracks)

    def test_preview_entry_points_reserve_final(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "project.json"
            cfg.write_text(json.dumps({"output_9x16": "final.mp4"}))
            for script, args in (
                ("compose_overlays.py", ["--tracks", "unused", "--out", "final.mp4"]),
                ("compose_flow_video.py", ["--config", str(cfg)]),
            ):
                res = subprocess.run([sys.executable, str(SCRIPTS / script), *args], capture_output=True)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn(b"produce.py publish", res.stderr)


if __name__ == "__main__":
    unittest.main()
