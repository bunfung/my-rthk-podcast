import os,re,sys,subprocess,requests,logging
from datetime import datetime
logger=logging.getLogger(__name__)
CHANNEL = 'radio1'
PROGRAMMES = ['Free_as_the_wind', 'free_as_the_wind_sunday']
BASE_URL = 'https://www.rthk.hk'
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36',
    'Referer': f'https://www.rthk.hk/radio/{CHANNEL}/programme/{PROGRAMMES[0]}',
}

ALLOWED_HOSTS = ['蘇奭', '邱逸', '馬鼎盛', '馮天樂', '岑逸飛']
SKIP_NOTICE_KEYWORDS = [
    '節目暫停',
    '暫停',
    '特備節目',
    '敬請留意',
]

def parse_date(s):
    try:
        return datetime.strptime(s, '%d/%m/%Y').date()
    except:
        return None


def clean_html(text):
    return re.sub(r'<[^>]+>', '', text).strip()


def is_skip_notice_episode(title):
    normalized = clean_html(str(title or ''))
    return any(keyword in normalized for keyword in SKIP_NOTICE_KEYWORDS)


def load_json(path, default):
    try:
        with open(path, 'r', encoding='utf-8') as f:
            return json.load(f)
    except:
        return default


def save_json(path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ── RTHK 抓取 ─────────────────────────────────────────
def get_available_months(programme):
    from bs4 import BeautifulSoup
    url = f'{BASE_URL}/radio/{CHANNEL}/programme/{programme}'
    resp = requests.get(url, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, 'html.parser')
    months = []
    select = soup.find('select', class_='selMonWrap')
    if select:
        for opt in select.find_all('option'):
            val = opt.get('value', '').strip()
            if val and len(val) == 6:
                months.append(val)
    return sorted(months, reverse=True)


def get_episodes_by_month(ym, programme):
    url = f'{BASE_URL}/radio/catchUpByMonth'
    params = {'c': CHANNEL, 'p': programme, 'm': ym}
    resp = requests.get(url, params=params, headers=HEADERS, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    if data.get('status') == '1':
        return data.get('content', [])
    raise RuntimeError('港台月份查詢失敗')


def check_host_qualification(ep_id, programme=None):
    """
    檢查集數是否符合主持人條件
    返回 (qualify: bool, matched: list)
    """
    url = f'{BASE_URL}/radio/{CHANNEL}/programme/{programme or PROGRAMMES[0]}/episode/{ep_id}'
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        text = resp.text

        ep_hosts = []
        ep_guests = []
        programme_hosts = []

        pop_match = re.search(r'popEpiTit.*?</div>\s*</div>\s*</div>', text, re.DOTALL)
        if pop_match:
            section = pop_match.group(0)
            epidesc_match = re.search(r'epidesc.*?</div>', section, re.DOTALL)
            if epidesc_match:
                epidesc = epidesc_match.group(0)
                ep_hosts = [clean_html(h) for h in re.findall(r'(?<![人])主持[：:]([^\n<\r]+)', epidesc) if clean_html(h)]
                ep_guests = [clean_html(g) for g in re.findall(r'嘉賓[：:]([^\n<\r]+)', epidesc) if clean_html(g)]
            programme_hosts = [clean_html(h) for h in re.findall(r'主持人[：:]([^\n<\r]+)', section) if clean_html(h)]

        check_people = (ep_hosts + ep_guests) if ep_hosts else programme_hosts
        matched = [h for h in ALLOWED_HOSTS if any(h in p for p in check_people)]
        return len(matched) > 0, matched

    except Exception as e:
        logger.error(f'檢查主持人失敗 (ep_id={ep_id}): {e}')
        raise


def get_audio_url(ep_id, programme=None):
    """獲取集數的音頻 URL"""
    url = f'{BASE_URL}/radio/getEpisode'
    params = {'c': CHANNEL, 'p': programme or PROGRAMMES[0], 'e': ep_id}
    resp = requests.get(url, params=params, headers=HEADERS, timeout=30)
    urls = re.findall(r'https://rthkaod2022[^"\']+master\.m3u8[^"\']*', resp.text)
    # 優先選冇 start= 的 URL（完整集數）
    for u in urls:
        if 'start=' not in u:
            return u
    return urls[0] if urls else None


# ── 下載 MP3 ──────────────────────────────────────────
def download_mp3(ep_id, audio_url, title):
    """下載 MP3：yt-dlp 下載 TS → apt ffmpeg (/usr/bin/ffmpeg) 轉 mp3，返回路徑或 None"""
    os.makedirs(MP3_DIR, exist_ok=True)
    mp3_path = f'{MP3_DIR}/{ep_id}_0.mp3'
    ts_path = f'{MP3_DIR}/{ep_id}_raw.mp4'
    try:
        import imageio_ffmpeg
        FFMPEG = os.environ.get('FFMPEG_BIN') or imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        FFMPEG = os.environ.get('FFMPEG_BIN', 'ffmpeg')

    # Step 1: yt-dlp 下載 TS（--fixup never 跳過 ffmpeg post-processing）
    try:
        r = subprocess.run([sys.executable, '-m', 'yt_dlp', '--no-playlist', '--abort-on-unavailable-fragments', '--fixup', 'never',
                            '-o', ts_path, audio_url],
                           timeout=600, capture_output=True)
        if r.returncode or not os.path.exists(ts_path) or os.path.getsize(ts_path) < 1024*1024:
            logger.error(f'  ❌ yt-dlp 失敗')
            return None
        logger.info(f'  yt-dlp 下載完成: {os.path.getsize(ts_path)//1024//1024}MB')
    except Exception as e:
        logger.error(f'  ❌ yt-dlp 錯誤: {e}')
        return None

    # Step 2: apt ffmpeg 轉 mp3（-f mpegts 讀取 TS 格式）
    try:
        r2 = subprocess.run([FFMPEG, '-y', '-f', 'mpegts', '-i', ts_path,
                             '-acodec', 'libmp3lame', '-b:a', '128k', mp3_path],
                            timeout=600, capture_output=True)
        if os.path.exists(ts_path):
            os.remove(ts_path)
        if r2.returncode == 0 and os.path.exists(mp3_path) and os.path.getsize(mp3_path) > 100000:
            size_mb = os.path.getsize(mp3_path) / 1024 / 1024
            logger.info(f'  ✅ 下載完成: {size_mb:.1f}MB')
            return mp3_path
        else:
            logger.error(f'  ❌ ffmpeg 轉換失敗: {r2.returncode}')
            return None
    except Exception as e:
        logger.error(f'  ❌ ffmpeg 錯誤: {e}')
        if os.path.exists(ts_path):
            os.remove(ts_path)
        return None
