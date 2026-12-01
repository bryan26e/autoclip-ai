import unittest, tempfile, subprocess, hashlib, json, shutil
from pathlib import Path
from quality import enhance

@unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'),'FFmpeg required')
class QualityTests(unittest.TestCase):
    def test_enhancement_preserves_original(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'original.mp4'
            subprocess.run(['ffmpeg','-v','error','-y','-f','lavfi','-i','testsrc2=size=180x320:rate=24','-f','lavfi','-i','sine=frequency=440','-t','1','-c:v','libx264','-threads','1','-c:a','aac',str(p)],check=True)
            before=hashlib.sha256(p.read_bytes()).digest()
            for height in (720,1080,1440):
                output=Path(tmp)/f'copy{height}.mp4'; output.write_bytes(enhance(p,height,True,True))
                data=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-of','json',str(output)]))
                video=next(s for s in data['streams'] if s['codec_type']=='video')
                self.assertEqual(video['height'],height)
                self.assertEqual(video['avg_frame_rate'],'24/1')
                self.assertTrue(any(s['codec_type']=='audio' for s in data['streams']))
            self.assertEqual(hashlib.sha256(p.read_bytes()).digest(),before)
    def test_invalid_quality(self):
        with self.assertRaises(ValueError): enhance('missing.mp4',999)
