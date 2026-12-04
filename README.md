# Real Estate 3D Cinema

為台灣房仲製作 30 秒物件生活圈影片，支援 9:16 和 16:9。正式版使用 Google Maps Platform Photorealistic 3D Tiles、Cesium、逐格地標追蹤與繁體中文剪輯。預設交付路徑需要已確認的物件影片使用權。

將整個 realestate-3d-cinema 目錄加入 Agent 的 skills 路徑。開啟 [SKILL.md](SKILL.md) 可查看本機和 Colab 操作方式、圖資與高度需求、授權條件、試拍驗收和交付檔案。

## 本機環境

使用 Python 3.11 以上，將 FFmpeg 和 ffprobe 加入 PATH，安裝繁體中文字型。建立虛擬環境後執行：

```sh
python -m pip install Pillow playwright
python -m playwright install chromium
python scripts/produce.py --help
python -m unittest discover -s tests
```

## 既有專案

舊版自動選用平面圖資的行為改為停止並回報原因。明確指定 --source nlsc-ortho 可製作平面定位預覽。舊版底片、追蹤檔、Flow 片段和筆記本可保留為草稿；新正式流程需要同一次擷取的 3D 素材、影格紀錄和目視驗收。Google 3D 影像的商用條件請見 [官方影片政策](https://developers.google.com/maps/documentation/tile/policies#video_creation_featuring_map_tiles_api)。
