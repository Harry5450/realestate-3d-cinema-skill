#!/usr/bin/env python3
"""
Google Flow Zero-Extra-Cost Asset Packager (Client-Proof Storefront + 3D Aerial)
================================================================================
Generates ready-to-use assets for https://flow.google.com/ with TWO workflows:

  [RECOMMENDED - Client-Proof Mode (不讓 AI 亂改 1 樓招牌!)]
  - Uses Flow's "Frames (首尾幀)" mode:
      Start Frame = Your REAL street-level storefront photo (100% authentic!)
      End Frame   = `flow_end_frame_80m.jpg` (Google Earth 3D frame at t=10s, ~80m alt)
    -> Costs only ~24-30 Flow credits (8s-10s @ 720p Omni Flash 1.2)!
    -> Then 10s-30s keeps the REAL Google Earth 3D aerial view (zero hallucinated buildings!)
       with razor-sharp motion-tracked Traditional Chinese 300m + School labels.

  [Optional - Full 2x15s V2V Mode]
  - Also exports `flow_seg1_15s.mp4` and `flow_seg2_15s.mp4` if you want full
    AI photorealistic restyling across all 30 seconds (~90 Flow credits).
"""

import argparse
import json
import os
import subprocess


def run_ffmpeg(args: list[str]):
    subprocess.run(["ffmpeg", "-y", "-v", "error"] + args, check=True)


def main():
    parser = argparse.ArgumentParser(description="Package Google Flow assets (Client-Proof Frames mode + 2x15s V2V mode)")
    parser.add_argument("--base-video", required=True, help="Full 30s clean base video (.avi or .mp4)")
    parser.add_argument("--pois", required=True, help="Path to property_pois.json")
    parser.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9")
    parser.add_argument("--street-desc", default="Taiwan urban storefront and leafy boulevard in sunny afternoon daylight", help="Short English description of the property's street scene")
    parser.add_argument("--out-dir", required=True, help="Output directory for Google Flow asset pack")
    args = parser.parse_args()

    with open(args.pois, "r", encoding="utf-8") as f:
        pdata = json.load(f)

    os.makedirs(args.out_dir, exist_ok=True)
    seg1_mp4 = os.path.join(args.out_dir, "flow_seg1_15s.mp4")
    seg2_mp4 = os.path.join(args.out_dir, "flow_seg2_15s.mp4")
    end_80m_jpg = os.path.join(args.out_dir, "flow_end_frame_80m.jpg")

    # 1. Extract exact t=10.0s (~80m altitude) Google 3D frame for Client-Proof Flow Frames lift-off
    run_ffmpeg(["-ss", "10.0", "-i", args.base_video, "-vframes", "1", "-q:v", "2", end_80m_jpg])

    # 2. Also export 2x15s clean H.264 MP4 @ 24fps for optional full V2V restyling
    run_ffmpeg([
        "-i", args.base_video, "-ss", "0", "-t", "15",
        "-vf", "fps=24", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        seg1_mp4,
    ])
    run_ffmpeg([
        "-i", args.base_video, "-ss", "15", "-t", "15",
        "-vf", "fps=24", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        seg2_mp4,
    ])

    prop = pdata["property"]
    near_m = (pdata.get("radii") or {}).get("near_m", 300)
    highlights = pdata.get("highlights", [])
    poi_lines = "\n".join(
        f"  - [{h['category']}] {h['name']}（{h['dist_m']}m · 步行約 {h['walk_min']} 分鐘）"
        for h in highlights
    )

    prompt_frames_lift = (
        f"In a single continuous unbroken drone pullback and smooth upward crane shot with no scene cuts, "
        f"start strictly from the exact real street-level storefront photograph ({args.street_desc}), "
        f"preserving every real signboard, building facade, tree, and street detail on the ground, "
        f"then pull backward and smoothly ascend straight up into the high-altitude aerial neighborhood view shown in the ending frame. "
        f"Sunny clear afternoon lighting, realistic urban atmosphere, zero text overlays, zero drones visible in frame, no watermark. "
        f"Audio: soft natural daytime breeze and gentle muffled city ambience, NO buzzing propeller noise."
    )

    prompt_seg1 = (
        f"In a single continuous unbroken aerial drone shot with no scene cuts, transform the uploaded 15-second camera movement into photorealistic sunny afternoon Taiwan urban real-estate cinematography. "
        f"Street scene reference: {args.street_desc}. "
        f"Preserve 100% of the exact building positions, street layout, and smooth upward ascending orbit from the uploaded video — NEVER invent fake skyscrapers or alter street geometry. "
        f"Clear blue sky with soft white clouds, realistic Taipei/New Taipei mid-rise residential buildings, lush green boulevard trees, natural daylight shadows, gentle traffic. "
        f"Zero text overlays, zero subtitles, zero drones visible in frame, no watermark. "
        f"Audio: very soft gentle breeze and faint pleasant daytime city ambience, NO buzzing drone motor noise."
    )

    prompt_seg2 = (
        f"In a single continuous unbroken high-altitude aerial drone shot with no scene cuts, continue seamlessly from the uploaded reference last frame with identical sunny afternoon lighting, blue sky, and color tone. "
        f"Transform the uploaded 15-second ascending panoramic video into ultra-realistic Taiwan city aerial cinematography showing real residential blocks, green neighborhood parks, schools, and major avenues. "
        f"Preserve 100% of the exact geographic layout and smooth ascending orbit trajectory from the uploaded video — NEVER add fake towers or duplicate landmarks. "
        f"Zero text overlays, zero subtitles, zero drones visible in frame, no watermark. "
        f"Audio: very soft gentle high-altitude breeze and muted city ambience, NO shrill propeller noise."
    )

    guide_txt = f"""====================================================================
Google Flow 房仲防失真操作指南（https://flow.google.com/）
物件：{prop.get('title')}（{prop.get('input_address')}）
定位：{prop.get('matched_address')} ({prop.get('lat')}, {prop.get('lon')})
近距機能範圍：{near_m}m（必含學區）＋ 900m 交通節點：
{poi_lines}
====================================================================

★【最推薦給業主看：防失真「Frames 首尾幀升空模式」— 只要約 30 點！】★
為什麼最推薦？
- 0–10 秒從「你的真實街景實拍照」直接起飛拉升到 Google Earth 3D 80m 高空，
  業主 100% 認得自家真實招牌與騎樓，完全不會被 AI 亂改！
- 10–30 秒直接接上真實 Google Earth 3D 中高空立體建築＋高清繁體中文機能／學區標示，
  建築結構與公園／學區位置 100% 真實零幻覺！

【操作步驟（2 分鐘完成、只花約 30 點 Flow 點數）】
1. 打開 https://flow.google.com/ → 建立新專案。
2. 點輸入框下方的模型名稱 → 選「Video」→ 選「Frames（首尾幀）」→ 模型選「Omni Flash 1.2」。
3. 規格選：比例「{args.aspect}」、時長「10s」、畫質「720p」（共約 30 點！）。
4. 拖入兩張圖：
   -「+ Add start frame（首幀）」：上傳你的【真實街景店面照】
   -「+ Add end frame（尾幀）」：上傳本資料夾的 `flow_end_frame_80m.jpg`
5. 貼上以下【首尾幀升空專用 Prompt】並按 Generate：

--- 複製首尾幀升空 Prompt ---
{prompt_frames_lift}
--- 結束 ---

6. 下載產出的 10 秒影片，命名為 `flow_lift_10s.mp4`，放回 Google Drive 專案資料夾後執行 Colab Step 6（或丟回給 Agent），40 秒內自動無縫接上 10–30 秒真實 Google 3D 空拍並壓上所有繁體中文標籤！

====================================================================
【備選方案：全片 30 秒 V2V 實拍化（2 段 × 15 秒，共約 90 點）】
若想連 10–30 秒高空也經由 AI 重算光影，可切換為「Video → Ingredients → Omni Flash 1.2 (15s)」：

- 第 1 段：上傳 `flow_seg1_15s.mp4` + 你的實拍街景照 → 下載 `flow_out_seg1.mp4`（並存尾幀截圖）
--- 複製第 1 段 Prompt ---
{prompt_seg1}
--- 結束 ---

- 第 2 段：上傳 `flow_seg2_15s.mp4` + 第 1 段尾幀截圖 → 下載 `flow_out_seg2.mp4`
--- 複製第 2 段 Prompt ---
{prompt_seg2}
--- 結束 ---
"""

    guide_path = os.path.join(args.out_dir, "FLOW_操作指南與Prompt.txt")
    with open(guide_path, "w", encoding="utf-8") as f:
        f.write(guide_txt)

    print(f"[DONE] Google Flow pack ready in {args.out_dir}:")
    print(f"  - {end_80m_jpg} (Client-proof 80m End Frame for Flow Frames mode!)")
    print(f"  - {seg1_mp4} ({os.path.getsize(seg1_mp4)/1048576:.2f} MB)")
    print(f"  - {seg2_mp4} ({os.path.getsize(seg2_mp4)/1048576:.2f} MB)")
    print(f"  - {guide_path}")


if __name__ == "__main__":
    main()
