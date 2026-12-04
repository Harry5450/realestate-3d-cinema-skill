#!/usr/bin/env python3
"""
30-Second Multi-Segment Gemini Omni 1.2 Flash V2V Runner (Google AI Studio)
===========================================================================
Drop-in replacement for WaveSpeed AI using Google's official `GEMINI_API_KEY`
and `gemini-omni-1.2-flash` via the `google-genai` Interactions API!

- Converts .avi segments to H.264 .mp4 locally via ffmpeg if needed.
- Uploads each 10s-15s 3D segment + up to 6 real street reference photos via
  the Gemini Files API (`client.files.upload`).
- Submits asynchronously (`background=True`, `store=True`, `delivery="uri"`),
  prints `INTERACTION_ID_SEG<i>=<id>` immediately so interrupted jobs can resume
  without double-charging via `--resume-ids id1,id2`.
- Extracts Segment 1's last frame as a style-continuity reference for Segment 2.
- Stitches all segments cleanly into a 30-second MP4 ready for compose_overlays.py.

Requires: pip install google-genai, ffmpeg, env var GEMINI_API_KEY (paid tier)
"""

import argparse
import base64
import os
import re
import subprocess
import time
from google import genai


def ensure_mp4(in_path: str, work_dir: str, tag: str) -> str:
    if in_path.lower().endswith(".mp4"):
        return in_path
    out_mp4 = os.path.join(work_dir, f"{tag}_input.mp4")
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error", "-i", in_path,
            "-c:v", "libx264", "-preset", "fast", "-crf", "18",
            "-pix_fmt", "yuv420p", out_mp4,
        ],
        check=True,
    )
    return out_mp4


def upload_and_wait(client: genai.Client, path: str, mime_type: str):
    fobj = client.files.upload(file=path, config={"mime_type": mime_type})
    t0 = time.time()
    while True:
        state = getattr(fobj.state, "name", str(fobj.state)) if fobj.state else "ACTIVE"
        if "ACTIVE" in state:
            return fobj
        if "FAILED" in state:
            raise RuntimeError(f"Gemini Files API processing failed for {path}: {fobj}")
        if time.time() - t0 > 180:
            raise TimeoutError(f"Timed out waiting for uploaded file {fobj.name} ({state})")
        time.sleep(3)
        fobj = client.files.get(name=fobj.name)


def poll_interaction(client: genai.Client, interaction_id: str, label: str, timeout_s: int = 900):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        inter = client.interactions.get(interaction_id)
        status = getattr(inter, "status", None) or ""
        if status == "completed":
            print(f"[{label}] COMPLETED in {time.time()-t0:.0f}s", flush=True)
            return inter
        if status in ("failed", "cancelled", "error"):
            raise RuntimeError(f"[{label}] FAILED ({status}): {inter}")
        print(f"[{label}] status={status} ({time.time()-t0:.0f}s)...", flush=True)
        time.sleep(8)
    raise TimeoutError(f"[{label}] still processing after {timeout_s}s; resume with INTERACTION_ID={interaction_id}")


def save_interaction_video(client: genai.Client, inter, out_mp4: str):
    outputs = getattr(inter, "outputs", None) or []
    vid_out = None
    for item in outputs:
        if getattr(item, "type", None) == "video":
            vid_out = item
            break
    if vid_out is None:
        raise RuntimeError(f"No video output found in interaction {getattr(inter, 'id', '')}: {outputs}")

    uri = getattr(vid_out, "uri", None)
    data = getattr(vid_out, "data", None)
    if uri:
        m = re.search(r"(files/[^:?/]+)", uri)
        if not m:
            raise RuntimeError(f"Unexpected Google file URI format: {uri}")
        file_name = m.group(1)
        # Wait until generated file is ACTIVE
        for _ in range(60):
            meta = client.files.get(name=file_name)
            st = getattr(meta.state, "name", str(meta.state)) if meta.state else "ACTIVE"
            if "ACTIVE" in st:
                break
            if "FAILED" in st:
                raise RuntimeError(f"Generated video file failed: {meta}")
            time.sleep(5)
        raw_bytes = client.files.download(file=file_name)
        with open(out_mp4, "wb") as f:
            f.write(raw_bytes)
    elif data:
        raw_bytes = data if isinstance(data, (bytes, bytearray)) else base64.b64decode(data)
        with open(out_mp4, "wb") as f:
            f.write(raw_bytes)
    else:
        raise RuntimeError(f"Video output had neither uri nor data: {vid_out}")


def extract_last_frame(video_path: str, out_jpg: str):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-sseof", "-0.2", "-i", video_path, "-vframes", "1", "-q:v", "2", out_jpg],
        check=True,
    )


def stitch_segments(seg_mp4s: list[str], out_mp4: str):
    os.makedirs(os.path.dirname(os.path.abspath(out_mp4)), exist_ok=True)
    if len(seg_mp4s) == 1:
        subprocess.run(["cp", seg_mp4s[0], out_mp4], check=True)
        return
    inputs = []
    v_chains = []
    for i, p in enumerate(seg_mp4s):
        inputs += ["-i", p]
        v_chains.append(f"[{i}:v]fps=24,format=yuv420p,setsar=1[v{i}];")
    concat_in = "".join(f"[v{i}]" for i in range(len(seg_mp4s)))
    flt = "".join(v_chains) + f"{concat_in}concat=n={len(seg_mp4s)}:v=1:a=0[vout]"
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error"] + inputs + [
            "-filter_complex", flt, "-map", "[vout]",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            out_mp4,
        ],
        check=True,
    )


def main():
    parser = argparse.ArgumentParser(description="Render 30s real-estate video via Google Gemini Omni 1.2 Flash API")
    parser.add_argument("--segments", nargs="+", required=True, help="Ordered 10s-15s segment .avi/.mp4 files")
    parser.add_argument("--ref", action="append", default=[], help="Real street-level photos (up to 6 total)")
    parser.add_argument("--prompt", required=True, help="Photorealistic real-estate aerial prompt")
    parser.add_argument("--resolution", choices=["360p", "720p", "1080p", "4k"], default="720p")
    parser.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9")
    parser.add_argument("--seg-duration", type=int, default=15, help="Per-segment duration in seconds (3-15)")
    parser.add_argument("--model", default="gemini-omni-1.2-flash")
    parser.add_argument("--resume-ids", default="", help="Comma-separated existing INTERACTION_IDs to resume")
    parser.add_argument("--work-dir", default="./work/omni_segs")
    parser.add_argument("--out", required=True, help="Final stitched 30s clean MP4")
    args = parser.parse_args()

    api_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        raise SystemExit("ERROR: Set GEMINI_API_KEY (from Google AI Studio, paid tier) in environment.")

    os.makedirs(args.work_dir, exist_ok=True)
    resume_ids = [x.strip() for x in args.resume_ids.split(",")] if args.resume_ids else []

    client = genai.Client(
        api_key=api_key,
        http_options={"timeout": 180000, "retry_options": {"attempts": 1}},
    )

    rendered_mp4s = []
    prev_tail_jpg = None

    try:
        # Pre-upload real street reference photos once
        uploaded_refs = []
        for rp in args.ref[:5]:
            mime = "image/png" if rp.lower().endswith(".png") else "image/jpeg"
            uploaded_refs.append((upload_and_wait(client, rp, mime), mime))

        for idx, seg_path in enumerate(args.segments):
            seg_num = idx + 1
            out_seg = os.path.join(args.work_dir, f"omni_seg{seg_num}.mp4")

            inter_id = resume_ids[idx] if idx < len(resume_ids) and resume_ids[idx] else ""
            if inter_id:
                print(f"[Seg {seg_num}] Resuming INTERACTION_ID_SEG{seg_num}={inter_id}", flush=True)
            else:
                mp4_in = ensure_mp4(seg_path, args.work_dir, f"seg{seg_num}")
                print(f"[Seg {seg_num}] Uploading {mp4_in} to Gemini Files API...", flush=True)
                vid_file = upload_and_wait(client, mp4_in, "video/mp4")

                inputs = [
                    {
                        "type": "text",
                        "text": (
                            f"{args.prompt} "
                            "In a single continuous unbroken shot with no scene cuts. "
                            "Use the uploaded video strictly for exact building geometry, street layout, and smooth camera trajectory; "
                            "use the attached real photographs strictly as architectural and storefront appearance references."
                        ),
                    },
                    {"type": "video", "uri": vid_file.uri, "mime_type": "video/mp4"},
                ]
                if prev_tail_jpg and os.path.exists(prev_tail_jpg):
                    tail_file = upload_and_wait(client, prev_tail_jpg, "image/jpeg")
                    inputs.append({"type": "image", "uri": tail_file.uri, "mime_type": "image/jpeg"})
                for rf, rmime in uploaded_refs[: (3 if idx == 0 else 2)]:
                    inputs.append({"type": "image", "uri": rf.uri, "mime_type": rmime})

                inter = client.interactions.create(
                    model=args.model,
                    input=inputs,
                    response_format={
                        "type": "video",
                        "delivery": "uri",
                        "duration": f"{args.seg_duration}s",
                        "resolution": args.resolution,
                        "aspect_ratio": args.aspect,
                    },
                    background=True,
                    store=True,
                    automatic_continuation=False,
                )
                inter_id = inter.id
                print(f"INTERACTION_ID_SEG{seg_num}={inter_id}", flush=True)

            done_inter = poll_interaction(client, inter_id, f"seg{seg_num}-{args.model}")
            save_interaction_video(client, done_inter, out_seg)
            print(f"[Seg {seg_num}] Saved {out_seg} ({os.path.getsize(out_seg)/1048576:.2f} MB)", flush=True)
            rendered_mp4s.append(out_seg)

            if seg_num < len(args.segments):
                prev_tail_jpg = os.path.join(args.work_dir, f"seg{seg_num}_tail.jpg")
                extract_last_frame(out_seg, prev_tail_jpg)
    finally:
        client.close()

    stitch_segments(rendered_mp4s, args.out)
    print(f"[DONE] Stitched {len(rendered_mp4s)} segments -> {args.out} ({os.path.getsize(args.out)/1048576:.2f} MB)")


if __name__ == "__main__":
    main()
