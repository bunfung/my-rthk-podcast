import datetime,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import xml.etree.ElementTree as ET
tmp=tempfile.TemporaryDirectory()
home=Path(tmp.name);root=home/'audio-volume';root.mkdir()
app=home/'Library/Application Support/HKRadioPodcast';app.mkdir(parents=True)
(app/'config.json').write_text(json.dumps(dict(folder=str(root),mount=str(home),url='https://example.test',chat='0')))
with patch.dict(os.environ,HOME=str(home)):import host
import source
class LibraryTests(unittest.TestCase):
 def setUp(self):
    self.guard=patch.object(host.os.path,'ismount',return_value=True);self.guard.start();self.addCleanup(self.guard.stop)
    for p in root.iterdir():p.unlink()
    for name in ['notifications.json','retry.json']:
        (app/name).unlink(missing_ok=True)
    self.t=ET.ElementTree(ET.fromstring('<rss><channel><link/><lastBuildDate/><atom:link xmlns:atom="http://www.w3.org/2005/Atom"/></channel></rss>'))
    (root/'1_0.mp3').write_bytes(b'abc');host.add(self.t.find('channel'),'1','one','01/12/2026');host.publish(self.t)
 def test_existing_and_changed_size(self):
    before=host.FEED.read_bytes();(root/'1_0.mp3').write_bytes(b'ab')
    with self.assertRaises(RuntimeError):host.publish(self.t)
    self.assertEqual(before,host.FEED.read_bytes())
 def test_missing_disk(self):
    with patch.object(host.os.path,'ismount',return_value=False),self.assertRaises(RuntimeError):host.run()
 def test_new_episode_then_repeat(self):
    day=datetime.datetime.now(host.HK).strftime('%d/%m/%Y')
    def download(id,url,title):
        p=Path(source.MP3_DIR)/(id+'_0.mp3');p.write_bytes(b'test-audio');return str(p)
    with patch.object(source,'get_available_months',return_value=[datetime.datetime.now(host.HK).strftime('%Y%m')]),patch.object(source,'get_episodes_by_month',return_value=[dict(id='2',date=day,title='new')]),patch.object(source,'check_host_qualification',return_value=(True,[])),patch.object(source,'get_audio_url',return_value='fixture'),patch.object(source,'download_mp3',side_effect=download) as dl:
        self.assertIn('新增 1 集',host.run());self.assertIn('新增 0 集',host.run());self.assertEqual(dl.call_count,1)
    items=host.feedread().findall('.//item')
    self.assertEqual(len(items),2);self.assertEqual(items[0].find('enclosure').get('url'),'https://example.test/audio/2_0.mp3')
 def test_notification_retry_without_rerunning_update(self):
    with patch.object(host.sys,'argv',['job','update']),patch.object(host,'run',return_value='successful') as run,patch.object(host,'notify',side_effect=RuntimeError('offline')),self.assertRaises(RuntimeError):host.job()
    with patch.object(host.sys,'argv',['job','retry']),patch.object(host,'run',side_effect=AssertionError('must not update again')),patch.object(host,'notify',return_value=1):host.job()
    self.assertFalse((app/'notifications.json').exists())
if __name__=='__main__':unittest.main()
