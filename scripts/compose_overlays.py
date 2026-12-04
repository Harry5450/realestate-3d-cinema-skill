#!/usr/bin/env python3
"""
Motion-Tracked Traditional Chinese Real-Estate Overlay Compositor
=================================================================
Reads any 30-second aerial video (raw 3D preview OR AI-rendered 1080p/4K MP4)
and poi_tracks.json (from capture_realestate3d.py), smoothly interpolates
per-frame 3D->2D coordinates across any resolution/FPS, and draws razor-sharp
Traditional Chinese callout pills, leader lines, pulsing property marker,
top title badge, ending agent info card, and real-estate compliance notice.

Requires: ffmpeg, Pillow, Noto Sans CJK TC font (preinstalled on Ubuntu).
"""

import argparse
import json
import os
import subprocess
import time
from PIL import Image, ImageDraw, ImageFont


from overlay_utils import (CAT_STYLE, find_cjk_font, probe_video, interp_tracks,
    build_hybrid_lift_video, stitch_if_multiple, clamp, load_cover_image, resolve_overlaps,
    draw_rounded_rect)
from legacy_frame import draw_end_card, draw_header

def main():
    parser = argparse.ArgumentParser(description="Compose motion-tracked Traditional Chinese overlays onto 30s real-estate video")
    parser.add_argument("--video", default="", help="Single input video (.mp4 or .avi)")
    parser.add_argument("--videos", nargs="+", default=[], help="Multiple ordered MP4 clips (e.g. 2x15s from Google Flow) to auto-stitch")
    parser.add_argument("--flow-lift-clip", default="", help="Optional 10s Google Flow Frames lift-off clip (real storefront -> 80m 3D) to splice into --video at t=10s")
    parser.add_argument("--tracks", required=True, help="Path to poi_tracks.json")
    parser.add_argument("--intro-photo", default="", help="Optional real street photo for 0-3.5s Ken-Burns opening crossfade")
    parser.add_argument("--pin-label", default="本案位置", help="Main property pin label")
    parser.add_argument("--subtitle", default="", help="Optional top badge subtitle")
    parser.add_argument("--agent-info", default="", help="Ending contact line (e.g. 住商不動產 三重三和捷運加盟店｜02-2280-0777)")
    parser.add_argument("--out-fps", type=int, default=24, help="Output smooth FPS (default: 24)")
    parser.add_argument("--out", required=True, help="Output MP4 path")
    args = parser.parse_args()
    if os.path.basename(args.out).lower().startswith("final"):
        parser.error("Official delivery requires produce.py publish; choose a preview filename.")

    in_list = list(args.videos) if args.videos else ([args.video] if args.video else [])
    if not in_list:
        raise SystemExit("ERROR: Provide --video <path> or --videos <seg1.mp4> <seg2.mp4>.")

    out_dir = os.path.dirname(os.path.abspath(args.out))
    os.makedirs(out_dir, exist_ok=True)

    with open(args.tracks, "r", encoding="utf-8") as f:
        tracks = json.load(f)

    if args.flow_lift_clip and os.path.exists(args.flow_lift_clip):
        input_video = build_hybrid_lift_video(args.flow_lift_clip, in_list[0], out_dir, int(tracks["width"]), int(tracks["height"]))
    else:
        input_video = stitch_if_multiple(in_list, out_dir)

    in_w, in_h, in_fps, in_frames = probe_video(input_video)
    out_fps = args.out_fps if args.out_fps > 0 else int(round(in_fps))
    duration_s = float(tracks.get("duration_s", in_frames / max(1.0, in_fps)))
    total_out = max(1, int(round(duration_s * out_fps)))

    sx = in_w / float(tracks["width"])
    sy = in_h / float(tracks["height"])
    scale = min(in_w, in_h) / 720.0

    bold_path = find_cjk_font(bold=True)
    reg_path = find_cjk_font(bold=False)

    f_title = ImageFont.truetype(bold_path, max(20, int(28 * scale)))
    f_sub = ImageFont.truetype(reg_path, max(13, int(17 * scale)))
    f_pin = ImageFont.truetype(bold_path, max(16, int(21 * scale)))
    f_poi = ImageFont.truetype(bold_path, max(14, int(18 * scale)))
    f_tag = ImageFont.truetype(bold_path, max(11, int(14 * scale)))
    f_dist = ImageFont.truetype(reg_path, max(12, int(15 * scale)))
    f_disc = ImageFont.truetype(reg_path, max(11, int(13 * scale)))
    f_end_title = ImageFont.truetype(bold_path, max(26, int(40 * scale)))
    f_end_body = ImageFont.truetype(reg_path, max(16, int(23 * scale)))

    prop = tracks["property"]
    pois = tracks.get("pois", [])
    frames_data = tracks["frames"]
    admin = prop.get("admin") or {}
    near_m = (tracks.get("radii") or {}).get("near_m", 300)
    default_sub = f"{admin.get('county','')}{admin.get('town','')} · {admin.get('land_section','') or admin.get('village','')} · {near_m}m 機能生活圈".strip(" ·")
    subtitle = args.subtitle or default_sub
    title = prop.get("title") or prop.get("input_address") or "精選物件生活圈"

    # Build ending summary highlights (up to 6 so MRT + School + Park + Convenience all show!)
    summary_lines = []
    for p in pois[:6]:
        tag_zh, _ = CAT_STYLE.get(p["category"], ("機能", (100, 116, 139)))
        summary_lines.append(f"【{tag_zh}】{p['name']}（約 {p['dist_m']}m · 步行 {p['walk_min']} 分鐘）")

    # Decode input frames resampled to out_fps, pipe edited frames to ffmpeg encoder
    dec_cmd = [
        "ffmpeg", "-v", "error", "-i", input_video,
        "-vf", f"fps={out_fps}",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    enc_cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{in_w}x{in_h}", "-r", str(out_fps), "-i", "-",
        "-i", input_video,
        "-map", "0:v:0", "-map", "1:a?",
        "-c:v", "libx264", "-preset", "medium", "-crf", "19",
        "-pix_fmt", "yuv420p", "-c:a", "copy", "-shortest",
        args.out,
    ]

    print(f"[Compose] {in_w}x{in_h} @ {out_fps}fps (~{duration_s:.1f}s, {len(pois)} POIs) -> {args.out}", flush=True)
    dec = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE)
    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE)
    frame_bytes = in_w * in_h * 3
    t0 = time.time()
    idx = 0

    try:
        while True:
            raw = dec.stdout.read(frame_bytes)
            if len(raw) < frame_bytes:
                break

            u = min(1.0, idx / float(max(1, total_out - 1)))
            t_sec = idx / float(out_fps)
            alt_m, pts = interp_tracks(frames_data, u, sx, sy)

            base_rgb = Image.frombytes("RGB", (in_w, in_h), raw)
            # Optional 0..3.6s real street-photo Ken-Burns intro with smooth crossfade into aerial climb
            intro_blend = 0.0
            if args.intro_photo and os.path.exists(args.intro_photo) and t_sec < 4.2:
                intro_zoom = 1.0 + 0.08 * clamp(t_sec / 4.2, 0.0, 1.0)
                intro_img = load_cover_image(args.intro_photo, in_w, in_h, zoom=intro_zoom)
                intro_blend = 1.0 - clamp((t_sec - 3.2) / 1.0, 0.0, 1.0)
                base_rgb = Image.blend(base_rgb, intro_img, intro_blend)

            base = base_rgb.convert("RGBA")
            ov = Image.new("RGBA", (in_w, in_h), (0, 0, 0, 0))
            draw = ImageDraw.Draw(ov)

            # Fade factor before ending card (27.2s -> 30.0s)
            end_fade = clamp((t_sec - 27.2) / 0.8, 0.0, 1.0)
            hud_alpha = 1.0 - end_fade

            # Precompute Property Pin bounding box (fixed obstacle so POI pills never overlap it)
            prop_pt = pts.get("__property__")
            pin_start_t = 3.8 if args.intro_photo else 1.2
            pin_alpha = clamp((t_sec - pin_start_t) / 0.7, 0.0, 1.0) * hud_alpha
            pin_box_info = None
            fixed_obs = []
            if prop_pt and prop_pt["visible"] and pin_alpha > 0.02:
                px, py = prop_pt["x"], prop_pt["y"]
                stem_h = int(52 * scale)
                pin_txt = f"★ {args.pin_label}"
                tb = draw.textbbox((0, 0), pin_txt, font=f_pin)
                tw, th = tb[2] - tb[0], tb[3] - tb[1]
                pw, ph = tw + int(28 * scale), th + int(16 * scale)
                bx0 = clamp(px - pw / 2, 20, in_w - pw - 20)
                by0 = clamp(py - stem_h - ph, 100, in_h - ph - 60)
                pin_box_info = (px, py, stem_h, pin_txt, bx0, by0, pw, ph)
                fixed_obs.append({"cx": bx0 + pw * 0.5, "cy": by0 + ph * 0.5, "bw": pw, "bh": ph})

            # 1. Surrounding 500m & 900m Amenity Callouts (Anti-Overlap Layout avoiding Property Pin)
            active_boxes = []
            for p in pois:
                pid = p["id"]
                pt = pts.get(pid)
                if not pt or not pt["visible"]:
                    continue
                t_start = float(p.get("show_start_s", 8.0))
                t_end = float(p.get("show_end_s", 27.5))
                if t_sec < t_start or t_sec > t_end:
                    continue
                a_in = clamp((t_sec - t_start) / 0.65, 0.0, 1.0)
                a_out = clamp((t_end - t_sec) / 0.5, 0.0, 1.0)
                alpha = a_in * a_out * hud_alpha
                if alpha <= 0.02:
                    continue

                tag_zh, tag_rgb = CAT_STYLE.get(p["category"], ("機能", (100, 116, 139)))
                name_str = p["name"]
                dist_str = f"{p['dist_m']}m · 步行{p['walk_min']}分"

                tb_tag = draw.textbbox((0, 0), tag_zh, font=f_tag)
                tb_name = draw.textbbox((0, 0), name_str, font=f_poi)
                tb_dist = draw.textbbox((0, 0), dist_str, font=f_dist)

                tag_w = (tb_tag[2] - tb_tag[0]) + int(14 * scale)
                text_w = max(tb_name[2] - tb_name[0], tb_dist[2] - tb_dist[0])
                bw = tag_w + text_w + int(30 * scale)
                bh = (tb_name[3] - tb_name[1]) + (tb_dist[3] - tb_dist[1]) + int(22 * scale)

                ax, ay = pt["x"], pt["y"]
                off_x = -bw * 0.25 if ax < in_w * 0.5 else bw * 0.25
                cx = clamp(ax + off_x, bw * 0.5 + 24, in_w - bw * 0.5 - 24)
                cy = clamp(ay - bh * 0.5 - int(44 * scale), bh * 0.5 + 115, in_h - bh * 0.5 - 70)

                active_boxes.append({
                    "ax": ax, "ay": ay, "cx": cx, "cy": cy, "bw": bw, "bh": bh,
                    "tag_zh": tag_zh, "tag_rgb": tag_rgb, "tag_w": tag_w,
                    "name": name_str, "dist": dist_str, "alpha": alpha,
                })

            resolve_overlaps(active_boxes, in_w, in_h, pad_y=int(10 * scale), fixed_obstacles=fixed_obs)

            for b in active_boxes:
                al = b["alpha"]
                ax, ay = b["ax"], b["ay"]
                bx0, by0 = b["cx"] - b["bw"] * 0.5, b["cy"] - b["bh"] * 0.5
                bx1, by1 = bx0 + b["bw"], by0 + b["bh"]
                rgb = b["tag_rgb"]

                anchor_y = by1 if ay >= b["cy"] else by0
                anchor_x = clamp(ax, bx0 + 14, bx1 - 14)
                draw.line([(ax, ay), (anchor_x, anchor_y)], fill=(255, 255, 255, int(215 * al)), width=max(2, int(2.2 * scale)))

                dr = int(5.5 * scale)
                draw.ellipse([ax - dr, ay - dr, ax + dr, ay + dr], fill=(rgb[0], rgb[1], rgb[2], int(250 * al)), outline=(255, 255, 255, int(250 * al)), width=max(1, int(2 * scale)))

                draw_rounded_rect(
                    draw, [bx0, by0, bx1, by1], radius=int(10 * scale),
                    fill=(15, 23, 42, int(215 * al)),
                    outline=(255, 255, 255, int(140 * al)),
                    width=1,
                )
                tx0 = bx0 + int(8 * scale)
                ty0 = by0 + int(8 * scale)
                ty1 = by1 - int(8 * scale)
                draw_rounded_rect(
                    draw, [tx0, ty0, tx0 + b["tag_w"], ty1], radius=int(6 * scale),
                    fill=(rgb[0], rgb[1], rgb[2], int(240 * al)),
                )
                tb_t = draw.textbbox((0, 0), b["tag_zh"], font=f_tag)
                draw.text(
                    (tx0 + (b["tag_w"] - (tb_t[2] - tb_t[0])) * 0.5, (ty0 + ty1 - (tb_t[3] - tb_t[1])) * 0.5 - 2),
                    b["tag_zh"], font=f_tag, fill=(255, 255, 255, int(255 * al)),
                )

                nx = tx0 + b["tag_w"] + int(10 * scale)
                draw.text((nx, by0 + int(6 * scale)), b["name"], font=f_poi, fill=(255, 255, 255, int(255 * al)))
                draw.text((nx, by0 + int(28 * scale)), b["dist"], font=f_dist, fill=(253, 224, 71, int(245 * al)))

            # 2. Target Property Pulsing Pin & Beam (drawn ON TOP as the hero marker)
            if pin_box_info is not None:
                px, py, stem_h, pin_txt, bx0, by0, pw, ph = pin_box_info
                pulse = (t_sec * 1.4) % 1.0
                pr1 = int((10 + 28 * pulse) * scale)
                pa1 = int(200 * (1.0 - pulse) * pin_alpha)
                draw.ellipse([px - pr1, py - pr1 * 0.55, px + pr1, py + pr1 * 0.55], outline=(239, 68, 68, pa1), width=max(2, int(3 * scale)))

                dot_r = int(8 * scale)
                draw.ellipse([px - dot_r, py - dot_r, px + dot_r, py + dot_r], fill=(220, 38, 38, int(245 * pin_alpha)), outline=(255, 255, 255, int(255 * pin_alpha)), width=max(2, int(2.5 * scale)))

                draw.line([(px, py - dot_r), (px, py - stem_h)], fill=(255, 255, 255, int(235 * pin_alpha)), width=max(2, int(3 * scale)))

                draw_rounded_rect(
                    draw, [bx0, by0, bx0 + pw, by0 + ph], radius=int(12 * scale),
                    fill=(185, 28, 28, int(240 * pin_alpha)),
                    outline=(254, 240, 138, int(250 * pin_alpha)),
                    width=max(2, int(2.2 * scale)),
                )
                draw.text((bx0 + int(14 * scale), by0 + int(6 * scale)), pin_txt, font=f_pin, fill=(255, 255, 255, int(255 * pin_alpha)))

            draw_header(draw, title, subtitle, scale, f_title, f_sub, t_sec, hud_alpha, alt_m, in_w)
            # 4. Ending Realtor Info Card (27.2s .. 30.0s)
            draw_end_card(draw, in_w, in_h, end_fade, scale, title, prop, summary_lines, args, f_end_title, f_end_body, f_title)

            # 5. Real-Estate Compliance Disclaimer (bottom-right)
            disc = "空拍模擬示意，實際景觀與步行距離以現場為準｜定位來源：內政部國土測繪圖資服務雲"
            tbd = draw.textbbox((0, 0), disc, font=f_disc)
            dx0 = in_w - (tbd[2] - tbd[0]) - int(18 * scale)
            dy0 = in_h - (tbd[3] - tbd[1]) - int(14 * scale)
            draw.text((dx0 + 1, dy0 + 1), disc, font=f_disc, fill=(0, 0, 0, 170))
            draw.text((dx0, dy0), disc, font=f_disc, fill=(241, 245, 249, 200))

            out_img = Image.alpha_composite(base, ov).convert("RGB")
            enc.stdin.write(out_img.tobytes())
            idx += 1
            if idx % 120 == 0:
                print(f"  composited {idx}/{total_out} frames ({time.time()-t0:.1f}s)...", flush=True)
    finally:
        dec.stdout.close()
        enc.stdin.close()
        dec.wait()
        enc.wait()

    if enc.returncode != 0:
        raise RuntimeError(f"ffmpeg encoder failed with exit code {enc.returncode}")
    print(f"[DONE] Saved {args.out} ({os.path.getsize(args.out)/1048576:.2f} MB, {idx} frames in {time.time()-t0:.1f}s)")


if __name__ == "__main__":
    main()
