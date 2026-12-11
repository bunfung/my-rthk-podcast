"""Private RTHK podcast host. Configuration stays on the Mac."""
from pathlib import Path
import datetime as dt, email.utils, fcntl, json, os, re, shutil, sys, tempfile, subprocess, threading, functools, ipaddress
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import requests
APP=Path.home()/'Library/Application Support/HKRadioPodcast'
CFG=json.loads((APP/'config.json').read_text())
ROOT=Path(CFG['folder']); URL=CFG['url']; FEED=ROOT/'feed.xml'
HK=dt.timezone(dt.timedelta(hours=8))
IT='{http://www.itunes.com/dtds/podcast-1.0.dtd}'; AT='{http://www.w3.org/2005/Atom}'
ET.register_namespace('itunes',IT[1:-1]); ET.register_namespace('atom',AT[1:-1])
def volume():
    if not os.path.ismount(CFG['mount']) or ROOT.is_symlink() or not ROOT.is_dir():raise RuntimeError('外置碟未掛載或資料夾不可用')
def atomic(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        try:
            f.write(data);f.flush();os.fsync(f.fileno());os.replace(tmp,path)
        finally:tmp.unlink(missing_ok=True)
def feedread():
    volume(); return ET.parse(FEED if FEED.exists() else APP/'feed.xml')
def file_for(i):
    n=urlsplit(i.find('enclosure').get('url')).path.split('/')[-1]
    if not re.fullmatch(r'[0-9]+_0\.mp3',n):raise ValueError('Unexpected episode filename')
    return n
def publish(tree):
    volume(); c=tree.find('channel')
    c.find(AT+'link').set('href',URL+'/feed.xml')
    c.find('link').text=URL+'/feed.xml'
    for e in c.iter(IT+'image'):e.set('href',URL+'/cover.jpg')
    for e in c.findall('image/url'):e.text=URL+'/cover.jpg'
    build=c.find('lastBuildDate')
    if build is not None:build.text=email.utils.format_datetime(dt.datetime.now(HK))
    seen=set()
    for i in c.findall('item'):
        n=file_for(i);p=ROOT/n; e=i.find('enclosure')
        if p.is_symlink() or not p.is_file() or p.stat().st_size!=int(e.get('length')) or n in seen:raise RuntimeError('音檔不完整或重複 '+n)
        seen.add(n);e.set('url',URL+'/audio/'+n);i.find('link').text=URL+'/audio/'+n
    if not seen:raise RuntimeError('Refusing empty feed')
    items=c.findall('item')
    for i in items:c.remove(i)
    for i in sorted(items,key=lambda i:email.utils.parsedate_to_datetime(i.findtext('pubDate')),reverse=True):c.append(i)
    atomic(FEED,ET.tostring(tree.getroot(),encoding='utf-8',xml_declaration=True))
def add(c,id,title,day):
    n=id+'_0.mp3';p=ROOT/n;i=ET.SubElement(c,'item')
    for k,v in [('title',title+' ('+day+')'),('link',URL+'/audio/'+n),('guid','rthk-jiang-dong-jiang-xi-'+id),('pubDate',email.utils.format_datetime(dt.datetime.strptime(day,'%d/%m/%Y').replace(hour=22,minute=30,tzinfo=HK))),('description',title)]:
        el=ET.SubElement(i,k);el.text=v
        if k=='guid':el.set('isPermaLink','false')
    ET.SubElement(i,'enclosure',url=URL+'/audio/'+n,length=str(p.stat().st_size),type='audio/mpeg')
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_HEAD(self):self.respond(False)
    def do_GET(self):self.respond(True)
    def respond(self,body):
        path=urlsplit(self.path).path
        if path=='/feed.xml':p=FEED;mime='application/rss+xml'
        elif path=='/cover.jpg':p=APP/'podcast_logo.jpg';mime='image/jpeg'
        elif re.fullmatch(r'/audio/[0-9]+_0\.mp3',path):p=ROOT/path.split('/')[-1];mime='audio/mpeg'
        else:self.send_error(404);return
        try:
            volume()
            if p.is_symlink():raise FileNotFoundError
            f=p.open('rb')
        except FileNotFoundError:self.send_error(404);return
        except (OSError,RuntimeError):self.send_error(503);return
        with f:
            size=os.fstat(f.fileno()).st_size;lo,hi=0,size-1;rg=self.headers.get('Range')
            if rg is not None:
                m=re.fullmatch(r'bytes=(\d*)-(\d*)',rg)
                if m and any(m.groups()):
                    if m[1]:lo=int(m[1]);hi=min(hi,int(m[2])) if m[2] else hi
                    else:lo=max(0,size-int(m[2]))
                else:lo=size
                if lo>hi:self.send_response(416);self.send_header('Content-Range',f'bytes */{size}');self.end_headers();return
            self.send_response(206 if rg else 200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(hi-lo+1));self.send_header('Accept-Ranges','bytes')
            if rg:self.send_header('Content-Range',f'bytes {lo}-{hi}/{size}')
            self.end_headers()
            if body:
                f.seek(lo);left=hi-lo+1
                try:
                    while left:
                        b=f.read(min(left,262144))
                        if not b:break
                        self.wfile.write(b);left-=len(b)
                except (BrokenPipeError,ConnectionResetError):pass
def notify(text):
    token=subprocess.check_output(['/usr/bin/security','find-generic-password','-s','hk.radio.podcast.telegram','-a','bot','-w'],stderr=subprocess.DEVNULL,text=True).strip()
    try:r=requests.post('https://api.telegram.org/bot'+token+'/sendMessage',json={'chat_id':CFG['chat'],'text':text[:3900]},timeout=30)
    except requests.RequestException:raise RuntimeError('Telegram 網絡連線失敗') from None
    if not r.ok or not r.json().get('ok'):raise RuntimeError('Telegram 發送失敗 HTTP '+str(r.status_code))
    return r.json()['result']['message_id']
def run():
    import source
    volume();tree=feedread();c=tree.find('channel');known={file_for(i).split('_')[0] for i in c.findall('item')}
    state=ROOT/'last-scan.json';floor=dt.date.fromisoformat(json.loads(state.read_text())['date']) if state.exists() else max(email.utils.parsedate_to_datetime(i.findtext('pubDate')).date() for i in c.findall('item'))
    floor-=dt.timedelta(days=3);today=dt.datetime.now(HK).date();added=[]
    for prog in source.PROGRAMMES:
        months=source.get_available_months(prog)
        if not months:raise RuntimeError('港台月份清單讀取失敗')
        for ym in months:
            if ym<floor.strftime('%Y%m'):break
            for ep in source.get_episodes_by_month(ym,prog):
                id=str(ep['id']); day=ep['date'];title=source.clean_html(ep['title']);date=source.parse_date(day)
                if not date or date<floor or id in known or source.is_skip_notice_episode(title):continue
                if not re.fullmatch('[0-9]+',id):raise ValueError('Unexpected ID')
                if not source.check_host_qualification(id,prog)[0]:continue
                target=ROOT/(id+'_0.mp3')
                if not target.exists():
                    url=source.get_audio_url(id,prog)
                    if not url:raise RuntimeError('未能取得音檔 '+id)
                    with tempfile.TemporaryDirectory(dir=ROOT,prefix='.download-') as scratch:
                        source.MP3_DIR=scratch
                        new=source.download_mp3(id,url,title)
                        if not new:raise RuntimeError('下載失敗 '+id)
                        os.link(new,target)
                add(c,id,title,day);known.add(id);added.append(title)
    publish(tree);atomic(state,json.dumps({'date':today.isoformat()}).encode())
    return f'新增 {len(added)} 集，RSS 共 {len(known)} 集。'+' '.join(added)
def job():
    with (APP/'update.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return
        process_job()
def process_job():
    marker=APP/'retry.json'; queue=APP/'notifications.json'
    mode=sys.argv[1]
    if mode=='retry' and not marker.exists() and not queue.exists():return
    pending=json.loads(queue.read_text()) if queue.exists() else []
    failed=False
    if mode!='retry' or marker.exists():
        try:
            if mode=='test-notify':msg='Mac mini 正式切換測試：launchd 已執行 Telegram 通知。'
            else:msg='✅ 講東講西：'+run();marker.unlink(missing_ok=True)
        except Exception as e:
            msg='⚠️ 講東講西更新失敗：'+str(e)[:220];failed=True;atomic(marker,b'{}')
        if msg not in pending:pending.append(msg)
        atomic(queue,json.dumps(pending,ensure_ascii=False).encode())
    while pending:
        mid=notify(pending[0]);print('Telegram accepted',mid,pending[0],flush=True);pending.pop(0);atomic(queue,json.dumps(pending,ensure_ascii=False).encode())
    queue.unlink(missing_ok=True)
    if failed:raise SystemExit(1)
if __name__=='__main__':
    if sys.argv[1]=='serve':
        ThreadingHTTPServer(('127.0.0.1',18766),Handler).serve_forever()
    elif sys.argv[1]=='publish':publish(feedread())
    elif sys.argv[1] in ('update','retry','test-notify'):job()
    else:raise SystemExit('unknown mode')
