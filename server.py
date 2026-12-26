#!/usr/bin/env python3
"""大起司全能下載器 (web prototype) — paste link, preview, download video/audio.
Uses yt-dlp. Local prototype only; not deployed.
"""
import json, os, re, shutil, subprocess, sys, tempfile, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, quote

BASE = os.path.dirname(os.path.abspath(__file__))
YTDLP = os.path.join(BASE, ".venv", "bin", "yt-dlp")
if not os.path.exists(YTDLP):
    YTDLP = shutil.which("yt-dlp") or "yt-dlp"
PORT = int(os.environ.get("PORT", "8765"))
MAX_MB = 500  # refuse absurdly large downloads in prototype

ALLOWED = {
    "tiktok.com": "TikTok", "vm.tiktok.com": "TikTok", "vt.tiktok.com": "TikTok",
    "instagram.com": "Instagram",
    "youtube.com": "YouTube", "youtu.be": "YouTube", "m.youtube.com": "YouTube",
    "x.com": "X", "twitter.com": "X",
    "facebook.com": "Facebook", "fb.watch": "Facebook", "m.facebook.com": "Facebook",
}

def platform_of(url):
    try:
        host = (urlparse(url).hostname or "").lower()
    except Exception:
        return None
    if urlparse(url).scheme not in ("http", "https"):
        return None
    for dom, name in ALLOWED.items():
        if host == dom or host.endswith("." + dom):
            return name
    return None

def run_ytdlp(args, timeout=120):
    return subprocess.run([YTDLP, "--no-warnings", "--no-playlist"] + args,
                          capture_output=True, text=True, timeout=timeout)

def friendly_error(stderr):
    s = (stderr or "").lower()
    if "private" in s or "login" in s or "sign in" in s or "cookies" in s:
        return "這個內容需要登入或不是公開的，沒辦法下載。"
    if "unavailable" in s or "not found" in s or "404" in s:
        return "找不到這個影片，可能已被刪除或連結錯誤。"
    if "unsupported url" in s:
        return "這個連結格式目前不支援。"
    if "age" in s:
        return "這個影片有年齡限制，沒辦法下載。"
    return "讀取失敗，請確認連結正確、影片是公開的，再試一次。"

def get_info(url):
    r = run_ytdlp(["-J", "--skip-download", url], timeout=90)
    if r.returncode != 0:
        raise RuntimeError(friendly_error(r.stderr))
    d = json.loads(r.stdout)
    if d.get("_type") == "playlist" and d.get("entries"):
        d = d["entries"][0]
    return {
        "title": d.get("title") or "(無標題)",
        "thumbnail": d.get("thumbnail"),
        "duration": d.get("duration"),
        "uploader": d.get("uploader") or d.get("channel"),
        "extractor": d.get("extractor_key"),
        "webpage_url": d.get("webpage_url") or url,
    }

def download_file(url, kind):
    """Download to temp dir, return (path, filename). Caller deletes."""
    tmp = tempfile.mkdtemp(prefix="daqisi-web-")
    out = os.path.join(tmp, "%(title).80s.%(ext)s")
    if kind == "audio":
        args = ["-f", "bestaudio[ext=m4a]/bestaudio/best", "-o", out, url]
    else:
        args = ["-f", "bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
                "--merge-output-format", "mp4", "-o", out, url]
    r = run_ytdlp(args, timeout=600)
    files = [os.path.join(tmp, f) for f in os.listdir(tmp)
             if not f.endswith((".part", ".ytdl"))]
    if r.returncode != 0 or not files:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError(friendly_error(r.stderr))
    path = max(files, key=os.path.getsize)
    if os.path.getsize(path) > MAX_MB * 1024 * 1024:
        shutil.rmtree(tmp, ignore_errors=True)
        raise RuntimeError(f"檔案太大（超過 {MAX_MB}MB），原型版先不下載。")
    return tmp, path

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path in ("/", "/index.html"):
            body = open(os.path.join(BASE, "index.html"), "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path in ("/privacy-policy.html", "/app-ads.txt"):
            body = open(os.path.join(BASE, os.path.basename(u.path)), "rb").read()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8" if u.path.endswith(".html") else "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif u.path == "/api/health":
            self.send_json({"ok": True, "ytdlp": os.path.exists(YTDLP) or bool(shutil.which("yt-dlp"))})
        elif u.path == "/api/download":
            q = parse_qs(u.query)
            url = (q.get("url") or [""])[0].strip()
            kind = (q.get("type") or ["video"])[0]
            if kind not in ("video", "audio"):
                kind = "video"
            if not platform_of(url):
                self.send_json({"error": "目前支援 TikTok、Instagram、YouTube、X、Facebook 的公開連結。"}, 400)
                return
            try:
                tmp, path = download_file(url, kind)
            except subprocess.TimeoutExpired:
                self.send_json({"error": "下載太久了，請再試一次。"}, 504); return
            except Exception as e:
                self.send_json({"error": str(e)}, 502); return
            try:
                size = os.path.getsize(path)
                name = os.path.basename(path)
                ctype = "audio/mp4" if name.endswith(".m4a") else \
                        "audio/webm" if name.endswith(".webm") and kind == "audio" else "video/mp4"
                self.send_response(200)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(size))
                self.send_header("Content-Disposition",
                                 f"attachment; filename*=UTF-8''{quote(name)}")
                self.end_headers()
                with open(path, "rb") as f:
                    shutil.copyfileobj(f, self.wfile, 1024 * 256)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        else:
            self.send_json({"error": "not found"}, 404)

    def do_POST(self):
        if urlparse(self.path).path != "/api/info":
            self.send_json({"error": "not found"}, 404); return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            data = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            self.send_json({"error": "格式錯誤"}, 400); return
        url = (data.get("url") or "").strip()
        plat = platform_of(url)
        if not plat:
            self.send_json({"error": "目前支援 TikTok、Instagram、YouTube、X、Facebook 的公開連結，其他網站還不行。"}, 400)
            return
        try:
            info = get_info(url)
            info["platform"] = plat
            self.send_json(info)
        except subprocess.TimeoutExpired:
            self.send_json({"error": "讀取太久了，請再試一次。"}, 504)
        except Exception as e:
            self.send_json({"error": str(e)}, 502)

if __name__ == "__main__":
    print(f"大起司全能下載器: http://0.0.0.0:{PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
