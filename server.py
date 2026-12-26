import json as j,os,shutil as sh,subprocess as sp,tempfile as tf
from http.server import BaseHTTPRequestHandler as BH,ThreadingHTTPServer as TS
from os.path import *
from urllib.parse import urlparse as up,parse_qs as pq,quote as qt
B=dirname(abspath(__file__));Y=join(B,'.venv/bin/yt-dlp')
if not exists(Y):Y=sh.which('yt-dlp') or 'yt-dlp'
A=dict(zip('tiktok.com instagram.com youtube.com youtu.be x.com twitter.com facebook.com fb.watch'.split(),'TikTok Instagram YouTube YouTube X X Facebook Facebook'.split()))
E='僅支援 TikTok、Instagram、YouTube、X、Facebook 公開連結。'
def plat(u):
 p=up(u);h=(p.hostname or '').lower()
 return next((v for k,v in A.items() if h==k or h.endswith('.'+k)),None) if p.scheme in ('http','https') else None
def run(a,t):return sp.run([Y,'--no-warnings','--no-playlist']+a,capture_output=True,text=True,timeout=t)
def err(s):
 s=(s or '').lower()
 for ks,m in [(('private','login','sign in','cookies'),'需登入或非公開，無法下載。'),(('unavailable','not found','404'),'找不到影片，可能已刪除或連結錯誤。'),(('unsupported url',),'連結格式不支援。'),(('age',),'有年齡限制，無法下載。')]:
  if any(k in s for k in ks):return m
 return '讀取失敗，請確認連結與公開狀態後再試。'
def info(u):
 r=run(['-J','--skip-download',u],90)
 if r.returncode:raise RuntimeError(err(r.stderr))
 d=j.loads(r.stdout)
 if d.get('_type')=='playlist' and d.get('entries'):d=d['entries'][0]
 return dict(zip('title thumbnail duration uploader extractor webpage_url'.split(),[d.get('title') or '(無標題)',d.get('thumbnail'),d.get('duration'),d.get('uploader') or d.get('channel'),d.get('extractor_key'),d.get('webpage_url') or u]))
def dl(u,k):
 t=tf.mkdtemp(prefix='dq-');o=join(t,'%(title).80s.%(ext)s')
 a=(['-f','bestaudio[ext=m4a]/bestaudio/best'] if k=='audio' else ['-f','bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best','--merge-output-format','mp4'])+['-o',o,u]
 r=run(a,600);fs=[join(t,f) for f in os.listdir(t) if not f.endswith(('.part','.ytdl'))]
 if r.returncode or not fs:sh.rmtree(t,ignore_errors=True);raise RuntimeError(err(r.stderr))
 p=max(fs,key=getsize)
 if getsize(p)>524288000:sh.rmtree(t,ignore_errors=True);raise RuntimeError('檔案超過 500MB，無法下載。')
 return t,p
class H(BH):
 log_message=lambda s,*a:None
 def hd(s,ct,n,c=200):
  s.send_response(c);s.send_header('Content-Type',ct);s.send_header('Content-Length',str(n))
 def js(s,o,c=200):
  b=j.dumps(o,ensure_ascii=False).encode();s.hd('application/json; charset=utf-8',len(b),c);s.end_headers();s.wfile.write(b)
 def nf(s):s.js({'error':'not found'},404)
 def do_GET(s):
  u=up(s.path)
  if u.path in ('/','/index.html'):
   b=open(join(B,'index.html'),'rb').read();s.hd('text/html; charset=utf-8',len(b));s.end_headers();s.wfile.write(b);return
  if u.path=='/api/health':s.js({'ok':True,'ytdlp':bool(sh.which(Y))});return
  if u.path!='/api/download':s.nf();return
  q=pq(u.query);url=(q.get('url') or [''])[0].strip();k=(q.get('type') or ['video'])[0]
  if k not in ('video','audio'):k='video'
  if not plat(url):s.js({'error':E},400);return
  try:t,p=dl(url,k)
  except sp.TimeoutExpired:s.js({'error':'下載太久，請再試一次。'},504);return
  except Exception as e:s.js({'error':str(e)},502);return
  try:
   n=basename(p);ct='audio/mp4' if n.endswith('.m4a') else 'audio/webm' if n.endswith('.webm') and k=='audio' else 'video/mp4'
   s.hd(ct,getsize(p));s.send_header('Content-Disposition',f"attachment; filename*=UTF-8''{qt(n)}");s.end_headers()
   with open(p,'rb') as f:sh.copyfileobj(f,s.wfile,262144)
  finally:sh.rmtree(t,ignore_errors=True)
 def do_POST(s):
  if up(s.path).path!='/api/info':s.nf();return
  try:d=j.loads(s.rfile.read(int(s.headers.get('Content-Length') or 0)) or b'{}')
  except Exception:s.js({'error':'格式錯誤'},400);return
  url=(d.get('url') or '').strip();pl=plat(url)
  if not pl:s.js({'error':E+'其他網站不行。'},400);return
  try:i=info(url);i['platform']=pl;s.js(i)
  except sp.TimeoutExpired:s.js({'error':'讀取太久，請再試一次。'},504)
  except Exception as e:s.js({'error':str(e)},502)
if __name__=='__main__':TS(('0.0.0.0',int(os.environ.get('PORT','8765'))),H).serve_forever()
