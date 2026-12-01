"""Content-based titles and hashtags (moment.py)."""
import unittest

from moment import describe_moment

TEXT = ("El equipo remontó el partido en el último minuto con un gol increíble. "
        "La afición celebró la victoria histórica en el estadio lleno. "
        "El entrenador explicó la estrategia secreta del segundo tiempo.")


def pick(text='', metrics=None, start=0, end=60):
    return dict(text=text, start=float(start), end=float(end),
                metrics=metrics or {}, score=80)


class MomentTests(unittest.TestCase):
    def test_transcript_moment_titles_from_what_is_said(self):
        c = describe_moment(pick(TEXT, {'Movimiento': 10, 'Sonido': 60,
                                        'Densidad de voz': 80, 'Picos de audio': 0}),
                            None, live=True)
        self.assertEqual(c['moment_event'], 'Conversación')
        self.assertEqual(c['title_source'], 'transcription')
        # The title must be a sentence actually said in the clip.
        self.assertTrue(any(s.split('.')[0] in c['title'] for s in TEXT.split('.') if s.strip()))
        self.assertTrue(c['hashtags'])
        # Transcript keywords come from the chosen sentence; the event
        # tag (#Conversación) describes the kind of moment, not a word.
        content_tags = [t for t in c['hashtags'].split()
                        if t not in ('#Conversación', '#EnVivo')]
        self.assertTrue(content_tags)
        for tag in content_tags:
            self.assertIn(tag.lstrip('#').lower(), c['title'].lower().replace('…', ''))
        self.assertIn('#Conversación', c['hashtags'])

    def test_reaction_without_words(self):
        c = describe_moment(pick('', {'Movimiento': 10, 'Sonido': 90,
                                      'Densidad de voz': 10, 'Picos de audio': 5}),
                            None, live=True)
        self.assertEqual(c['moment_event'], 'Reacción')
        self.assertEqual(c['title_source'], 'event')
        self.assertIn('reacci', c['title'].lower() + c['classification'].lower())
        self.assertIn('#Reacción', c['hashtags'])

    def test_music_without_words(self):
        c = describe_moment(pick('', {'Movimiento': 70, 'Sonido': 80,
                                      'Densidad de voz': 10, 'Picos de audio': 0}),
                            None, live=True)
        self.assertEqual(c['moment_event'], 'Música')
        self.assertIn('sica', c['title'])
        self.assertIn('#Música', c['hashtags'])

    def test_action_without_words(self):
        c = describe_moment(pick('', {'Movimiento': 80, 'Sonido': 20,
                                      'Densidad de voz': 0, 'Picos de audio': 0}),
                            None, live=True)
        self.assertEqual(c['moment_event'], 'Acción')
        self.assertIn('acci', c['title'].lower())

    def test_quiet_moment_without_words(self):
        c = describe_moment(pick('', {'Movimiento': 5, 'Sonido': 10,
                                      'Densidad de voz': 0, 'Picos de audio': 0}),
                            None, live=True)
        self.assertEqual(c['moment_event'], 'Escena')
        self.assertTrue(c['title'])
        self.assertTrue(c['hashtags'])

    def test_reaction_from_signals_not_just_metrics(self):
        signals = ([5] * 180, [20, 90] * 90, 1)
        c = describe_moment(pick('', {}, start=0, end=60), signals, live=True)
        self.assertEqual(c['moment_event'], 'Reacción')

    def test_duplicate_event_titles_stay_unique(self):
        used = set()
        first = describe_moment(pick('', {'Movimiento': 10, 'Sonido': 90,
                                          'Densidad de voz': 10, 'Picos de audio': 5},
                                      start=0, end=60), None, used=used, rank=1)
        second = describe_moment(pick('', {'Movimiento': 10, 'Sonido': 90,
                                           'Densidad de voz': 10, 'Picos de audio': 5},
                                       start=120, end=180), None, used=used, rank=1)
        self.assertNotEqual(first['title'], second['title'])
        self.assertIn('02:00', second['title'])

    def test_published_video_says_video_not_live(self):
        c = describe_moment(pick('', {'Movimiento': 80, 'Sonido': 20,
                                      'Densidad de voz': 0, 'Picos de audio': 0}),
                            None, live=False)
        self.assertIn('video', c['title'])
        self.assertNotIn('directo', c['title'])
        self.assertNotIn('#EnVivo', c['hashtags'])


if __name__ == '__main__':
    unittest.main()
