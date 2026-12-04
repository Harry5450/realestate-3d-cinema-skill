"""Parameterized post-production composer for 3D + Google Flow real-estate reels (16:9 + 9:16)."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path
from typing import Any, Iterable

from PIL import Image, ImageDraw, ImageFont

FONT_BOLD = r"C:\Windows\Fonts\msjhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msjh.ttc"
W16, H16, FPS = 1280, 720, 24
W9, H9 = 1080, 1920


def load_font(path: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(path, size=size)


def fade_alpha(t: float, start: float, end: float, fade: float = 0.4) -> float:
    if t < start or t > end:
        return 0.0
    if t < start + fade:
        return (t - start) / fade
    if t > end - fade:
        return max(0.0, (end - t) / fade)
    return 1.0


def interpolate_pin(t: float, keyframes: list[list[float]]) -> tuple[int, int]:
    if t <= keyframes[0][0]:
        return int(keyframes[0][1]), int(keyframes[0][2])
    for (t0, x0, y0), (t1, x1, y1) in zip(keyframes, keyframes[1:]):
        if t <= t1:
            r = (t - t0) / (t1 - t0)
            return int(x0 + (x1 - x0) * r), int(y0 + (y1 - y0) * r)
    return int(keyframes[-1][1]), int(keyframes[-1][2])


def render_smooth_intro(intro_img: Path, out_mp4: Path, width: int, height: int, duration: float = 2.5) -> None:
    """Render a jitter-free subpixel Ken Burns intro clip using Pillow BICUBIC."""
    src = Image.open(intro_img).convert("RGB")
    sw, sh = src.size
    ratio = width / height
    crop_h, crop_w = (float(sh), sh * ratio) if sw / sh > ratio else (sw / ratio, float(sw))
    cx, cy = sw / 2.0, sh / 2.0
    n_frames = int(round(duration * FPS))

    enc = subprocess.Popen(
        [
            "ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
            "-s", f"{width}x{height}", "-r", str(FPS), "-i", "pipe:0",
            "-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={duration}",
            "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest", str(out_mp4),
        ],
        stdin=subprocess.PIPE,
    )
    assert enc.stdin is not None
    for i in range(n_frames):
        p = 0.5 - 0.5 * math.cos(math.pi * (i / max(1, n_frames - 1)))
        zoom = 1.0 + 0.07 * p
        hw, hh = (crop_w / zoom) / 2.0, (crop_h / zoom) / 2.0
        frame = src.transform((width, height), Image.Transform.EXTENT, (cx - hw, cy - hh, cx + hw, cy + hh), Image.Resampling.BICUBIC)
        enc.stdin.write(frame.tobytes())
    enc.stdin.close()
    if enc.wait() != 0:
        raise RuntimeError("Intro encode failed")


def build_base_stitched(intro_mp4: Path, seg1: Path, seg2: Path, out_mp4: Path, width: int, height: int, vertical: bool) -> float:
    """Stitch smooth intro, seg1, seg2, and outro background with xfade."""
    if vertical:
        prep = (
            "[1:v]fps=24,scale=1280:720,setsar=1[s1_raw];[2:v]fps=24,scale=1280:720,setsar=1[s2_raw];"
            "[s1_raw]split[s1_bg][s1_fg];[s1_bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=28,eq=brightness=-0.22[s1_b];"
            "[s1_fg]scale=1080:608:flags=lanczos[s1_f];[s1_b][s1_f]overlay=0:450,format=yuv420p[s1_v];"
            "[s2_raw]split[s2_bg][s2_fg];[s2_bg]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=28,eq=brightness=-0.22[s2_b];"
            "[s2_fg]scale=1080:608:flags=lanczos[s2_f];[s2_b][s2_f]overlay=0:450,format=yuv420p[s2_v];"
        )
    else:
        prep = f"[1:v]fps={FPS},scale={width}:{height},setsar=1,format=yuv420p[s1_v];[2:v]fps={FPS},scale={width}:{height},setsar=1,format=yuv420p[s2_v];"

    fc = (
        f"[0:v]fps={FPS},scale={width}:{height},setsar=1,format=yuv420p[intro_v];[0:a]aresample=48000,aformat=channel_layouts=stereo[intro_a];"
        f"{prep}[1:a]aresample=48000,aformat=channel_layouts=stereo[s1_a];[2:a]aresample=48000,aformat=channel_layouts=stereo[s2_a];"
        f"color=c=#0A3826:s={width}x{height}:r={FPS}:d=3.5,format=yuv420p[out_v];anullsrc=r=48000:cl=stereo:d=3.5[out_a];"
        f"[intro_v][s1_v]xfade=transition=fade:duration=0.5:offset=2.0[v01];[v01][s2_v]xfade=transition=fade:duration=0.6:offset=16.4[v012];"
        f"[v012][out_v]xfade=transition=fade:duration=0.5:offset=30.9[vout];"
        f"[intro_a][s1_a]acrossfade=d=0.5[a01];[a01][s2_a]acrossfade=d=0.6[a012];[a012][out_a]acrossfade=d=0.5[aout]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(intro_mp4), "-i", str(seg1), "-i", str(seg2), "-filter_complex", fc, "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-c:a", "aac", "-b:a", "192k", str(out_mp4)],
        check=True,
    )
    return 34.4


def render_map_pins(items: Iterable[dict[str, Any]], scale: float, y_off: int, w: int, h: int) -> Image.Image:
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    f_tag = load_font(FONT_BOLD, max(12, int(15 * scale)))
    f_lbl = load_font(FONT_BOLD, max(14, int(18 * scale)))

    for it in items:
        color = tuple(it["color"])
        ax, ay = it["anchor"]
        bx, by = it["box"]
        sax, say = int(ax * scale), int(ay * scale) + y_off
        sbx, sby = int(bx * scale), int(by * scale) + y_off
        tw = draw.textbbox((0, 0), it["label"], font=f_lbl)[2]
        tag_w = int(48 * scale)
        box_w, box_h = tag_w + int(16 * scale) + tw + int(14 * scale), int(38 * scale)
        draw.line((sax, say, sbx + box_w // 2, sby + box_h // 2), fill=(255, 255, 255, 220), width=2)
        r = max(5, int(6 * scale))
        draw.ellipse((sax - r, say - r, sax + r, say + r), fill=(*color, 255), outline=(255, 255, 255, 255), width=2)
        draw.rounded_rectangle((sbx, sby, sbx + box_w, sby + box_h), radius=9, fill=(15, 22, 32, 225), outline=(*color, 255), width=2)
        draw.rounded_rectangle((sbx + 5, sby + 5, sbx + 5 + tag_w, sby + box_h - 5), radius=6, fill=(*color, 255))
        draw.text((sbx + 12, sby + int(9 * scale)), it["tag"], font=f_tag, fill=(255, 255, 255, 255))
        draw.text((sbx + 12 + tag_w, sby + int(8 * scale)), it["label"], font=f_lbl, fill=(255, 255, 255, 255))
    return layer


def draw_pulsing_pin(base_img: Image.Image, t: float, alpha: float, keyframes: list[list[float]], scale: float, y_off: int) -> Image.Image:
    if alpha <= 0.01:
        return base_img
    rx, ry = interpolate_pin(t, keyframes)
    x, y = int(rx * scale), int(ry * scale) + y_off
    overlay = Image.new("RGBA", base_img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    pulse = (t * 1.4) % 1.0
    r_out = int((12 + 24 * pulse) * scale)
    draw.ellipse((x - r_out, y - r_out, x + r_out, y + r_out), outline=(255, 68, 68, int(200 * (1 - pulse) * alpha)), width=3)
    r_in = max(6, int(8 * scale))
    draw.ellipse((x - r_in, y - r_in, x + r_in, y + r_in), fill=(230, 35, 35, int(245 * alpha)), outline=(255, 255, 255, int(255 * alpha)), width=2)
    la, bw, bh = int(230 * alpha), int(104 * scale), int(32 * scale)
    draw.rounded_rectangle((x + int(14 * scale), y - bh // 2, x + int(14 * scale) + bw, y + bh // 2), radius=8, fill=(195, 25, 35, la), outline=(255, 255, 255, la), width=1)
    draw.text((x + int(22 * scale), y - int(11 * scale)), "本案位置", font=load_font(FONT_BOLD, max(14, int(19 * scale))), fill=(255, 255, 255, int(255 * alpha)))
    return Image.alpha_composite(base_img, overlay)


def composite_layer(base_img: Image.Image, layer: Image.Image, alpha: float) -> Image.Image:
    if alpha <= 0.01:
        return base_img
    if alpha < 0.999:
        r, g, b, a = layer.split()
        layer = Image.merge("RGBA", (r, g, b, a.point(lambda p: int(p * alpha))))
    return Image.alpha_composite(base_img, layer)


def build_static_overlays(cfg: dict[str, Any], vertical: bool) -> dict[str, Any]:
    w, h = (W9, H9) if vertical else (W16, H16)
    brand, branch, company = cfg["brand"], cfg["branch"], cfg["company"]
    phone, addr, badge_title = cfg["phone"], cfg["address"], cfg["badge_title"]
    disc = "距離以直線估算僅供參考，實際步行時間依路況而定；街景經 AI 實拍化輔助呈現"

    intro = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(intro)
    if vertical:
        d.rounded_rectangle((48, 1540, 1032, 1790), radius=20, fill=(10, 56, 38, 228), outline=(255, 255, 255, 200), width=2)
        d.text((88, 1580), f"{brand} {branch}", font=load_font(FONT_BOLD, 46), fill=(255, 255, 255, 255))
        d.text((88, 1665), f"{addr}｜實拍街景開場", font=load_font(FONT_REG, 32), fill=(210, 245, 225, 255))
    else:
        d.rounded_rectangle((44, 560, 780, 676), radius=14, fill=(10, 56, 38, 225), outline=(255, 255, 255, 190), width=2)
        d.text((68, 576), f"{brand} {branch}", font=load_font(FONT_BOLD, 34), fill=(255, 255, 255, 255))
        d.text((68, 626), f"{addr}｜實拍街景開場", font=load_font(FONT_REG, 22), fill=(210, 245, 225, 255))

    badge = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    db = ImageDraw.Draw(badge)
    if vertical:
        db.rounded_rectangle((48, 86, 1032, 396), radius=22, fill=(10, 56, 38, 225), outline=(92, 214, 156, 220), width=2)
        db.text((88, 122), f"{brand} {branch}", font=load_font(FONT_BOLD, 42), fill=(255, 255, 255, 255))
        db.text((88, 192), badge_title, font=load_font(FONT_BOLD, 34), fill=(130, 240, 185, 255))
        db.text((88, 260), f"定位：{addr}", font=load_font(FONT_REG, 28), fill=(225, 245, 235, 255))
        db.rounded_rectangle((48, 1796, 1032, 1858), radius=12, fill=(0, 0, 0, 165))
        db.text((82, 1812), disc, font=load_font(FONT_REG, 22), fill=(235, 235, 235, 240))
    else:
        db.rounded_rectangle((840, 24, 1252, 102), radius=12, fill=(14, 24, 34, 205), outline=(92, 214, 156, 220), width=2)
        db.text((860, 34), badge_title, font=load_font(FONT_BOLD, 21), fill=(255, 255, 255, 255))
        db.text((860, 66), addr, font=load_font(FONT_REG, 17), fill=(185, 235, 210, 255))
        db.rounded_rectangle((280, 674, 1000, 706), radius=8, fill=(0, 0, 0, 155))
        db.text((298, 680), disc, font=load_font(FONT_REG, 16), fill=(235, 235, 235, 240))

    outro = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    do = ImageDraw.Draw(outro)
    if vertical:
        do.rounded_rectangle((68, 360, 1012, 1520), radius=32, fill=(11, 68, 46, 245), outline=(218, 185, 108, 230), width=4)
        do.rounded_rectangle((360, 440, 720, 515), radius=14, fill=(255, 255, 255, 255))
        do.text((435, 454), brand, font=load_font(FONT_BOLD, 42), fill=(11, 68, 46, 255))
        lines = [(branch, 590, load_font(FONT_BOLD, 62), (255, 255, 255, 255)), (company, 695, load_font(FONT_REG, 38), (210, 242, 224, 255)), ("賞屋專線", 830, load_font(FONT_REG, 32), (190, 225, 205, 255)), (phone, 885, load_font(FONT_BOLD, 74), (255, 224, 130, 255)), (addr, 1040, load_font(FONT_REG, 36), (245, 245, 245, 255)), ("歡迎預約現場賞屋・專人帶看解說", 1220, load_font(FONT_REG, 32), (190, 225, 205, 255))]
    else:
        do.rounded_rectangle((140, 110, 1140, 610), radius=24, fill=(11, 68, 46, 245), outline=(218, 185, 108, 230), width=3)
        do.rounded_rectangle((535, 148, 745, 194), radius=10, fill=(255, 255, 255, 255))
        do.text((575, 155), brand, font=load_font(FONT_BOLD, 26), fill=(11, 68, 46, 255))
        lines = [(branch, 224, load_font(FONT_BOLD, 44), (255, 255, 255, 255)), (company, 288, load_font(FONT_REG, 26), (210, 242, 224, 255)), (f"賞屋專線：{phone}", 354, load_font(FONT_BOLD, 40), (255, 224, 130, 255)), (f"地址：{addr}", 430, load_font(FONT_REG, 26), (245, 245, 245, 255)), ("歡迎預約現場賞屋・專人帶看解說", 506, load_font(FONT_REG, 20), (190, 225, 205, 255))]
    for txt, ty, font, fill in lines:
        tw = do.textbbox((0, 0), txt, font=font)[2]
        do.text(((w - tw) // 2, ty), txt, font=font, fill=fill)

    phases = []
    scale, y_off = (1080 / 1280, 450) if vertical else (1.0, 0)
    for ph in cfg["map_pin_phases"]:
        layer = render_map_pins(ph["items"], scale=scale, y_off=y_off, w=w, h=h)
        if vertical:
            dp = ImageDraw.Draw(layer)
            cy = 1110
            items = ph["items"][:5]
            card_h, gap = (98, 12) if len(items) > 4 else (118, 16)
            for it in items:
                c = tuple(it["color"])
                dp.rounded_rectangle((48, cy, 1032, cy + card_h), radius=18, fill=(15, 22, 32, 222), outline=(*c, 220), width=2)
                dp.rounded_rectangle((70, cy + 20, 174, cy + card_h - 20), radius=12, fill=(*c, 255))
                dp.text((92, cy + card_h // 2 - 16), it["tag"], font=load_font(FONT_BOLD, 28), fill=(255, 255, 255, 255))
                dp.text((200, cy + 18), it["label"], font=load_font(FONT_BOLD, 32), fill=(255, 255, 255, 255))
                dp.text((200, cy + 62), it["walk"], font=load_font(FONT_REG, 24), fill=(195, 225, 235, 255))
                cy += card_h + gap
        phases.append((ph["start"], ph["end"], layer))

    return {"intro": intro, "badge": badge, "outro": outro, "phases": phases, "scale": scale, "y_off": y_off}


def render_variant(cfg: dict[str, Any], out_path: Path, vertical: bool) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    w, h = (W9, H9) if vertical else (W16, H16)
    intro_mp4 = out_path.with_name(f"_tmp_intro_{w}x{h}.mp4")
    base_mp4 = out_path.with_name(f"_tmp_base_{w}x{h}.mp4")

    render_smooth_intro(Path(cfg["intro_image"]), intro_mp4, w, h, 2.5)
    total_dur = build_base_stitched(intro_mp4, Path(cfg["seg1"]), Path(cfg["seg2"]), base_mp4, w, h, vertical)
    ov = build_static_overlays(cfg, vertical)

    frame_bytes = w * h * 3
    dec = subprocess.Popen(["ffmpeg", "-i", str(base_mp4), "-f", "rawvideo", "-pix_fmt", "rgb24", "-v", "error", "pipe:1"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(FPS), "-i", "pipe:0", "-i", str(base_mp4), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", str(out_path)],
        stdin=subprocess.PIPE,
    )
    idx = 0
    assert dec.stdout is not None and enc.stdin is not None
    while len(raw := dec.stdout.read(frame_bytes)) == frame_bytes:
        t = idx / FPS
        frame = Image.frombytes("RGB", (w, h), raw).convert("RGBA")
        frame = composite_layer(frame, ov["intro"], fade_alpha(t, 0.0, 2.4, 0.35))
        frame = composite_layer(frame, ov["badge"], fade_alpha(t, 2.4, 30.9, 0.45))
        frame = draw_pulsing_pin(frame, t, fade_alpha(t, 2.5, 30.9, 0.45), cfg["pin_keyframes"], ov["scale"], ov["y_off"])
        for s, e, p_layer in ov["phases"]:
            frame = composite_layer(frame, p_layer, fade_alpha(t, s, e, 0.45))
        frame = composite_layer(frame, ov["outro"], fade_alpha(t, 31.0, total_dur + 0.5, 0.45))
        enc.stdin.write(frame.convert("RGB").tobytes())
        idx += 1

    dec.stdout.close()
    enc.stdin.close()
    if dec.wait() != 0 or enc.wait() != 0:
        raise RuntimeError("FFmpeg pipeline failed")
    intro_mp4.unlink(missing_ok=True)
    base_mp4.unlink(missing_ok=True)
    print(f"Done: {out_path} ({idx} frames)")


def main() -> None:
    parser = argparse.ArgumentParser(description="Compose 16:9 and 9:16 real-estate aerial reels.")
    parser.add_argument("--config", required=True, help="Path to project JSON config.")
    args = parser.parse_args()
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    for key in ("output_16x9", "output_9x16"):
        if cfg.get(key) and Path(cfg[key]).name.lower().startswith("final"):
            parser.error("Official delivery requires produce.py publish; choose a preview filename.")
    if cfg.get("output_16x9"):
        render_variant(cfg, Path(cfg["output_16x9"]), vertical=False)
    if cfg.get("output_9x16"):
        render_variant(cfg, Path(cfg["output_9x16"]), vertical=True)


if __name__ == "__main__":
    main()
