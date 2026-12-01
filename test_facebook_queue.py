"""Facebook queue: best clip at 21:00, 90-minute slots, overflow pending."""
import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from facebook_queue import AST, build_queue, save_manifest

DAY = datetime(2026, 12, 1, 8, 0, tzinfo=AST)


def _row(tmp, name, score, event='Escena', created=None, status='ready',
         title='Título', tags='#a #b'):
    f = Path(tmp) / name
    f.write_bytes(b'x')
    return {'file': str(f), 'title': title, 'description': 'Desc',
            'hashtags': tags, 'editorial_status': status, 'score': score,
            'created_at': (created or DAY).timestamp(), 'moment_event': event}


class QueueTests(unittest.TestCase):
    def test_best_clip_at_2100_rest_fill_morning_slots(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [_row(tmp, 'a.mp4', 90), _row(tmp, 'b.mp4', 70), _row(tmp, 'c.mp4', 50)]
            m = build_queue(rows, now=DAY)
            self.assertEqual(m['page'], 'Facebook')
            self.assertEqual(m['day'], '2026-12-01')
            self.assertEqual(len(m['items']), 3)
            self.assertEqual(m['pending'], [])
            by_time = m['items']
            self.assertEqual(by_time[0]['scheduled_local'][11:16], '09:00')
            self.assertEqual(by_time[0]['score'], 70)
            self.assertFalse(by_time[0]['best'])
            self.assertEqual(by_time[1]['scheduled_local'][11:16], '10:30')
            self.assertEqual(by_time[1]['score'], 50)
            self.assertEqual(by_time[2]['scheduled_local'][11:16], '21:00')
            self.assertEqual(by_time[2]['score'], 90)
            self.assertTrue(by_time[2]['best'])
            self.assertEqual(by_time[2]['scheduled_unix'],
                             int(datetime(2026, 12, 1, 21, 0, tzinfo=AST).timestamp()))

    def test_question_matches_event_and_post_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [_row(tmp, 'a.mp4', 90, event='Música')]
            m = build_queue(rows, now=DAY)
            item = m['items'][0]
            self.assertEqual(item['question'], 'Would you add this song to your playlist?')
            self.assertIn('Desc', item['post_text'])
            self.assertIn(item['question'], item['post_text'])
            self.assertIn('#a #b', item['post_text'])

    def test_only_today_ready_clips_with_files_are_queued(self):
        with tempfile.TemporaryDirectory() as tmp:
            yesterday = datetime(2026, 11, 30, 8, 0, tzinfo=AST)
            rows = [
                _row(tmp, 'hoy.mp4', 90),
                _row(tmp, 'ayer.mp4', 99, created=yesterday),
                _row(tmp, 'sin-titulo.mp4', 95, title=''),
                _row(tmp, 'sin-tags.mp4', 94, tags=''),
                _row(tmp, 'pendiente.mp4', 93, status='needs_audio'),
                {'file': str(Path(tmp) / 'no-existe.mp4'), 'title': 'X',
                 'description': '', 'hashtags': '#a', 'editorial_status': 'ready',
                 'score': 92, 'created_at': DAY.timestamp(), 'moment_event': 'Escena'},
            ]
            m = build_queue(rows, now=DAY)
            self.assertEqual([i['filename'] for i in m['items']], ['hoy.mp4'])
            self.assertEqual(m['pending'], [])

    def test_overflow_goes_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [_row(tmp, f'c{i}.mp4', 100 - i) for i in range(10)]
            m = build_queue(rows, now=DAY)
            self.assertEqual(len(m['items']), 9)
            self.assertEqual(len(m['pending']), 1)
            self.assertEqual(m['pending'][0]['score'], 91)
            self.assertIsNone(m['pending'][0]['scheduled_unix'])

    def test_past_slots_are_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [_row(tmp, 'a.mp4', 90), _row(tmp, 'b.mp4', 70)]
            late = datetime(2026, 12, 1, 20, 30, tzinfo=AST)
            m = build_queue(rows, now=late)
            self.assertEqual(len(m['items']), 1)
            self.assertEqual(m['items'][0]['scheduled_local'][11:16], '21:00')
            self.assertTrue(m['items'][0]['best'])
            self.assertEqual(len(m['pending']), 1)
            night = datetime(2026, 12, 1, 21, 30, tzinfo=AST)
            m2 = build_queue(rows, now=night)
            self.assertEqual(m2['items'], [])
            self.assertEqual(len(m2['pending']), 2)

    def test_save_manifest_round_trips(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [_row(tmp, 'a.mp4', 90)]
            m = build_queue(rows, now=DAY)
            path = save_manifest(m, tmp)
            self.assertEqual(path.name, 'facebook-queue-2026-12-01.json')
            back = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(back['items'][0]['filename'], 'a.mp4')
            self.assertEqual(back['items'][0]['scheduled_local'][11:16], '21:00')


if __name__ == '__main__':
    unittest.main()
