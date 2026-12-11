"""Install locally, verify before enabling the scheduler."""
import argparse, datetime, json, os, plistlib, re, shutil, subprocess, sys, tempfile, time, urllib.request, xml.etree.ElementTree as ET
from pathlib import Path
from getpass import getpass
P=argparse.ArgumentParser()
P.add_argument('--folder',type=Path); P.add_argument('--chat');P.add_argument('--import-openclaw',action='store_true');P.add_argument('--legacy-log',type=Path);P.add_argument('--stage',action='store_true')
arg=P.parse_args();home=Path.home();repo=Path(__file__).resolve().parents[1];support=home/'Library/Application Support/HKRadioPodcast';support.mkdir(parents=True,exist_ok=True,mode=0o700);cfg=support/'config.json'
config=json.loads(cfg.read_text()) if cfg.exists() else {}
folder=(arg.folder or Path(config.get('folder','/Volumes/My Passport/hkradiopodcast'))).resolve(strict=True)
mount=next((p for p in folder.parents if p.is_mount()),None)
if not mount or mount==Path('/'):sys.exit('Connect the external disk and pass --folder if its name changed.')
ts='/Applications/Tailscale.app/Contents/MacOS/Tailscale'
if not Path(ts).exists():sys.exit('Install the standalone Tailscale macOS app and sign in, then rerun.')
s=json.loads(subprocess.check_output([ts,'status','--json']))
if s['BackendState']!='Running':sys.exit('Connect Tailscale and rerun.')
name=s['Self']['DNSName'].rstrip('.');assert name.endswith('.ts.net');config.update(folder=str(folder),mount=str(mount),url='https://'+name)
chat=arg.chat or config.get('chat')
service='hk.radio.podcast.telegram'
def token_exists():return subprocess.run(['security','find-generic-password','-s',service,'-a','bot'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0
token=None
if arg.import_openclaw:
    oc=home/'.openclaw';tg=json.loads((oc/'openclaw.json').read_text())['channels']['telegram']
    if not token_exists():token=tg.get('botToken')
    jobs=json.loads((oc/'cron/jobs.json').read_text())['jobs']
    job=next(j for j in jobs if j['name']=='RTHK podcast daily update')
    chat=chat or str(job['delivery']['to']).split(':')[-1]
if not token_exists():
    token=token or getpass('Telegram bot token (stored in login Keychain): ')
    if not re.fullmatch(r'[0-9]+:[A-Za-z0-9_-]+',token):sys.exit('Invalid bot token.')
    cmd=f'add-generic-password -s {service} -a bot -T /usr/bin/security -w {token}\n'
    subprocess.run(['/usr/bin/security','-i'],input=cmd,text=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True)
    if not token_exists():sys.exit('Keychain import failed.')
config['chat']=chat or input('Telegram chat ID: ').strip()
assert re.fullmatch('-?[0-9]+',config['chat'])
cfg.write_text(json.dumps(config));cfg.chmod(0o600)
uv=shutil.which('uv') or str(support/'tools/bin/uv')
if not Path(uv).is_file():
    subprocess.run([sys.executable,'-m','pip','install','--target',str(support/'tools'),'uv'],check=True)
if not (support/'venv/bin/python').exists():
    subprocess.run([uv,'venv','--python','3.12',str(support/'venv')],check=True)
subprocess.run([uv,'pip','install','--python',str(support/'venv/bin/python'),'-r',str(repo/'macpod/requirements.txt')],check=True)
for n in ['host.py','source.py']:shutil.copyfile(repo/'macpod'/n,support/n)
for n in ['feed.xml','podcast_logo.jpg']:shutil.copyfile(repo/n,support/n)
if arg.legacy_log:
    # The source log supplies dates/titles for existing local files outside the old feed.
    tree=ET.parse(folder/'feed.xml' if (folder/'feed.xml').exists() else support/'feed.xml')
    sys.path.insert(0,str(support))
    seed={}
    for d,t,k in re.findall(r'新集數: (\d{2}/\d{2}/\d{4}) - ([^\n]+) \(ID: (\d+)\)',arg.legacy_log.read_text()):seed[k]=(t,d)
    (support/'seed.json').write_text(json.dumps(seed,ensure_ascii=False))
    code="import host,json; t=host.feedread();c=t.find('channel');s=json.loads((host.APP/'seed.json').read_text());ids={host.file_for(i).split('_')[0] for i in c.findall('item')};[(host.add(c,k,*s[k])) for k in s if k not in ids and (host.ROOT/(k+'_0.mp3')).is_file()];host.publish(t)"
    subprocess.run([str(support/'venv/bin/python'),'-c',code],cwd=support,check=True)
else:
    subprocess.run([str(support/'venv/bin/python'),str(support/'host.py'),'publish'],check=True)
if not (folder/'last-scan.json').exists():
    checkpoint=json.loads((repo/'last_checked.json').read_text())['last_checked_date']
    (folder/'last-scan.json').write_text(json.dumps({'date':datetime.datetime.strptime(checkpoint,'%d/%m/%Y').date().isoformat()}))
app=home/'Applications/HKRadioPodcast.app';b=app/'Contents';(b/'MacOS').mkdir(parents=True,exist_ok=True)
source=repo/'macpod/Main.swift';stamp=support/'installed.swift'
if not (b/'MacOS/HKRadioPodcast').exists() or not stamp.exists() or source.read_bytes()!=stamp.read_bytes():
    (b/'Info.plist').write_bytes(plistlib.dumps(dict(CFBundleExecutable='HKRadioPodcast',CFBundleIdentifier='hk.radio.podcast.host',CFBundleName='HKRadioPodcast',CFBundlePackageType='APPL',CFBundleVersion='1',LSUIElement=True,NSRemovableVolumesUsageDescription='Read and update your selected podcast library on the external drive.')))
    subprocess.run(['swiftc',str(source),'-o',str(b/'MacOS/HKRadioPodcast')],check=True)
    subprocess.run(['codesign','--force','--sign','-',str(app)],check=True);shutil.copyfile(source,stamp)
agents=home/'Library/LaunchAgents';agents.mkdir(exist_ok=True);domain='gui/'+str(os.getuid());exe=str(b/'MacOS/HKRadioPodcast')
def agent(mode,extra):
    label='hk.radio.podcast.'+mode;pl=agents/(label+'.plist')
    # LaunchServices makes the dedicated app the responsible process for removable-volume consent.
    spec=dict(Label=label,ProgramArguments=['/usr/bin/open','-n','-W','-a',str(app),'--args',mode],**extra)
    if pl.exists() and plistlib.loads(pl.read_bytes())==spec and subprocess.run(['launchctl','print',domain+'/'+label],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0:return
    subprocess.run(['launchctl','bootout',domain+'/'+label],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    pl.write_bytes(plistlib.dumps(spec));subprocess.run(['launchctl','bootstrap',domain,str(pl)],check=True)
agent('serve',dict(RunAtLoad=True,KeepAlive=True,ThrottleInterval=20))
if arg.stage:print('Staged. Verify local playback and enable with install.command.');sys.exit()
for _ in range(30):
    try:
        with urllib.request.urlopen('http://127.0.0.1:18766/feed.xml',timeout=2) as f: items=ET.parse(f).findall('.//item')
        audio=items[0].find('enclosure').get('url').replace(config['url'],'http://127.0.0.1:18766')
        with urllib.request.urlopen(urllib.request.Request(audio,headers={'Range':'bytes=0-15'}),timeout=3) as f:assert f.status==206 and len(f.read())==16
        break
    except Exception:time.sleep(2)
else:sys.exit('Playback check failed. Check external-volume permission and service.log.')
if datetime.datetime.now().astimezone().utcoffset()!=datetime.timedelta(hours=8):sys.exit('Set Mac system time zone to Hong Kong before enabling the 08:00 launchd job.')
state=json.loads(subprocess.check_output([ts,'serve','status','--json'])) or {}
target=state.get('Web',{}).get(name+':443',{}).get('Handlers',{}).get('/')
if target and target.get('Proxy','').rstrip('/') not in ['http://127.0.0.1:18765','http://127.0.0.1:18766']:sys.exit('Existing HTTPS root is owned by another service.')
if state.get('AllowFunnel',{}).get(name+':443'):sys.exit('Turn off public Funnel for this hostname before publishing private audio.')
subprocess.run([ts,'serve','--bg','--https=443','http://127.0.0.1:18766'],check=True)
agent('update',dict(StartCalendarInterval=dict(Hour=8,Minute=0)))
agent('retry',dict(StartInterval=600))
print('Private feed:',config['url']+'/feed.xml','— 08:00 local time. Test with your phone.')
