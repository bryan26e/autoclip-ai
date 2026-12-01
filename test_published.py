import tempfile, unittest
from pathlib import Path
from preferences import DEFAULTS, read_preferences, save_preferences, capture_config
from published import choose_windows, published_config

class PublishedTests(unittest.TestCase):
    def test_count_duration_and_nonoverlap(self):
        for total,count,duration in [(180,3,60),(195.7,3,60),(60,10,15),(14,3,15),(361,5,30)]:
            clips=choose_windows(([20]*int(total),[40]*int(total),1),total,count,duration)
            self.assertEqual(len(clips),min(count,int(total//duration)))
            for i,c in enumerate(clips):
                self.assertAlmostEqual(c['end']-c['start'],duration)
                self.assertLessEqual(c['end'],total+1e-6)
                if i: self.assertGreaterEqual(c['start']+1e-6,clips[i-1]['end'])
    def test_preferences_isolated(self):
        base=dict(DEFAULTS,limit=5,minutes=3)
        config=published_config(base,8,45,True)
        self.assertEqual((config['limit'],config['lo'],config['hi']),(8,45,45))
        self.assertEqual(base['lo'],60)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'preferences.json'
            save_preferences(p,dict(DEFAULTS,published_count=8,published_duration=45,published_fast=False))
            self.assertEqual(read_preferences(p)['published_count'],8)
            live=capture_config(dict(lo=60,hi=120,profiles=['TikTok'],limit=5),p)
            self.assertNotIn('published_count',live)
            self.assertEqual((live['lo'],live['hi'],live['limit']),(60,120,5))
    def test_activity_preference(self):
        clip=choose_windows(([0]*60,[0]*30+[90]*30,1),60,1,15)[0]
        self.assertGreaterEqual(clip['start'],30)
    def test_global_ranking_takes_both_active_windows(self):
        # Both best moments are in the first half; the old partition
        # logic would have forced one pick from the quiet second half.
        clips=choose_windows(([0]*60,[90]*30+[0]*30,1),60,2,15)
        self.assertEqual(len(clips),2)
        self.assertTrue(all(c['start']<30 for c in clips))
        self.assertEqual([c['start'] for c in clips],sorted(c['start'] for c in clips))
if __name__=='__main__': unittest.main()
