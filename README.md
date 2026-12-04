# Real Estate 3D Cinema Skill（房仲專用 30 秒防失真物件生活圈空拍＋機能標示）

[繁體中文](#繁體中文) | [English](#english)

---

## 繁體中文

專為台灣房仲、代銷與屋主設計的 **30 秒防失真物件空拍生活圈宣傳片** Agent Skill。

只要提供**台灣門牌地址或經緯度座標**（並附上 1–3 張手機實拍街景照），即可自動完成：
1. **內政部國土測繪圖資服務雲（NLSC）精準定位（免費免 Key）**：支援門牌地址或經緯度直接反查縣市、行政區、村里與地政段名。
2. **自動盤點周邊生活機能**：
   - **近距 300m（必含學區！）**：學區（國小／國中／高中）、公園、便利超商、公車站、採買超市。
   - **遠距 900m**：捷運站、大型醫療與主幹道大生活圈。
3. **Google Earth 3D Tiles 一鍵 Colab 算圖（標準羅盤方位角）**：免本機安裝，在 Google Colab 安全讀取 `GOOGLE_MAPS_API_KEY` 拍出 30 秒真實立體大樓空拍與逐幀 `3D→2D` 座標追蹤檔。
4. **業主認證防失真：Google Flow「Frames 首尾幀」升空模式（只花約 30 點、不讓 AI 亂改 1 樓招牌！）**：
   - `0–10 秒`：以你的**真實店面街景照**作首幀 → 平滑升空接到 `flow_end_frame_80m.jpg`（Google Earth 3D 80m 畫面）。
   - `10–30 秒`：無縫銜接 **真實 Google Earth 3D 立體大樓中高空**，並疊加 100% 銳利的繁體中文 300m 機能＋學區標籤、紅色脈衝「本案位置」光標、房仲聯絡名片片尾卡與不動產廣告合規小字！

### 🔑 所需 API Key 申請方式
| 服務 | 是否必備 | 申請與取得方式 |
| :--- | :--- | :--- |
| **內政部測繪雲（NLSC）定位＋機能** | 內建必用 | **完全免費、免申請 API Key！** |
| **`GOOGLE_MAPS_API_KEY`**（Google Earth 3D） | 拍立體 3D 必備 | 至 [Google Cloud Console](https://console.cloud.google.com/) 建專案並綁定帳單（每月有免費額度）→ 啟用 [Map Tiles API](https://console.cloud.google.com/apis/library/tile.googleapis.com) → 至 [憑證頁](https://console.cloud.google.com/apis/credentials) 建立 **`AIza...`** 金鑰（注意：`AQ.` 金鑰不適用！）→ 安全放入 Colab 左側 🔑 Secrets |
| **Google Flow（`flow.google.com`）** | 推薦實拍升空 | **免 API Key！** 直接用 Google 帳號登入，使用既有 Google AI Plus/Pro/Ultra 訂閱點數（Frames 首尾幀 10 秒只花約 30 點） |
| **`GEMINI_API_KEY`**（選用全自動） | 選用 | 至 [Google AI Studio](https://aistudio.google.com/apikey) 建立金鑰並開通付費層級（Gemini Omni 1.2 Flash 約 \$0.07/秒） |
| **`WAVESPEED_API_KEY`**（選用全自動） | 選用 | 至 [wavespeed.ai/accesskey](https://wavespeed.ai/accesskey) 申請 `wsk_live_...`（Wan 3.0 1080p / Kling O3 4K） |

### 目錄結構

```text
.
├── SKILL.md                           # Agent Skill 完整指南（含 API 申請教學與防失真 Flow 流程）
├── README.md                          # 專案說明文件（中 / 英）
└── scripts/
    ├── fetch_tw_property.py           # 內政部測繪雲門牌/座標定位 + 300m 機能(含學區)/900m 捷運盤點
    ├── viewer_template.html           # CesiumJS 30 秒三幕式空拍（標準羅盤方位角）+ 3D->2D 座標投影
    ├── capture_realestate3d.py        # 30 秒擷取器 (16:9 / 9:16、支援 --tracks-only) + poi_tracks.json
    ├── generate_colab_notebook.py     # 一鍵產出 Google Earth 3D Tiles + Flow 防失真 Colab Notebook
    ├── prepare_flow_pack.py           # 產出 flow_end_frame_80m.jpg、2x15s 素材包與操作指南/Prompt
    ├── compose_overlays.py            # 24fps 繁體中文動態標籤合成器（支援 --flow-lift-clip 與 --videos）
    ├── gemini_omni_realestate_v2v.py  # （選用）Google AI Studio Gemini Omni 1.2 Flash 自動實拍腳本
    └── wavespeed_realestate_v2v.py    # （選用）WaveSpeed AI 多段實拍腳本
```

---

## English

Taiwan real-estate **30-second client-proof 3D aerial & neighborhood amenity video generator** Agent Skill.

- **Exact Taiwan Geocoding (Free, No Key)**: Uses MOI NLSC Map Cloud (`maps.nlsc.gov.tw`) for exact doorplate or direct WGS84 coordinate lookup + cadastral section (`TownVillagePointQuery`).
- **300m (School Districts Guaranteed) + 900m Transit POIs**: Combines NLSC Open APIs and OpenStreetMap Overpass.
- **Client-Proof Hybrid Workflow**: Starts from the realtor's **actual street-level storefront photo** (`0–10s`, smoothly lifted to 80m via Google Flow **Frames** mode for ~30 Flow credits — zero hallucinated shop signs!), then seamlessly transitions into **real Google Earth Photorealistic 3D Tiles** (`10–30s`, captured via one-click Google Colab Notebook using `GOOGLE_MAPS_API_KEY` in Colab Secrets) with razor-sharp motion-tracked Traditional Chinese labels.
