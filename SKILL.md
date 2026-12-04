---
name: realestate-3d-cinema
description: Taiwan real-estate 30-second 3D aerial & neighborhood amenity video generator for realtors and property marketers (房仲／代銷專用). Guides beginners through applying for required API keys (Google Maps Map Tiles API, optional Gemini/WaveSpeed), uses MOI NLSC Map Cloud (內政部國土測繪圖資服務雲) for exact Taiwan doorplate or GPS coordinate geocoding and cadastral section lookup (free, no key), automatically discovers surrounding 300m near-range amenities (school districts 學區, parks, bus stops, convenience stores, supermarkets) and 900m anchor transit (MRT), generates a one-click Google Colab Notebook for Google Earth Photorealistic 3D Tiles capture, guides realtors through the client-proof Google Flow Frames lift-off workflow (real street photo -> 80m Google Earth 3D -> 460m panorama, ~30 Flow credits, zero fake storefronts), and composites razor-sharp motion-tracked Traditional Chinese callout labels and compliance notice. Use whenever the user wants a property/realtor neighborhood aerial video with marked amenities.
---
# Real Estate 3D Cinema (房仲專用：30 秒物件生活圈空拍＋機能標示)

專為台灣房仲、代銷與屋主設計的 **30 秒防失真物件空拍宣傳片**工作流：只要提供**台灣門牌地址或經緯度座標**（並附上 1–3 張手機實拍街景／建物正面照），即可自動完成：
1. 透過 **內政部國土測繪圖資服務雲（NLSC）** 取得精準戶政門牌坐標與地政段名（`縣市 / 區 / 地段 / 村里`，**免費免 API Key**）。
2. 自動盤點 **近距 300m 內核心生活機能（必含學區 國小／國中／高中、公園、公車站、便利超商、超市）** 與 **遠距 900m 內重要交通節點（捷運站、醫院）**，並換算真實步行分鐘數。
3. 透過 **一鍵 Google Colab Notebook** 拍攝 **Google Earth Photorealistic 3D Tiles 真實立體大樓** 30 秒空拍（標準羅盤方位角對齊建築正面，同步輸出逐幀 3D→2D 座標追蹤檔）。
4. **業主認證防失真做法（不讓 AI 瞎編 1 樓招牌！）**：
   - `0–10 秒`：引導房仲用現有的 **Google Flow（`flow.google.com`）點數** 走 **「Frames 首尾幀」模式**（首幀＝你的真實店面照 → 尾幀＝Google Earth 3D 80m 畫面，只花約 **30 點**！），從 100% 真實門面平滑升空！
   - `10–30 秒`：直接無縫銜接 **真實 Google Earth 3D 立體建築中高空**，並由本機／Colab 腳本壓上 **100% 銳利不亂碼的繁體中文 300m 機能＋學區氣泡標籤、紅色脈衝「本案位置」光標、聯絡名片片尾卡與不動產廣告合規小字**！

---

## Step 0: 新手手把手 API Key 申請教學（先引導，絕不寫死金鑰）

先默默檢查環境是否已有需要的金鑰（**絕不印出或把明碼金鑰寫進檔案／GitHub**）。若使用者尚未申請，提供以下 2 分鐘手把手教學：

### 🗺️ 1. 台灣內政部測繪雲（NLSC）定位與 300m 機能查詢
- **完全免費、免申請任何 API Key！** 腳本直接連線官方公開圖資與開放 API。

### 🔑 2. Google Maps API Key（拍真實 Google Earth 立體 3D 大樓必備，每月有免費額度）
1. 開啟 `https://console.cloud.google.com/`，建立一個新專案，並在左側「**帳單（Billing）**」綁定信用卡以啟用每月免費額度。
2. 開啟 `https://console.cloud.google.com/apis/library/tile.googleapis.com`，點選「**啟用（Enable）**」**Map Tiles API**。
3. 開啟 `https://console.cloud.google.com/apis/credentials` → 點「**＋建立憑證 → API 金鑰**」，複製 **`AIzaSy...`** 開頭的金鑰。
   - **⚠️ 重要防呆**：必須是 **`AIza...`** 開頭的標準金鑰；Google Cloud Express / Vertex AI 的 **`AQ.` 開頭金鑰**會被 `tile.googleapis.com` 回傳 `401` 拒絕！
   - **🔒 安全建議**：在「金鑰限制 → API 限制」中勾選僅限 **Map Tiles API**；使用 Colab 時請把金鑰貼在 **Colab 左側 🔑 密鑰（Secrets）**（名稱 `GOOGLE_MAPS_API_KEY` 並打開「筆記本存取權」），絕不貼進公開 GitHub！
   - *(若使用者暫時不想綁卡，可先改跑免費內政部平面正射影像 `nlsc-ortho` 試看定位與標籤，但提醒業主正式成片務必使用 Google Earth 3D 才有真實立體建築！)*

### 🎬 3. Google Flow（推薦！免額外 API Key，直接花原本 Google AI 訂閱點數）
- 直接用 Google 帳號登入 `https://flow.google.com/` 即可（Free 每日 50 點、Google AI Plus 200 點／月、Pro 1,000 點／月、Ultra 10,000+ 點／月）。
- 使用 **Frames 首尾幀防失真模式（Omni Flash 1.2，720p 10 秒）** 只要 **約 30 點**，零額外 API 費用！

### 🤖 4. （選用）全自動 API 渲染金鑰（不想手動開 Google Flow 時才需要）
- **Google AI Studio `GEMINI_API_KEY`**（`gemini-omni-1.2-flash`，約 \$0.07/秒）：
  1. 前往 `https://aistudio.google.com/apikey` 登入 Google 帳號 → 點「**Create API key**」。
  2. 確認專案已開啟付費層級（Paid Tier）。
- **WaveSpeed AI `WAVESPEED_API_KEY`**（Wan 3.0 1080p / Kling O3 4K）：
  1. 前往 `https://wavespeed.ai/` 登入 → 到 `https://wavespeed.ai/billing` 加值 \$5–\$10 → 到 `https://wavespeed.ai/accesskey` 建立並複製 **`wsk_live_...`** 金鑰。

---

## Step 1: 收集物件資訊與偏好設定

當使用者提供地址或座標時，快速確認以下 4 件事（若已提供則直接執行）：
1. **物件地址或經緯度座標 ＋ 案名／標的名稱**：支援地址（如 `新北市三重區三和路四段276號`）或直接給座標（如 `25.077253, 121.485319`）。
2. **手機實拍街景照（強烈必備！）**：1–3 張手機拍的建物正面與路口照。**務必向使用者強調：低空 1 樓街景用手機實拍最真實，Google Earth 3D 是高空航拍模型，不適合拿來當 1 樓街景！**
3. **影片比例**：`16:9`（591／YouTube／FB）或 `9:16`（IG Reels／YT Shorts／TikTok）。
4. **執行環境**：
   - **🌟 一鍵 Google Colab Notebook（推薦）**：免本機安裝、用 Colab Secrets 安全放 `GOOGLE_MAPS_API_KEY` 直接拍出真實立體 Google 3D。
   - **💻 本機／雲端終端機直接執行**：適合環境已備妥金鑰與 Chromium 的進階使用者。

---

## Step 2: 內政部測繪雲定位 ＋ 300m 機能（必含學區）/ 900m 捷運盤點

執行 `scripts/fetch_tw_property.py`（同時支援 `--address` 或 `--coords "lat,lon"`，預設 `near-radius=300` 並強制優先收錄**學區 國小／國中／高中**）：

```bash
# 用門牌地址查詢：
python3 scripts/fetch_tw_property.py \
  --address "新北市三重區三和路四段276號" \
  --title "住商不動產 三重三和捷運加盟店" \
  --near-radius 300 --anchor-radius 900 --max-highlights 7 \
  --out ./work/property_pois.json

# 或直接用經緯度座標查詢（一樣會反查內政部縣市／地段）：
python3 scripts/fetch_tw_property.py \
  --coords "25.077253,121.485319" \
  --title "住商不動產 三重三和捷運加盟店" \
  --near-radius 300 --anchor-radius 900 --max-highlights 7 \
  --out ./work/property_pois.json
```

產出後先列出精選的 6–7 個機能清單（確認包含學區、捷運、公園、超商），讓房仲確認無誤再往下跑。

---

## Step 3: 拍攝 30 秒 Google Earth 真實立體 3D 底片（標準羅盤方位角）

### 🌟 路線 A：產出一鍵 Google Colab Notebook（推薦！）
```bash
python3 scripts/generate_colab_notebook.py \
  --address "新北市三重區三和路四段276號" \
  --title "住商不動產 三重三和捷運加盟店" \
  --pin-label "本案位置｜住商不動產" \
  --agent-info "住商不動產 三重三和捷運加盟店｜02-2280-0777" \
  --aspect 16:9 --bearing 57 \
  --pois ./work/property_pois.json \
  --out ./work/RealEstate_3D_Colab.ipynb
```
- 上傳至 Google Drive 時務必指定 `--mime-type "application/vnd.google.colaboratory"`。
- `--bearing` 採用標準羅盤方位角（`0°=正北, 90°=正東, 180°=正南, 270°=正西`），請指向「站在建物正前方馬路回頭看建築」的方位。

### 💻 路線 B：本機直接擷取
```bash
python3 scripts/capture_realestate3d.py \
  --pois ./work/property_pois.json \
  --source google3d --aspect 16:9 --duration 30 --fps 8 --bearing 57 \
  --out-dir ./work/capture
```
*(若事後僅微調要顯示的機能清單，可加 `--tracks-only` 只要 10 秒就能重算 `poi_tracks.json`，免重拍影片！)*

---

## Step 4: 業主認證防失真 — Google Flow（`https://flow.google.com/`）實拍化作業

> [!IMPORTANT]
> **透過 Antigravity 內建瀏覽器（`browser` subagent）半自動操作時的安全規範**：
> 1. 優先使用右側內建瀏覽器（`Model: "flash"`）開啟 `https://flow.google.com/`，方便使用者直接登入自己的 Google 帳號。
> 2. 內建瀏覽器安全政策會阻擋 Agent 在 Google 網域觸發 `setInputFiles` 上傳檔案。務必先請使用者手動點擊「上傳媒體」上傳素材後，再由 Agent 接手選取素材、貼上 Prompt、算圖與下載。

### 路線 1（★ 最推薦）：Google Flow「Frames 首尾幀升空模式」（只花約 30 點，絕不亂改 1 樓招牌！）
1. 執行 `scripts/prepare_flow_pack.py`（Colab Step 5 會自動跑），產出：
   - **`flow_end_frame_80m.jpg`**：Google Earth 3D 在 `t=10s`（高度約 80m）的真實立體空拍截圖
   - **`FLOW_操作指南與Prompt.txt`**：客製化操作步驟與防失真英文 Prompt
   - *(另附 `flow_seg1_15s.mp4`、`flow_seg2_15s.mp4` 供路線 2 全片 V2V 使用)*
2. 在 `https://flow.google.com/` 操作（2 分鐘）：
   - 建立新專案 → 點模型名稱 → 選 **「Video」→「Frames（首尾幀）」→「Omni Flash 1.2」**。
   - 規格選 **`16:9`（或 `9:16`）、`10s`、`720p`**（約 30 點）。
   - **Start Frame（首幀）**：上傳你的**手機實拍真實店面照**（100% 現場原貌！）。
   - **End Frame（尾幀）**：上傳 `flow_end_frame_80m.jpg`（Google Earth 3D 80m 真實高空）。
   - 貼上指南裡的【首尾幀升空 Prompt】→ 按 **Generate** → 下載命名為 **`flow_lift_10s.mp4`**！

### 路線 2（全片實拍電影感）：Google Flow「Ingredients 2×15s 兩段式接續」（約 90 點）
1. 設定 **`Video → Ingredients（素材）→ Omni Flash 1.2 → 16:9 → 15s → 720p`**。
2. **第 1 段（0–15s）**：僅選取 `flow_seg1_15s.mp4` ＋ **1–3 張實拍街景照**（勿選入 `flow_seg2_15s.mp4`），貼上第 1 段 Prompt 生成並下載；於 Flow 播放器拉到 `00:15:00` 點擊 **「儲存影格（Save frame）」**。
3. **第 2 段（15–30s）**：清空舊素材，僅選取 `flow_seg2_15s.mp4` ＋ **第 1 段儲存的尾幀影格**（鎖定陽光與色調一致），貼上第 2 段 Prompt 生成並下載。

> **為什麼業主一定會滿意？**
> 路線 1 的 0–10 秒從真實店面照平滑升空並無縫接上真實 Google Earth 3D；路線 2 則透過實拍街景照＋尾幀鎖定維持真實招牌與街區幾何，**完全避免 AI 亂編假街景與亂碼招牌**！

*(若使用者仍希望全自動 API 渲染，亦可選用 `scripts/gemini_omni_realestate_v2v.py` 或 `scripts/wavespeed_realestate_v2v.py`。)*

---

## Step 5: 自動銜接 ＋ 疊加高清繁體中文機能標示與房仲片尾卡

### 方式 A：搭配 3D→2D 動態追蹤（`compose_overlays.py`，適用路線 1 & Colab）
將 Flow 下載的 `flow_lift_10s.mp4` 放回 Drive 執行 Colab Step 6，或本機執行（已支援 Windows `msjhbd.ttc` 與 Linux `NotoSansCJK`）：

```bash
# ★ 推薦防失真模式：0-10s Flow 首尾幀實拍升空 ＋ 10-30s 真實 Google Earth 3D 空拍
python3 scripts/compose_overlays.py \
  --video ./work/capture/base_google3d_30s.mp4 \
  --flow-lift-clip ./work/flow_lift_10s.mp4 \
  --tracks ./work/capture/poi_tracks.json \
  --pin-label "本案位置｜住商不動產" \
  --agent-info "住商不動產 三重三和捷運加盟店｜02-2280-0777" \
  --out-fps 24 \
  --out ./work/FINAL_realestate_30s.mp4
```

### 方式 B：橫直雙版一鍵合成（`compose_flow_video.py`，適用路線 2 雙段 V2V 與手機直式輸出）
提供實拍開場照、兩段 15s 成片與地標設定檔 `project_config.json`，一次輸出 **16:9 橫式（`1280×720`）** 與 **9:16 直式（`1080×1920`）** 雙版本（內建 Pillow `BICUBIC` 亞像素防抖實拍開場、全程「本案位置」脈衝追蹤、實景地標旗標與引導線、直式保留完整橫向視野＋下方大字步行卡）：

```bash
python3 scripts/compose_flow_video.py --config ./work/project_config.json
```

---

## Step 6: 交付成品

- 上傳一鍵 Colab Notebook（`application/vnd.google.colaboratory`）、Flow 素材包與最終成片至 Google Drive，並建立可點擊 `.url.json` 卡片。
- 提醒使用者 API 金鑰僅存放於 Colab Secrets 或記憶體，絕不寫入檔案或推上 GitHub。

## Bundled Files
- `scripts/fetch_tw_property.py` — 內政部測繪雲（NLSC）門牌／經緯度座標定位 ＋ 地政段名查詢 ＋ 300m 機能（必含學區）/ 900m 捷運自動盤點。
- `scripts/viewer_template.html` — CesiumJS 30 秒三幕式房仲空拍檢視器（標準羅盤方位角、支援 Google Earth 3D Tiles 與免費內政部正射影像 `PHOTO2`）＋逐幀 3D→2D 投影。
- `scripts/capture_realestate3d.py` — 30 秒擷取器（16:9 / 9:16、支援 `--tracks-only`）＋ `poi_tracks.json` 追蹤檔輸出。
- `scripts/generate_colab_notebook.py` — 一鍵產出含 API 申請教學、Google Earth 3D Tiles、防失真 Flow Frames 與中文標籤合成的 `.ipynb` Colab Notebook。
- `scripts/prepare_flow_pack.py` — 產出 `flow_end_frame_80m.jpg`（防失真 Frames 尾幀）、2×15s MP4 素材包與客製化中文操作指南／Prompt。
- `scripts/compose_overlays.py` — 支援 `--flow-lift-clip`（實拍升空無縫接 Google 3D）與 `--videos`（多段拼接）的 24fps 高清繁體中文動態標籤與名片片尾卡合成器（跨 Windows / Linux 字型支援）。
- `scripts/compose_flow_video.py` — 以 JSON 設定檔一次輸出 `16:9` 橫式＋`9:16` 直式雙版本（含 Pillow `BICUBIC` 亞像素防抖實拍開場、全程「本案位置」脈衝光標、實景地標旗標與引導線、直式大字步行資訊卡）。
- `scripts/gemini_omni_realestate_v2v.py` — （選用）Google AI Studio `gemini-omni-1.2-flash`（`GEMINI_API_KEY`）全自動實拍腳本。
- `scripts/wavespeed_realestate_v2v.py` — （選用）WaveSpeed AI（`WAVESPEED_API_KEY`）全自動實拍腳本。
