import tempfile, unittest
from pathlib import Path
from preferences import DEFAULTS, capture_config, read_preferences, save_preferences

class PreferencesTests(unittest.TestCase):
    def test_snapshots_and_persistence(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'preferences.json'
            base=dict(DEFAULTS,url='original',minutes=3,interval_origin='manual')
            before=capture_config(base,p)
            save_preferences(p,dict(DEFAULTS,subs=False,lo=30,hi=60,livemin=5,profiles=['TikTok'],subtitle_language='es'))
            after=capture_config(base,p)
            self.assertTrue(before['subs']); self.assertEqual(before['minutes'],3)
            self.assertFalse(after['subs']); self.assertEqual(after['minutes'],5)
            self.assertEqual(after['lo'],30); self.assertEqual(after['url'],'original')
            self.assertEqual(read_preferences(p)['profiles'],['TikTok'])
            save_preferences(p,dict(read_preferences(p),profiles=[],discover_minutes=7))
            self.assertEqual(capture_config(dict(base,interval_origin='favorite'),p)['minutes'],7)
            self.assertEqual(capture_config(base,p)['profiles'],base['profiles'])
    def test_invalid_file(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'preferences.json'; p.write_text('{')
            self.assertEqual(read_preferences(p),DEFAULTS)
if __name__=='__main__': unittest.main()
