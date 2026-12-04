#!/usr/bin/env python3
"""
One-Click Google Colab Notebook Generator for Real Estate 3D Cinema
===================================================================
Generates a self-contained Google Colab Notebook (.ipynb) that runs:
  Cell 1: Install Playwright, Chromium, Pillow, Noto CJK TC fonts, ffmpeg & mount Google Drive
  Cell 2: Property config & MOI NLSC doorplate geocoding + 300m (with school districts) / 900m POIs
  Cell 3: Google Earth Photorealistic 3D Tiles 30s 3-act aerial capture + poi_tracks.json
          (reads GOOGLE_MAPS_API_KEY safely from Colab Secrets — never hardcoded!)
  Cell 4: Render instant 30s Google 3D preview with razor-sharp Traditional Chinese overlays
          + package Google Flow 2x15s MP4 clips & tailored prompts (zero extra API fee!)
  Cell 5: After generating 2x15s photorealistic clips in Google Flow (flow.google.com),
          auto-stitch & composite razor-sharp Traditional Chinese labels + realtor contact card!
"""

import argparse
import json
import os


def make_md_cell(text: str) -> dict:
    return {
        "cell_type": "markdown",
        "metadata": {},
        "source": [line + "\n" for line in text.strip("\n").splitlines()],
    }


def make_code_cell(code: str) -> dict:
    return {
        "cell_type": "code",
        "execution_count": None,
        "metadata": {},
        "outputs": [],
        "source": [line + "\n" for line in code.strip("\n").splitlines()],
    }


def build_notebook(
    address: str,
    title: str,
    pin_label: str,
    agent_info: str,
    aspect: str,
    bearing: float,
    street_desc: str,
    pois_data: dict | None,
    viewer_html: str,
    compose_py: str,
    fetch_py: str,
    flow_pack_py: str,
) -> dict:
    # Embed verified initial POI JSON if available so user can either run immediately OR re-query any new address
    initial_pois_json = json.dumps(pois_data, ensure_ascii=False, indent=2) if pois_data else ""

    cells = []

    # Intro Markdown
    cells.append(make_md_cell(f"""
# 🏢 房仲專用：30 秒 Google Earth 3D 物件生活圈空拍 ＋ Google Flow 防失真升空（一鍵 Colab）

本 Notebook 專為台灣房仲／代銷設計，解決「業主嫌低空街景不像現場」的痛點：
1. **內政部國土測繪圖資服務雲（NLSC）** 精準戶政門牌定位（支援地址或經緯度座標）＋ 地政段名（**免費免 API Key**）
2. **300m 核心機能（必含學區）＋ 900m 捷運站**自動盤點與真實步行分鐘數換算
3. **Google Earth Photorealistic 3D Tiles 真實立體大樓** 30 秒空拍（標準羅盤方位角對齊建築正面）
4. **業主認證防失真：Google Flow「Frames 首尾幀」升空模式（只花約 30 點！）**：
   - `0–10 秒`：以你的**真實手機店面實拍照**作首幀 → 升空接到 `flow_end_frame_80m.jpg`（Google Earth 3D 80m 畫面），**絕不讓 AI 亂改 1 樓招牌與騎樓！**
   - `10–30 秒`：直接銜接 **Google Earth 真實 3D 立體大樓空拍** ＋ 100% 銳利繁體中文 300m 機能／學區追蹤標籤！

---

### 🔑 新手手把手：如何申請 `GOOGLE_MAPS_API_KEY`（每月有免費額度，約 2 分鐘）
1. 前往 `https://console.cloud.google.com/` 建立新專案，並在左側「**帳單（Billing）**」綁定信用卡以啟用每月免費額度。
2. 前往 `https://console.cloud.google.com/apis/library/tile.googleapis.com`，點選「**啟用（Enable）**」**Map Tiles API**。
3. 前往 `https://console.cloud.google.com/apis/credentials` → 點「**＋ 建立憑證 → API 金鑰**」→ 複製 **`AIzaSy...`** 開頭的金鑰。
   - **⚠️ 重要防呆**：必須是 **`AIza...`** 開頭的標準金鑰（Vertex AI / Express 的 `AQ.` 金鑰會回傳 `401` 失敗！）；建議在「金鑰限制」只勾選 `Map Tiles API`。
4. **安全放入 Colab Secrets（絕不寫進程式、零洩漏風險）**：
   - 點本頁最左側的 **🔑（密鑰 / Secrets）** →「＋ 新增密鑰」→ 名稱填 `GOOGLE_MAPS_API_KEY`、值貼上 `AIza...` → **打開「筆記本存取權」開關**！
"""))

    # Cell 1: Install deps & mount Drive
    cells.append(make_md_cell("## Step 1：安裝環境套件與掛載 Google Drive（約 1 分鐘）"))
    cells.append(make_code_cell("""
# @title 1. 安裝 Playwright / Chromium / ffmpeg / 繁體中文字體並掛載 Google Drive
import os, subprocess

print("[1/3] 掛載 Google Drive...")
try:
    from google.colab import drive
    drive.mount('/content/drive', force_remount=False)
    DRIVE_BASE = "/content/drive/MyDrive/RealEstate_3D_Cinema"
except Exception as e:
    print("非 Colab 環境或未掛載 Drive，改存於 /content/work:", e)
    DRIVE_BASE = "/content/work/RealEstate_3D_Cinema"

os.makedirs(DRIVE_BASE, exist_ok=True)
os.makedirs("/content/scripts", exist_ok=True)

print("[2/3] 安裝系統工具 (ffmpeg + 思源黑體 Noto CJK)...")
subprocess.run("apt-get update -qq && apt-get install -y -qq ffmpeg fonts-noto-cjk", shell=True, check=True)

print("[3/3] 安裝 Python 套件 (playwright, pillow) 與 Chromium...")
subprocess.run("pip install -q playwright pillow && playwright install chromium && playwright install-deps chromium >/dev/null 2>&1 || true", shell=True, check=True)

print(f"✅ 環境就緒！成品將自動儲存於：{DRIVE_BASE}")
"""))

    # Cell 2: Write bundled scripts into /content/scripts/
    cells.append(make_md_cell("## Step 2：寫入內建核心引擎（CesiumJS 3D 檢視器、NLSC 定位、Flow 打包、高清中文合成）"))
    scripts_payload = {
        "viewer_template.html": viewer_html,
        "fetch_tw_property.py": fetch_py,
        "prepare_flow_pack.py": flow_pack_py,
        "compose_overlays.py": compose_py,
    }
    scripts_json_literal = json.dumps(scripts_payload, ensure_ascii=False)
    cells.append(make_code_cell(f"""
# @title 2. 部署內建腳本到 /content/scripts/
import json, os

SCRIPTS = {scripts_json_literal}

os.makedirs("/content/scripts", exist_ok=True)
for fname, content in SCRIPTS.items():
    p = os.path.join("/content/scripts", fname)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)
print("✅ 已部署核心腳本：", list(SCRIPTS.keys()))
"""))

    # Cell 3: Property configuration + NLSC Geocode & 300m/900m POI discovery
    cells.append(make_md_cell("## Step 3：物件設定 ＋ 內政部測繪雲（NLSC）定位與 300m 機能（含學區）盤點"))
    cells.append(make_code_cell(f"""
# @title 3. 設定物件資訊並盤點 300m 核心機能（含學區）與 900m 捷運
import json, os, re, subprocess

ADDRESS = {json.dumps(address, ensure_ascii=False)} # @param {{type:"string"}}
PROPERTY_TITLE = {json.dumps(title, ensure_ascii=False)} # @param {{type:"string"}}
PIN_LABEL = {json.dumps(pin_label, ensure_ascii=False)} # @param {{type:"string"}}
AGENT_INFO = {json.dumps(agent_info, ensure_ascii=False)} # @param {{type:"string"}}
ASPECT = {json.dumps(aspect)} # @param ["16:9", "9:16"]
NEAR_RADIUS_M = 300 # @param {{type:"integer"}}
ANCHOR_RADIUS_M = 900 # @param {{type:"integer"}}
START_BEARING_DEG = {bearing} # @param {{type:"number"}}
STREET_DESC_EN = {json.dumps(street_desc, ensure_ascii=False)} # @param {{type:"string"}}
USE_CACHED_POIS_IF_SAME_ADDR = True # @param {{type:"boolean"}}

safe_dir = re.sub(r"[^0-9A-Za-z\\u4e00-\\u9fff]+", "_", PROPERTY_TITLE or ADDRESS).strip("_")[:40]
WORK_DIR = os.path.join(DRIVE_BASE, safe_dir)
os.makedirs(WORK_DIR, exist_ok=True)
POIS_JSON = os.path.join(WORK_DIR, "property_pois.json")

PRELOADED_POIS = {json.dumps(pois_data, ensure_ascii=False) if pois_data else "None"}

if USE_CACHED_POIS_IF_SAME_ADDR and PRELOADED_POIS and PRELOADED_POIS.get("property", {{}}).get("input_address") == ADDRESS:
    PRELOADED_POIS["property"]["title"] = PROPERTY_TITLE
    with open(POIS_JSON, "w", encoding="utf-8") as f:
        json.dump(PRELOADED_POIS, f, ensure_ascii=False, indent=2)
    print("✅ 已載入預先驗證完成的內政部測繪雲定位與 300m/900m 機能清單！")
else:
    print("🔎 正在即時查詢內政部國土測繪圖資服務雲 (NLSC) 與周邊機能...")
    subprocess.run([
        "python3", "/content/scripts/fetch_tw_property.py",
        "--address", ADDRESS,
        "--title", PROPERTY_TITLE,
        "--near-radius", str(NEAR_RADIUS_M),
        "--anchor-radius", str(ANCHOR_RADIUS_M),
        "--max-highlights", "7",
        "--out", POIS_JSON,
    ], check=True)

pdata = json.load(open(POIS_JSON, "r", encoding="utf-8"))
prop = pdata["property"]
adm = prop.get("admin") or {{}}
print(f"\\n📍 精準門牌：{{prop['matched_address']}}")
print(f"🌐 WGS84 坐標：lat={{prop['lat']}}, lon={{prop['lon']}} | 地段：{{adm.get('county','')}}{{adm.get('town','')}} {{adm.get('land_section','')}}")
print(f"\\n✨ 影片將標示的 {{len(pdata['highlights'])}} 大主打機能（300m 必含學區 + 900m 捷運）：")
for i, h in enumerate(pdata["highlights"], 1):
    print(f"  {{i}}. [{{h['category']:11s}}] {{h['name']}} — {{h['dist_m']}}m（步行約 {{h['walk_min']}} 分，{{h['show_start_s']}}s 出現）")
print(f"\\n📁 專案輸出資料夾：{{WORK_DIR}}")
"""))

    # Cell 4: Google Earth Photorealistic 3D Tiles capture (30s)
    cells.append(make_md_cell("## Step 4：拍攝 Google Earth 真實立體 3D Tiles 30 秒空拍底片 ＋ 3D→2D 座標追蹤"))
    cells.append(make_code_cell("""
# @title 4. 啟動 Google Earth 真實 3D Tiles 拍攝 30 秒立體大樓空拍（自動讀取 Colab Secret）
import asyncio, base64, getpass, http.server, io, json, os, socketserver, struct, subprocess, threading, time, urllib.parse
from PIL import Image
from playwright.async_api import async_playwright

DURATION_S = 30 # @param {type:"integer"}
CAPTURE_FPS = 8 # @param {type:"integer"}
GROUND_ELLIPSOID_H = 22.0 # @param {type:"number"}
MAX_SSE = 10.0 # @param {type:"number"}

# 安全讀取 GOOGLE_MAPS_API_KEY（僅存在記憶體，絕不寫入檔案）
GOOGLE_MAPS_API_KEY = ""
try:
    from google.colab import userdata
    GOOGLE_MAPS_API_KEY = (userdata.get("GOOGLE_MAPS_API_KEY") or "").strip()
except Exception:
    pass
if not GOOGLE_MAPS_API_KEY:
    GOOGLE_MAPS_API_KEY = os.environ.get("GOOGLE_MAPS_API_KEY", "").strip()
if not GOOGLE_MAPS_API_KEY:
    GOOGLE_MAPS_API_KEY = getpass.getpass("請輸入 GOOGLE_MAPS_API_KEY (AIza...，留空則退回免費內政部平面正射影像)：").strip()

SOURCE_MODE = "google3d" if GOOGLE_MAPS_API_KEY else "nlsc-ortho"
if SOURCE_MODE == "google3d" and not GOOGLE_MAPS_API_KEY.startswith("AIza"):
    print("⚠️ 提醒：Map Tiles API 需使用 AIza... 開頭的標準 Google Maps API Key，AQ. 開頭金鑰會回傳 401！")
print(f"🌍 3D 來源模式：{SOURCE_MODE} | 比例：{ASPECT} | 長度：{DURATION_S}s @ {CAPTURE_FPS}fps")

prop_data = json.load(open(POIS_JSON, "r", encoding="utf-8"))
prop = prop_data["property"]
highlights = prop_data.get("highlights", [])

if ASPECT == "9:16":
    cap_w, cap_h, out_w, out_h, fov = 450, 800, 720, 1280, 62.0
else:
    cap_w, cap_h, out_w, out_h, fov = 800, 450, 1280, 720, 70.0

scale_x, scale_y = out_w / float(cap_w), out_h / float(cap_h)
total_frames = DURATION_S * CAPTURE_FPS

CAPTURE_DIR = os.path.join(WORK_DIR, "capture_3d")
os.makedirs(CAPTURE_DIR, exist_ok=True)
BASE_MP4 = os.path.join(CAPTURE_DIR, f"base_{SOURCE_MODE}_{DURATION_S}s.mp4")
TRACKS_JSON = os.path.join(CAPTURE_DIR, "poi_tracks.json")

async def run_google3d_capture():
    orig = os.getcwd()
    os.chdir("/content/scripts")
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    httpd = socketserver.TCPServer(("127.0.0.1", 0), Quiet)
    port = httpd.server_address[1]
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    qs = urllib.parse.urlencode({
        "source": SOURCE_MODE,
        "key": GOOGLE_MAPS_API_KEY,
        "lat": prop["lat"],
        "lon": prop["lon"],
        "ground_h": GROUND_ELLIPSOID_H,
        "bearing": START_BEARING_DEG,
        "fov": fov,
        "sse": MAX_SSE,
    })
    pois_js = [{"id": f"poi_{i}", "lat": h["lat"], "lon": h["lon"], "alt_offset": 18.0 if SOURCE_MODE == "google3d" else 4.0} for i, h in enumerate(highlights)]

    enc = subprocess.Popen([
        "ffmpeg", "-y", "-v", "error",
        "-f", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{out_w}x{out_h}", "-r", str(CAPTURE_FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
        BASE_MP4,
    ], stdin=subprocess.PIPE)

    track_frames = []
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=["--use-gl=angle", "--use-angle=swiftshader", "--enable-webgl", "--ignore-gpu-blocklist", "--no-sandbox"],
            )
            page = await browser.new_page(viewport={"width": cap_w, "height": cap_h})
            await page.goto(f"http://127.0.0.1:{port}/viewer_template.html?{qs}", wait_until="domcontentloaded")
            await page.wait_for_function("window.RE_READY === true || window.RE_ERROR !== null", timeout=60000)
            err = await page.evaluate("window.RE_ERROR")
            if err:
                raise RuntimeError(f"CesiumJS 載入失敗：{err}")

            await page.evaluate("pois => window.setPois(pois)", pois_js)

            print("[1/2] 預載真實 Google Earth 3D Tiles 避免模糊跳幀...")
            for u_warm in (0.95, 0.55, 0.15):
                t0 = time.time()
                r = await page.evaluate(f"window.setFrame({u_warm}, 85)")
                print(f"  預熱 u={u_warm}: tilesLoaded={r['loaded']} alt={r['alt']}m ({time.time()-t0:.1f}s)")

            print(f"[2/2] 開始擷取 {total_frames} 幀真實 3D 空拍影片 -> {BASE_MP4}...")
            t_cap = time.time()
            for f in range(total_frames):
                u = f / float(max(1, total_frames - 1))
                res = await page.evaluate(f'''async () => {{
                    const r = await window.setFrame({u:.6f}, 0);
                    const c = document.querySelector('#cesiumContainer canvas');
                    r.dataUrl = c.toDataURL('image/jpeg', 0.92);
                    return r;
                }}''')
                raw_jpg = base64.b64decode(res["dataUrl"].split(",", 1)[1])
                im = Image.open(io.BytesIO(raw_jpg)).convert("RGB")
                if im.size != (out_w, out_h):
                    im = im.resize((out_w, out_h), Image.Resampling.LANCZOS)
                enc.stdin.write(im.tobytes())

                scaled = {pid: {"x": round(pt["x"]*scale_x, 1), "y": round(pt["y"]*scale_y, 1), "visible": pt["visible"]} for pid, pt in res["projected"].items()}
                track_frames.append({"frame": f, "t": round(f/float(CAPTURE_FPS), 3), "u": round(u, 5), "alt_m": res["alt"], "points": scaled})
                if (f + 1) % 30 == 0 or f == 0 or f == total_frames - 1:
                    print(f"  進度 {f+1}/{total_frames} (t={f/CAPTURE_FPS:.1f}s, alt={res['alt']}m, 耗時={time.time()-t_cap:.1f}s)")
            await browser.close()
    finally:
        enc.stdin.close()
        enc.wait()
        httpd.shutdown()
        os.chdir(orig)

    pois_meta = [dict(h, id=f"poi_{i}") for i, h in enumerate(highlights)]
    with open(TRACKS_JSON, "w", encoding="utf-8") as f:
        json.dump({
            "source": SOURCE_MODE, "width": out_w, "height": out_h, "fps": CAPTURE_FPS,
            "duration_s": DURATION_S, "radii": prop_data.get("radii", {"near_m": NEAR_RADIUS_M, "anchor_m": ANCHOR_RADIUS_M}),
            "property": prop, "pois": pois_meta, "frames": track_frames,
        }, f, ensure_ascii=False, indent=2)

await run_google3d_capture()
print(f"\\n✅ 真實 3D 底片完成：{BASE_MP4} ({os.path.getsize(BASE_MP4)/1048576:.2f} MB)")
print(f"✅ 3D→2D 座標追蹤檔完成：{TRACKS_JSON}")
"""))

    # Cell 5: Instant 3D labeled preview + Google Flow 2x15s Asset Pack
    cells.append(make_md_cell("## Step 5：立刻產出「Google 3D 標籤預覽片」＋ 打包「Google Flow 2×15 秒實拍素材包」"))
    cells.append(make_code_cell("""
# @title 5. 產出 3D 標籤預覽片 ＋ 打包 Google Flow 素材包（免額外 API 費！）
import os, subprocess

FLOW_PACK_DIR = os.path.join(WORK_DIR, "Google_Flow_素材包")
PREVIEW_3D_MP4 = os.path.join(WORK_DIR, f"preview_{SOURCE_MODE}_30s_with_labels.mp4")

# 若資料夾內有 street_photo_1.jpg 則自動啟用 0-4 秒實拍街景動態開場
INTRO_PHOTO = os.path.join(WORK_DIR, "street_photo_1.jpg")
intro_args = ["--intro-photo", INTRO_PHOTO] if os.path.exists(INTRO_PHOTO) else []

print("[1/2] 合成 Google 3D 標籤預覽片（先確認立體建築與 300m 機能＋學區對位）...")
subprocess.run([
    "python3", "/content/scripts/compose_overlays.py",
    "--video", BASE_MP4,
    "--tracks", TRACKS_JSON,
    "--pin-label", PIN_LABEL,
    "--agent-info", AGENT_INFO,
    "--out-fps", "24",
    "--out", PREVIEW_3D_MP4,
] + intro_args, check=True)

print("\\n[2/2] 打包 Google Flow 2×15 秒真實 3D 底片與專用 Prompt...")
subprocess.run([
    "python3", "/content/scripts/prepare_flow_pack.py",
    "--base-video", BASE_MP4,
    "--pois", POIS_JSON,
    "--aspect", ASPECT,
    "--street-desc", STREET_DESC_EN,
    "--out-dir", FLOW_PACK_DIR,
], check=True)

print("\\n" + "="*68)
print("🎬 Google Flow (https://flow.google.com/) 實拍化操作步驟：")
print("="*68)
with open(os.path.join(FLOW_PACK_DIR, "FLOW_操作指南與Prompt.txt"), "r", encoding="utf-8") as f:
    print(f.read())
"""))

    # Cell 6: Post-Flow Stitch + Razor-sharp Chinese Overlay Finalizer
    cells.append(make_md_cell("""
## Step 6：（從 Google Flow 下載影片後執行！）一鍵產出「業主認證零失真」30 秒房仲大片

支援兩種模式（程式會自動偵測你在 Drive 放了哪一種）：
- **★ 推薦防失真模式（Frames 首尾幀升空，只要 30 點！）**：把 Flow 產出的 10 秒升空片命名為 **`flow_lift_10s.mp4`** 放進專案資料夾 → 自動無縫接上 `10–30 秒` 真實 Google Earth 3D 立體建築空拍並壓上繁體中文標籤！
- **備選全片 V2V 模式（2×15s，約 90 點）**：把兩支影片命名為 `flow_out_seg1.mp4`、`flow_out_seg2.mp4` 放進專案資料夾 → 自動拼接成 30 秒並壓上標籤！
"""))
    cells.append(make_code_cell("""
# @title 6. 自動合成「實拍升空 ＋ Google 3D ＋ 高清繁體中文機能標示」終極 30 秒大片！
import os, subprocess

FLOW_LIFT_10S = os.path.join(WORK_DIR, "flow_lift_10s.mp4") # @param {type:"string"}
FLOW_SEG1 = os.path.join(WORK_DIR, "flow_out_seg1.mp4") # @param {type:"string"}
FLOW_SEG2 = os.path.join(WORK_DIR, "flow_out_seg2.mp4") # @param {type:"string"}
INTRO_PHOTO_PATH = os.path.join(WORK_DIR, "street_photo_1.jpg") # @param {type:"string"}
FINAL_MP4 = os.path.join(WORK_DIR, "FINAL_realestate_30s.mp4")

if os.path.exists(FLOW_LIFT_10S):
    print("★ 偵測到防失真首尾幀升空片 (flow_lift_10s.mp4)！正在無縫銜接 10-30s 真實 Google Earth 3D 空拍並壓上中文標籤...")
    subprocess.run([
        "python3", "/content/scripts/compose_overlays.py",
        "--video", BASE_MP4,
        "--flow-lift-clip", FLOW_LIFT_10S,
        "--tracks", TRACKS_JSON,
        "--pin-label", PIN_LABEL,
        "--agent-info", AGENT_INFO,
        "--out-fps", "24",
        "--out", FINAL_MP4,
    ], check=True)
    print(f"\\n🎉 防失真終極 30 秒房仲大片已完成並存入 Google Drive：{FINAL_MP4}")
elif os.path.exists(FLOW_SEG1) and os.path.exists(FLOW_SEG2):
    print("🎬 偵測到 2×15s Google Flow 影片，正在無縫拼接並壓上中文標籤...")
    cmd = [
        "python3", "/content/scripts/compose_overlays.py",
        "--videos", FLOW_SEG1, FLOW_SEG2,
        "--tracks", TRACKS_JSON,
        "--pin-label", PIN_LABEL,
        "--agent-info", AGENT_INFO,
        "--out-fps", "24",
        "--out", FINAL_MP4,
    ]
    if INTRO_PHOTO_PATH and os.path.exists(INTRO_PHOTO_PATH):
        cmd += ["--intro-photo", INTRO_PHOTO_PATH]
    subprocess.run(cmd, check=True)
    print(f"\\n🎉 終極 30 秒房仲大片已完成並存入 Google Drive：{FINAL_MP4}")
else:
    print("⚠️ 尚未找到 Google Flow 影片！請先照 Step 5 指南到 https://flow.google.com/ 生成並下載放到以下路徑之一：")
    print("  [推薦防失真模式]：", FLOW_LIFT_10S)
    print("  [備選全片 V2V]  ：", FLOW_SEG1, "與", FLOW_SEG2)
"""))

    return {
        "nbformat": 4,
        "nbformat_minor": 5,
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.12"},
            "colab": {"provenance": [], "gpuType": "T4"},
            "accelerator": "GPU",
        },
        "cells": cells,
    }


def main():
    parser = argparse.ArgumentParser(description="Generate one-click Google Colab Notebook for Google Earth 3D Tiles + Google Flow real-estate cinema")
    parser.add_argument("--address", required=True, help="Taiwan full address")
    parser.add_argument("--title", default="", help="Property/community title")
    parser.add_argument("--pin-label", default="本案位置", help="Main red pin label")
    parser.add_argument("--agent-info", default="", help="Realtor ending contact line")
    parser.add_argument("--aspect", choices=["16:9", "9:16"], default="16:9")
    parser.add_argument("--bearing", type=float, default=57.0, help="Starting street-facing bearing in degrees")
    parser.add_argument("--street-desc", default="Taiwan urban storefront and tree-lined boulevard in sunny afternoon daylight")
    parser.add_argument("--pois", default="", help="Optional pre-fetched property_pois.json to embed for instant run")
    parser.add_argument("--out", required=True, help="Output .ipynb path")
    args = parser.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    viewer_html = open(os.path.join(script_dir, "viewer_template.html"), encoding="utf-8").read()
    compose_py = open(os.path.join(script_dir, "compose_overlays.py"), encoding="utf-8").read()
    fetch_py = open(os.path.join(script_dir, "fetch_tw_property.py"), encoding="utf-8").read()
    flow_pack_py = open(os.path.join(script_dir, "prepare_flow_pack.py"), encoding="utf-8").read()

    pois_data = json.load(open(args.pois, encoding="utf-8")) if (args.pois and os.path.exists(args.pois)) else None

    nb = build_notebook(
        address=args.address,
        title=args.title or args.address,
        pin_label=args.pin_label,
        agent_info=args.agent_info,
        aspect=args.aspect,
        bearing=args.bearing,
        street_desc=args.street_desc,
        pois_data=pois_data,
        viewer_html=viewer_html,
        compose_py=compose_py,
        fetch_py=fetch_py,
        flow_pack_py=flow_pack_py,
    )

    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=2)
    print(f"[DONE] Generated Colab Notebook: {args.out} ({os.path.getsize(args.out)/1024:.1f} KB, {len(nb['cells'])} cells)")


if __name__ == "__main__":
    main()
