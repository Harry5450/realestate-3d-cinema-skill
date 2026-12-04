#!/usr/bin/env python3
"""
30-Second Real Estate 3D Aerial Capturer + Per-Frame 3D->2D POI Tracker
=======================================================================
Reads property_pois.json (from fetch_tw_property.py), flies a smooth 30-second
3-act real-estate trajectory (street facade -> 500m amenities -> 900m panorama),
captures clean frames (no text, ready for AI V2V), splits into 2x15s or 3x10s
segments if requested, and exports exact per-frame 2D screen coordinates for
every POI into poi_tracks.json for razor-sharp Chinese overlay composition.

Supports:
  --source google3d   (Google Photorealistic 3D Tiles, requires GOOGLE_MAPS_API_KEY)
  --source nlsc-ortho (FREE Taiwan MOI NLSC Orthophoto WMTS, zero API key needed!)
  --aspect 16:9       (1280x720 landscape for 591 / YouTube / Facebook)
  --aspect 9:16       (720x1280 vertical for IG Reels / YT Shorts / TikTok)
"""

import argparse
import asyncio
import base64
import http.server
import io
import json
import os
import shutil
import socketserver
import struct
import threading
import time
import urllib.parse
from PIL import Image
from playwright.async_api import async_playwright


def write_mjpeg_avi(output_path: str, jpeg_frames: list[bytes], width: int, height: int, fps: int):
    num_frames = len(jpeg_frames)
    usec_per_frame = int(1_000_000 / fps)
    max_frame_size = max(len(f) for f in jpeg_frames)

    movi_buf = io.BytesIO()
    movi_buf.write(b"movi")
    idx_entries = []
    offset = 4
    for frame in jpeg_frames:
        size = len(frame)
        movi_buf.write(b"00dc")
        movi_buf.write(struct.pack("<I", size))
        movi_buf.write(frame)
        pad = size & 1
        if pad:
            movi_buf.write(b"\x00")
        idx_entries.append((b"00dc", 0x10, offset, size))
        offset += 8 + size + pad
    movi_data = movi_buf.getvalue()

    idx_buf = io.BytesIO()
    for cid, flags, off, sz in idx_entries:
        idx_buf.write(cid)
        idx_buf.write(struct.pack("<III", flags, off, sz))
    idx_data = idx_buf.getvalue()

    avih = struct.pack(
        "<14I", usec_per_frame, max_frame_size * fps, 0, 0x10,
        num_frames, 0, 1, max_frame_size, width, height, 0, 0, 0, 0,
    )
    strh = (
        b"vidsMJPG"
        + struct.pack("<IHHIIIIIIII", 0, 0, 0, 0, 1, fps, 0, num_frames, max_frame_size, 0, 0)
        + struct.pack("<hhhh", 0, 0, width, height)
    )
    strf = struct.pack("<IiiHH4sIiiII", 40, width, height, 1, 24, b"MJPG", width * height * 3, 0, 0, 0, 0)

    def make_chunk(tag: bytes, payload: bytes) -> bytes:
        pad = b"\x00" if (len(payload) & 1) else b""
        return tag + struct.pack("<I", len(payload)) + payload + pad

    def make_list(lt: bytes, payload: bytes) -> bytes:
        body = lt + payload
        pad = b"\x00" if (len(body) & 1) else b""
        return b"LIST" + struct.pack("<I", len(body)) + body + pad

    strl = make_list(b"strl", make_chunk(b"strh", strh) + make_chunk(b"strf", strf))
    hdrl = make_list(b"hdrl", make_chunk(b"avih", avih) + strl)
    movi_list = b"LIST" + struct.pack("<I", len(movi_data)) + movi_data
    idx1_chunk = make_chunk(b"idx1", idx_data)
    riff_body = b"AVI " + hdrl + movi_list + idx1_chunk

    with open(output_path, "wb") as f:
        f.write(b"RIFF")
        f.write(struct.pack("<I", len(riff_body)))
        f.write(riff_body)


def find_chrome() -> str | None:
    for cand in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if os.path.exists(cand):
            return cand
    return shutil.which("google-chrome") or shutil.which("chromium")


async def capture_all(args, prop_data: dict, viewer_dir: str, source: str, api_key: str):
    prop = prop_data["property"]
    highlights = prop_data.get("highlights", [])

    if args.aspect == "9:16":
        cap_w, cap_h = 360, 640
        out_w, out_h = 720, 1280
        default_fov = 62.0
    else:
        cap_w, cap_h = 640, 360
        out_w, out_h = 1280, 720
        default_fov = 70.0

    scale_x = out_w / float(cap_w)
    scale_y = out_h / float(cap_h)

    total_frames = args.duration * args.fps

    # Start HTTP server serving viewer_dir
    orig_cwd = os.getcwd()
    os.chdir(viewer_dir)

    class QuietHandler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    httpd = socketserver.TCPServer(("127.0.0.1", 0), QuietHandler)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    qs = urllib.parse.urlencode({
        "source": source,
        "key": api_key,
        "lat": prop["lat"],
        "lon": prop["lon"],
        "ground_h": args.ground_h if args.ground_h is not None else prop.get("ground_h", 22.0),
        "bearing": args.bearing,
        "fov": args.fov if args.fov else default_fov,
        "sse": args.sse,
    })

    pois_for_js = [
        {
            "id": f"poi_{i}",
            "lat": h["lat"],
            "lon": h["lon"],
            "alt_offset": 18.0 if source == "google3d" else 4.0,
        }
        for i, h in enumerate(highlights)
    ]

    frames: list[bytes] = []
    track_frames: list[dict] = []

    try:
        async with async_playwright() as p:
            launch_kwargs = dict(
                headless=True,
                args=[
                    "--use-gl=angle",
                    "--use-angle=swiftshader",
                    "--enable-webgl",
                    "--ignore-gpu-blocklist",
                    "--no-sandbox",
                ],
            )
            chrome = find_chrome()
            if chrome:
                launch_kwargs["executable_path"] = chrome

            browser = await p.chromium.launch(**launch_kwargs)
            page = await browser.new_page(viewport={"width": cap_w, "height": cap_h})
            await page.goto(f"http://127.0.0.1:{port}/viewer_template.html?{qs}", wait_until="domcontentloaded")
            await page.wait_for_function("window.RE_READY === true || window.RE_ERROR !== null", timeout=60000)
            err = await page.evaluate("window.RE_ERROR")
            if err:
                raise RuntimeError(f"CesiumJS error: {err}")

            await page.evaluate("pois => window.setPois(pois)", pois_for_js)

            if not args.tracks_only:
                print(f"[1/2] Pre-caching tiles ({source}) across 3 acts...", flush=True)
                for u_warm in (0.95, 0.55, 0.15):
                    t0 = time.time()
                    res = await page.evaluate(f"window.setFrame({u_warm}, 55)")
                    print(f"  warm u={u_warm}: loaded={res['loaded']} alt={res['alt']}m ({time.time()-t0:.1f}s)", flush=True)

            print(f"[2/2] {'Projecting tracks' if args.tracks_only else 'Capturing'} {total_frames} frames ({args.duration}s @ {args.fps}fps, {out_w}x{out_h})...", flush=True)
            t_cap = time.time()
            for f in range(total_frames):
                u = f / float(max(1, total_frames - 1))
                if args.tracks_only:
                    res = await page.evaluate(f"window.setFrame({u:.6f}, 0)")
                else:
                    res = await page.evaluate(f"""async () => {{
                        const r = await window.setFrame({u:.6f}, 0);
                        const c = document.querySelector('#cesiumContainer canvas');
                        r.dataUrl = c.toDataURL('image/jpeg', 0.90);
                        return r;
                    }}""")
                    raw_jpg = base64.b64decode(res["dataUrl"].split(",", 1)[1])
                    if (cap_w, cap_h) != (out_w, out_h):
                        im = Image.open(io.BytesIO(raw_jpg)).resize((out_w, out_h), Image.Resampling.LANCZOS)
                        buf = io.BytesIO()
                        im.save(buf, format="JPEG", quality=88)
                        frames.append(buf.getvalue())
                    else:
                        frames.append(raw_jpg)

                # Scale projected coordinates to output video dimensions
                scaled_proj = {}
                for pid, pt in res["projected"].items():
                    scaled_proj[pid] = {
                        "x": round(pt["x"] * scale_x, 1),
                        "y": round(pt["y"] * scale_y, 1),
                        "visible": pt["visible"],
                    }
                track_frames.append({
                    "frame": f,
                    "t": round(f / float(args.fps), 3),
                    "u": round(u, 5),
                    "alt_m": res["alt"],
                    "points": scaled_proj,
                })

                if (f + 1) % 30 == 0 or f == 0 or f == total_frames - 1:
                    print(f"  processed {f+1}/{total_frames} (t={f/args.fps:.1f}s, alt={res['alt']}m, elapsed={time.time()-t_cap:.1f}s)", flush=True)

            await browser.close()
    finally:
        httpd.shutdown()
        os.chdir(orig_cwd)

    return frames, track_frames, out_w, out_h


def main():
    parser = argparse.ArgumentParser(description="Capture 30s Real Estate 3D aerial video + POI 2D tracks")
    parser.add_argument("--pois", required=True, help="Path to property_pois.json from fetch_tw_property.py")
    parser.add_argument("--source", choices=["auto", "google3d", "nlsc-ortho"], default="auto")
    parser.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9")
    parser.add_argument("--duration", type=int, default=30, help="Total video duration in seconds (default: 30)")
    parser.add_argument("--fps", type=int, default=10, help="Capture FPS (default: 10)")
    parser.add_argument("--segments", type=int, default=2, help="Number of AI V2V segments to split into (2=2x15s, 3=3x10s, 1=full)")
    parser.add_argument("--bearing", type=float, default=210.0, help="Starting approach bearing in degrees")
    parser.add_argument("--ground-h", type=float, default=None, help="Override WGS84 ellipsoid height in meters")
    parser.add_argument("--fov", type=float, default=0.0, help="Optional camera FOV override")
    parser.add_argument("--sse", type=float, default=10.0, help="Cesium maximumScreenSpaceError")
    parser.add_argument("--tracks-only", action="store_true", help="Only compute poi_tracks.json without capturing video frames (fast POI update)")
    parser.add_argument("--out-dir", required=True, help="Output directory for AVI segments + poi_tracks.json")
    args = parser.parse_args()

    with open(args.pois, "r", encoding="utf-8") as f:
        prop_data = json.load(f)

    api_key = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
    if args.source == "auto":
        source = "google3d" if api_key else "nlsc-ortho"
    elif args.source == "google3d" and not api_key:
        raise SystemExit("ERROR: --source google3d requires GOOGLE_MAPS_API_KEY in environment (or use --source nlsc-ortho for free preview).")
    else:
        source = args.source

    viewer_dir = os.path.dirname(os.path.abspath(__file__))
    frames, track_frames, out_w, out_h = asyncio.run(capture_all(args, prop_data, viewer_dir, source, api_key))

    os.makedirs(args.out_dir, exist_ok=True)
    seg_paths = []
    if not args.tracks_only:
        full_avi = os.path.join(args.out_dir, f"base_{args.duration}s.avi")
        write_mjpeg_avi(full_avi, frames, out_w, out_h, args.fps)
        print(f"[SAVED] Full video: {full_avi} ({os.path.getsize(full_avi)/1048576:.2f} MB)")

        if args.segments > 1:
            n = len(frames)
            chunk = n // args.segments
            for s in range(args.segments):
                start_i = s * chunk
                end_i = n if s == args.segments - 1 else (s + 1) * chunk
                seg_path = os.path.join(args.out_dir, f"seg{s+1}_{args.duration//args.segments}s.avi")
                write_mjpeg_avi(seg_path, frames[start_i:end_i], out_w, out_h, args.fps)
                seg_paths.append(seg_path)
                print(f"[SAVED] Segment {s+1}/{args.segments}: {seg_path} ({len(frames[start_i:end_i])} frames)")

    tracks_out = os.path.join(args.out_dir, "poi_tracks.json")
    pois_meta = []
    for i, h in enumerate(prop_data.get("highlights", [])):
        item = dict(h)
        item["id"] = f"poi_{i}"
        pois_meta.append(item)

    with open(tracks_out, "w", encoding="utf-8") as f:
        json.dump({
            "source": source,
            "width": out_w,
            "height": out_h,
            "fps": args.fps,
            "duration_s": args.duration,
            "segments": seg_paths,
            "radii": prop_data.get("radii", {"near_m": 300, "anchor_m": 900}),
            "property": prop_data["property"],
            "pois": pois_meta,
            "frames": track_frames,
        }, f, ensure_ascii=False, indent=2)
    print(f"[SAVED] Tracks: {tracks_out}")


if __name__ == "__main__":
    main()
