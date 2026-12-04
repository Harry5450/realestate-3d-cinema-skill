---
name: realestate-3d-cinema
description: 為台灣物件製作 30 秒繁體中文直式或橫式生活圈影片。以 Google Maps Platform Photorealistic 3D Tiles 與 Cesium 渲染立體建物，依同一鏡頭軌跡剪輯地標並驗收正式成片。適用房仲門市、物件或地址介紹。
---

# 物件 3D 空拍

使用 Python 3.11 以上、FFmpeg 與 ffprobe、Pillow、Playwright Chromium 和繁體中文字型。Linux 安裝 fonts-noto-cjk。Google Map Tiles API 由操作者在執行環境或 Colab Secrets 設定。請勿在聊天、指令、專案檔或日誌傳遞憑證值。

## 先確認用途和物件

1. 確認門牌或經緯度、片名、比例、片尾聯絡資訊、起始鏡位，以及來自可信圖資的物件地面 WGS84 橢球高。起始方位是**從物件看向攝影機**的羅盤角度。所在地的海拔高程需先換算為相同垂直基準。舊資料中的通用預設高度需重新查證。
2. Google Maps Platform 的公開影片條款列有應用程式功能宣傳片的特定條件。要交付房仲物件廣告，先確認另有適用的使用權，流程只記錄非機密的授權文件編號。填寫編號代表操作者已核對用途，程式無法認定授權有效性。缺乏授權時，回報具體缺項。參見 [Google 影片政策](https://developers.google.com/maps/documentation/tile/policies#video_creation_featuring_map_tiles_api)。
3. 用 fetch_tw_property.py 查物件與周邊地點。先核對位置、名稱和適合介紹的地點。規劃交通、採買、休憩或學校等具體機能。從 highlights 與 all_pois 移除不適用的候選。附近學校以校名呈現；直線公尺與實際步行路線分別查證。

## 正式成片流程

本機與 Colab 都執行 scripts/produce.py。準備好 POI 檔後，使用新的工作目錄。例如在 PowerShell 已設定案場參數時執行：

```powershell
python scripts/produce.py capture --pois $poisPath --run $runPath --ground-h $ellipsoidHeight --bearing $cameraBearing --aspect 9:16 --rights-reference $rightsReference --contact $contact
```

capture 開啟 Google 3D 場景，先檢查三個角度的圖磚與署名，再擷取 30 秒、24 fps 的實際瀏覽器畫面。每一格保留相機和螢幕投影資訊。若服務拒絕、圖磚逾時、署名缺失、或沒有地標能連續清楚顯示，閱讀錯誤、修正原因，使用新的工作目錄重試。只要求看定位的使用者可明確選擇 capture_realestate3d.py 的 --source nlsc-ortho。此路徑產生平面預覽。

**鏡頭節奏**：從低空斜角開始看見物件立面，掠過屋頂後升高環繞。依地標距離拉遠，在結尾停留。9–26 秒安排最多三個能在畫面停留的地點，每次顯示一個名稱和直線距離，接上聯絡卡。單一連續時間軸以相同影格索引繪製地標；任何變速、裁切、轉檔或另行替換底片都要重新渲染驗收。

**目視驗收**：代理人開啟該次 review.jpg 並播放 candidate.mp4，檢查門牌位置、立面、屋頂遮擋與近遠景視差、環繞方向、地標連線、手機可讀性及完整底部署名。三個角度都像平面或低空穿模時，調整鏡位或回報當地模型不足。能辨識一個地點時就只標一個。不要補造地標、門面或路線。

驗收合格後，使用這次顯示的 Review ID 和實際觀察記錄，輸出到新的交付目錄：

```powershell
python scripts/produce.py publish --run $runPath --delivery $deliveryPath --review-id $reviewId --review-note $visualReview
```

交付 final.mp4、review.jpg 和 render-report.json。比對報告中的 final_sha256 和實際影片雜湊即可核對檔案。這是同一受信任工作環境內的完整性檢查；人工檢視與授權確認由操作者負責。舊版 Flow 與任意素材合成器只用於草稿。缺少正式報告時交付狀態為預覽。

## Colab

執行 scripts/generate_colab_notebook.py --address ADDRESS --pois POIS --out realestate.ipynb。筆記本內含目前版本的程式，使用 Colab Secrets 中的 GOOGLE_MAPS_API_KEY。執行擷取後檢視候選影片，最後一格會下載交付壓縮檔。請從新版重新產生既有筆記本。
