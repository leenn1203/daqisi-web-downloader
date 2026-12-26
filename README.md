# 全能下載器-大起司（網頁版）

貼連結 → 預覽標題/縮圖 → 下載影片或只下載音檔。
支援平台（公開內容）：TikTok、Instagram、YouTube、X、Facebook（底層 yt-dlp）。

## 怎麼跑（本機）
```bash
cd ~/workspace/web-downloader
.venv/bin/python server.py
# 打開 http://127.0.0.1:8765
```
第一次在新機器要先裝 yt-dlp：
```bash
python3 -m venv .venv && .venv/bin/pip install yt-dlp
```
（合併高畫質影音需要系統有 ffmpeg）

## 檔案
- `server.py` — Python 標準函式庫伺服器，無框架。API：`POST /api/info`、`GET /api/download?type=video|audio&url=...`、`GET /api/health`
- `index.html` — 起司黃 UI，繁中，含聲明
- `.venv/` — yt-dlp 2026.12.12

## 已實測（2026-12-26，這台 VM）
- 首頁、health 正常
- YouTube 公開影片：預覽（標題/縮圖/作者/長度）✓、下載影片 mp4 ✓、只下載音檔 m4a ✓
- 不支援網站 → 誠實錯誤訊息 ✓
- TikTok：這台 VM 連 TikTok 逾時/被擋，讀取失敗（誠實顯示錯誤）。換一般網路/伺服器 IP 通常可通，需再實測。
- Instagram/X/Facebook：程式路徑相同（yt-dlp），尚未用真實公開連結逐一實測；IG/FB 常需要登入 cookie，公開貼文才有機會。

## 限制 / 上線前要解決
- 這是本機原型，**還沒部署、沒有公開網址**。要給別人用需要：伺服器（VPS 等）+ 網域 + HTTPS。
- AdSense：要有自己的網域網站、內容審核通過才能掛廣告；下載器類網站審核較嚴，不保證過。
- 平台會擋機房 IP（YouTube 偶爾跳登入驗證、TikTok 逾時），正式營運可能需要住宅代理/cookie，成本與風險要先想清楚。
- 私人/付費/需登入內容不下載；不繞 DRM。單檔上限 500MB（原型保護）。
- 著作權/平台條款風險同 App 版，聲明已寫在頁面下方。

## Render 部署
1. 把本資料夾推到 GitHub 公開倉庫（`.venv/` 等已由 `.gitignore` 排除）。
2. Render → New → Blueprint，選該倉庫，讀取 `render.yaml`；或 New Web Service 手動設定：
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `python server.py`
   - Plan: Free
3. 伺服器綁 `0.0.0.0:$PORT`（Render 自動給 PORT），健康檢查 `/api/health`。
注意：免費方案閒置會睡、流量有限；ffmpeg 合併高畫質影音在 Render Python 環境不保證可用，沒有時 yt-dlp 會退回單檔格式或報錯，屬已知限制。
