import sys, tempfile, types, unittest
from pathlib import Path

# engine imports faster-whisper at module level; stub it so the pure
# subtitle-formatting tests run without the model library installed.
if 'faster_whisper' not in sys.modules:
    try:
        import faster_whisper  # noqa: F401
    except ModuleNotFoundError:
        _fw = types.ModuleType('faster_whisper')
        _fw.WhisperModel = object
        sys.modules['faster_whisper'] = _fw

from engine import ass_file, stamp

SEGS = [dict(start=10.0, end=14.0, text='Hola mundo increíble',
             words=[dict(start=10.0, end=10.5, text='Hola'),
                    dict(start=10.5, end=11.0, text='mundo'),
                    dict(start=11.0, end=11.5, text='increíble')])]
CLIP = dict(start=10.0, end=14.0)


class EngineTests(unittest.TestCase):
    def test_stamp_formats_hours_minutes_seconds(self):
        self.assertEqual(stamp(3661.234), '1:01:01.23')
        self.assertEqual(stamp(0), '0:00:00.00')
        self.assertEqual(stamp(-5), '0:00:00.00')

    def test_ass_file_writes_header_and_dialogue(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'captions.ass'
            ass_file(SEGS, CLIP, path, 720, 1280)
            text = path.read_text(encoding='utf-8-sig')
            self.assertIn('PlayResX: 720', text)
            self.assertIn('PlayResY: 1280', text)
            # Default style is word-by-word ('Palabra activa'), so each
            # word is its own Dialogue line, and the safe-zone margin
            # keeps subtitles above the bottom UI overlay.
            for word in ('Hola', 'mundo', 'increíble'):
                self.assertIn(word, text)
            self.assertIn('Dialogue:', text)
            self.assertIn(',400,1', text)

    def test_ass_file_word_active_style_emits_one_line_per_word(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'captions.ass'
            ass_file(SEGS, CLIP, path, 720, 1280, style='Palabra activa')
            lines = [l for l in path.read_text(encoding='utf-8-sig').splitlines()
                     if l.startswith('Dialogue:')]
            self.assertEqual(len(lines), 3)
            self.assertIn('increíble', lines[-1])

    def test_ass_file_empty_segments_writes_header_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'captions.ass'
            ass_file([], CLIP, path, 720, 1280)
            text = path.read_text(encoding='utf-8-sig')
            self.assertIn('[Script Info]', text)
            self.assertNotIn('Dialogue:', text)


if __name__ == '__main__':
    unittest.main()
