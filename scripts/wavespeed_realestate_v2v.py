#!/usr/bin/env python3
"""
30-Second Multi-Segment WaveSpeed AI V2V Runner for Real Estate Cinema
======================================================================
Renders a 30-second aerial property video by processing 2x15s (Wan 3.0 1080p)
or 3x10s (Kling O3 4K / Wan 3.0) segments sequentially, automatically feeding
the agent's real street photos as reference images for Segment 1 and extracting
each completed segment's last frame as a style-continuity reference for the
next segment, then seamlessly stitching into a single 30s MP4.

Always prints PRED_ID_SEG<i>=<id> immediately so interrupted jobs can resume
without double-charging via --resume-pred-ids id1,id2.

Requires env var: WAVESPEED_API_KEY
"""

import argparse
import json
import os
import subprocess
import time
import urllib.request


def upload_media(api_key: str, path: str, mime: str) -> str:
    out = subprocess.check_output([
        "curl", "-sS", "-X", "POST",
        "https://api.wavespeed.ai/api/v3/media/upload/binary",
        "-H", f"Authorization: Bearer {api_key}",
        "-F", f"file=@{path};type={mime}",
    ]).decode("utf-8")
    data = json.loads(out)
    url = (data.get("data") or {}).get("download_url")
    if not url:
        raise RuntimeError(f"Upload failed for {path}: {data}")
    return url


def ws_post(api_key: str, path: str, payload: dict) -> dict:
    req = urllib.request.Request(
        f"https://api.wavespeed.ai{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "Mozilla/5.0",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode("utf-8"))


def ws_poll(api_key: str, pred_id: str, label: str, timeout_s: int = 960) -> str:
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        req = urllib.request.Request(
            f"https://api.wavespeed.ai/api/v3/predictions/{pred_id}/result",
            headers={"Authorization": f"Bearer {api_key}", "User-Agent": "Mozilla/5.0"},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8")).get("data", {})
        status = data.get("status")
        if status == "completed":
            out_url = data["outputs"][0]
            print(f"[{label}] COMPLETED in {time.time()-t0:.0f}s -> {out_url}", flush=True)
            return out_url
        if status in ("failed", "error"):
            raise RuntimeError(f"[{label}] FAILED: {data}")
        print(f"[{label}] status={status} ({time.time()-t0:.0f}s)...", flush=True)
        time.sleep(10)
    raise TimeoutError(f"[{label}] still processing after {timeout_s}s; resume PRED_ID={pred_id}")


def extract_last_frame(video_path: str, out_jpg: str):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-sseof", "-0.2", "-i", video_path, "-vframes", "1", "-q:v", "2", out_jpg],
        check=True,
    )


def stitch_segments(seg_mp4s: list[str], out_mp4: str, fade_s: float = 0.0):
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    if len(seg_mp4s) == 1:
        subprocess.run(["cp", seg_mp4s[0], out_mp4], check=True)
        return

    # Normalize resolution/fps and concat cleanly via ffmpeg concat filter
    inputs = []
    v_chains = []
    for i, p in enumerate(seg_mp4s):
        inputs += ["-i", p]
        v_chains.append(f"[{i}:v]fps=24,format=yuv420p,setsar=1[v{i}];")
    concat_in = "".join(f"[v{i}]" for i in range(len(seg_mp4s)))
    flt = "".join(v_chains) + f"{concat_in}concat=n={len(seg_mp4s)}:v=1:a=0[vout]"
    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + [
        "-filter_complex", flt, "-map", "[vout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        out_mp4,
    ]
    subprocess.run(cmd, check=True)


def main():
    parser = argparse.ArgumentParser(description="Render 30s multi-segment real-estate video via WaveSpeed AI")
    parser.add_argument("--model", choices=["wan3", "kling-o3-4k", "gemini-omni"], default="wan3")
    parser.add_argument("--segments", nargs="+", required=True, help="Ordered segment .avi/.mp4 files (e.g. seg1_15s.avi seg2_15s.avi)")
    parser.add_argument("--ref", action="append", default=[], help="Real street-level photos of the property (repeatable)")
    parser.add_argument("--prompt", required=True, help="Photorealistic real-estate aerial prompt (keep lighting consistent!)")
    parser.add_argument("--resolution", default="1080p")
    parser.add_argument("--seg-duration", type=int, default=15, help="Per-segment duration in seconds (15 for 2x15s, 10 for 3x10s)")
    parser.add_argument("--resume-pred-ids", default="", help="Comma-separated existing PRED_IDs for segments (use empty slot to submit new)")
    parser.add_argument("--work-dir", default="./work/v2v_segs")
    parser.add_argument("--out", required=True, help="Final stitched 30s clean MP4 (ready for compose_overlays.py)")
    args = parser.parse_args()

    api_key = os.environ.get("WAVESPEED_API_KEY", "").strip()
    if not api_key:
        raise SystemExit("ERROR: Set WAVESPEED_API_KEY in environment.")

    os.makedirs(args.work_dir, exist_ok=True)
    resume_ids = [x.strip() for x in args.resume_pred_ids.split(",")] if args.resume_pred_ids else []
    rendered_mp4s = []
    prev_last_frame = None

    # Pre-upload real street reference photos once
    base_ref_urls = [upload_media(api_key, r, "image/jpeg") for r in args.ref]

    for idx, seg_path in enumerate(args.segments):
        seg_num = idx + 1
        out_seg = os.path.join(args.work_dir, f"rendered_seg{seg_num}.mp4")

        pred_id = resume_ids[idx] if idx < len(resume_ids) and resume_ids[idx] else ""
        if pred_id:
            print(f"[Seg {seg_num}] Resuming existing PRED_ID_SEG{seg_num}={pred_id}", flush=True)
        else:
            is_avi = seg_path.lower().endswith(".avi")
            vid_url = upload_media(api_key, seg_path, "video/x-msvideo" if is_avi else "video/mp4")
            if is_avi:
                conv_id = ws_post(api_key, "/api/v3/wavespeed-ai/video-converter", {
                    "video": vid_url, "output_format": "mp4"
                })["data"]["id"]
                vid_url = ws_poll(api_key, conv_id, f"seg{seg_num}-mp4", timeout_s=180)

            seg_refs = list(base_ref_urls[:2]) if idx == 0 else []
            if prev_last_frame and os.path.exists(prev_last_frame):
                seg_refs.insert(0, upload_media(api_key, prev_last_frame, "image/jpeg"))
                if base_ref_urls:
                    seg_refs.append(base_ref_urls[0])

            if args.model == "wan3":
                payload = {
                    "video": vid_url,
                    "prompt": args.prompt,
                    "resolution": args.resolution,
                    "duration": args.seg_duration,
                    "generate_audio": True,
                }
                if seg_refs:
                    payload["reference_images"] = seg_refs
                endpoint = "/api/v3/alibaba/wan-3.0/video-edit"
            elif args.model == "kling-o3-4k":
                payload = {
                    "video": vid_url,
                    "prompt": args.prompt,
                    "keep_original_sound": False,
                }
                if seg_refs:
                    payload["images"] = seg_refs
                endpoint = "/api/v3/kwaivgi/kling-video-o3-4k/video-edit"
            else:
                payload = {
                    "video": vid_url,
                    "prompt": args.prompt,
                    "resolution": args.resolution,
                }
                endpoint = "/api/v3/google/gemini-omni-1.2-flash/video-edit"

            pred_id = ws_post(api_key, endpoint, payload)["data"]["id"]
            print(f"PRED_ID_SEG{seg_num}={pred_id}", flush=True)

        seg_url = ws_poll(api_key, pred_id, f"seg{seg_num}-{args.model}", timeout_s=960)
        subprocess.run(["curl", "-sSL", seg_url, "-o", out_seg], check=True)
        rendered_mp4s.append(out_seg)

        # Extract tail frame to lock lighting & color continuity into next segment
        if seg_num < len(args.segments):
            prev_last_frame = os.path.join(args.work_dir, f"seg{seg_num}_tail.jpg")
            extract_last_frame(out_seg, prev_last_frame)

    stitch_segments(rendered_mp4s, args.out)
    print(f"[DONE] Stitched {len(rendered_mp4s)} segments -> {args.out} ({os.path.getsize(args.out)/1048576:.2f} MB)")


if __name__ == "__main__":
    main()
