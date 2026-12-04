import json
import math
import os
import subprocess
from PIL import Image, ImageDraw


CAT_STYLE = {
    "mrt":         ("捷運", (234, 88, 12)),
    "park":        ("公園", (22, 163, 74)),
    "bus":         ("公車", (2, 132, 199)),
    "convenience": ("超商", (249, 115, 22)),
    "supermarket": ("採買", (217, 119, 6)),
    "school":      ("學區", (79, 70, 229)),
    "medical":     ("醫療", (225, 29, 72)),
    "bank":        ("金融", (5, 150, 105)),
}


def find_cjk_font(bold: bool = True) -> str:
    cands = (
        [
            r"C:\Windows\Fonts\msjhbd.ttc",
            r"C:\Windows\Fonts\msjh.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        ]
        if bold
        else [
            r"C:\Windows\Fonts\msjh.ttc",
            r"C:\Windows\Fonts\msjhbd.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
        ]
    )
    for c in cands:
        if os.path.exists(c):
            return c
    raise FileNotFoundError("No CJK font found. Install fonts-noto-cjk or Windows msjh.ttc.")


def probe_video(path: str) -> tuple[int, int, float, int]:
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration",
        "-show_entries", "format=duration",
        "-of", "json", path,
    ]
    info = json.loads(subprocess.check_output(cmd).decode("utf-8"))
    st = info["streams"][0]
    w, h = int(st["width"]), int(st["height"])
    num, den = st["r_frame_rate"].split("/")
    fps = float(num) / float(den)
    dur = float(st.get("duration") or info.get("format", {}).get("duration") or 30.0)
    nb = st.get("nb_frames")
    total_frames = int(nb) if (nb and nb.isdigit()) else max(1, int(round(dur * fps)))
    return w, h, fps, total_frames


def interp_tracks(frames_data: list[dict], u: float, sx: float, sy: float) -> tuple[float, dict]:
    """Interpolate tracked 2D POI coordinates at normalized time u in [0, 1]."""
    n = len(frames_data)
    if n == 0:
        return 0.0, {}
    fpos = max(0.0, min(float(n - 1), u * (n - 1)))
    i0 = int(math.floor(fpos))
    i1 = min(n - 1, i0 + 1)
    alpha = fpos - i0

    d0, d1 = frames_data[i0], frames_data[i1]
    alt_m = d0["alt_m"] * (1.0 - alpha) + d1["alt_m"] * alpha
    pts = {}
    for pid, p0 in d0["points"].items():
        p1 = d1["points"].get(pid, p0)
        vis = bool(p0["visible"] and p1["visible"])
        x = (p0["x"] * (1.0 - alpha) + p1["x"] * alpha) * sx
        y = (p0["y"] * (1.0 - alpha) + p1["y"] * alpha) * sy
        pts[pid] = {"x": x, "y": y, "visible": vis}
    return alt_m, pts


def clamp(v: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, v))


def draw_rounded_rect(draw: ImageDraw.ImageDraw, box, radius: int, fill, outline=None, width: int = 1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def resolve_overlaps(boxes: list[dict], w: int, h: int, pad_y: int = 10, fixed_obstacles: list[dict] | None = None):
    """Iterative vertical & horizontal repulsion so POI pills never overlap each other or fixed pin."""
    fixed_obstacles = fixed_obstacles or []
    for _ in range(18):
        moved = False
        for i in range(len(boxes)):
            a = boxes[i]
            # Repel away from fixed obstacles (e.g., main property pin)
            for obs in fixed_obstacles:
                dx = a["cx"] - obs["cx"]
                dy = a["cy"] - obs["cy"]
                min_x = (a["bw"] + obs["bw"]) * 0.5 + 14
                min_y = (a["bh"] + obs["bh"]) * 0.5 + pad_y
                if abs(dx) < min_x and abs(dy) < min_y:
                    push_y = (min_y - abs(dy)) + 4
                    a["cy"] += push_y if dy >= 0 else -push_y
                    moved = True
            for j in range(i + 1, len(boxes)):
                b = boxes[j]
                dx = a["cx"] - b["cx"]
                dy = a["cy"] - b["cy"]
                min_x = (a["bw"] + b["bw"]) * 0.5 + 10
                min_y = (a["bh"] + b["bh"]) * 0.5 + pad_y
                if abs(dx) < min_x and abs(dy) < min_y:
                    overlap_y = (min_y - abs(dy)) * 0.55
                    if dy >= 0:
                        a["cy"] += overlap_y
                        b["cy"] -= overlap_y
                    else:
                        a["cy"] -= overlap_y
                        b["cy"] += overlap_y
                    moved = True
        for b in boxes:
            b["cx"] = clamp(b["cx"], b["bw"] * 0.5 + 24, w - b["bw"] * 0.5 - 24)
            b["cy"] = clamp(b["cy"], b["bh"] * 0.5 + 115, h - b["bh"] * 0.5 - 70)
        if not moved:
            break


def load_cover_image(path: str, w: int, h: int, zoom: float = 1.0) -> Image.Image:
    im = Image.open(path).convert("RGB")
    iw, ih = im.size
    target_ratio = w / float(h)
    src_ratio = iw / float(ih)
    if src_ratio > target_ratio:
        nh = ih
        nw = int(ih * target_ratio)
    else:
        nw = iw
        nh = int(iw / target_ratio)
    cw = max(1, int(nw / zoom))
    ch = max(1, int(nh / zoom))
    x0 = (iw - cw) // 2
    y0 = (ih - ch) // 2
    return im.crop((x0, y0, x0 + cw, y0 + ch)).resize((w, h), Image.Resampling.LANCZOS)


def stitch_if_multiple(video_paths: list[str], out_dir: str) -> str:
    if len(video_paths) == 1:
        return video_paths[0]
    stitched = os.path.join(out_dir, "_stitched_input_30s.mp4")
    inputs = []
    chains = []
    for i, vp in enumerate(video_paths):
        inputs += ["-i", vp]
        chains.append(f"[{i}:v]fps=24,format=yuv420p,setsar=1[v{i}];")
    concat_in = "".join(f"[v{i}]" for i in range(len(video_paths)))
    flt = "".join(chains) + f"{concat_in}concat=n={len(video_paths)}:v=1:a=0[vout]"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error"] + inputs + [
            "-filter_complex", flt, "-map", "[vout]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
            stitched,
        ],
        check=True,
    )
    return stitched


def build_hybrid_lift_video(lift_clip: str, aerial_video: str, out_dir: str, out_w: int, out_h: int) -> str:
    """Splice 0-10s Google Flow real-storefront lift clip into 10-30s real Google Earth 3D aerial with smooth crossfade."""
    hybrid = os.path.join(out_dir, "_hybrid_lift_30s.mp4")
    _, _, _, _ = probe_video(lift_clip)
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-i", lift_clip,
        "-i", aerial_video,
        "-filter_complex",
        (
            f"[0:v]fps=24,scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},format=yuv420p,setsar=1,trim=0:10,setpts=PTS-STARTPTS[v0];"
            f"[1:v]fps=24,scale={out_w}:{out_h}:force_original_aspect_ratio=increase,crop={out_w}:{out_h},format=yuv420p,setsar=1,trim=9.4:30,setpts=PTS-STARTPTS[v1];"
            f"[v0][v1]xfade=transition=fade:duration=0.6:offset=9.4[vout]"
        ),
        "-map", "[vout]",
        "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p",
        hybrid,
    ]
    subprocess.run(cmd, check=True)
    return hybrid
