import unittest
from editorial import VERSION, editorial, sentences, terms

TEXT = ("El equipo remontó el partido en el último minuto con un gol increíble. "
        "La afición celebró la victoria histórica en el estadio lleno. "
        "El entrenador explicó la estrategia secreta del segundo tiempo.")


class EditorialTests(unittest.TestCase):
    def test_picks_central_sentence_and_hashtags_from_it(self):
        c = editorial({'text': TEXT})
        self.assertEqual(c['editorial_status'], 'ready')
        self.assertEqual(c['editorial_version'], VERSION)
        self.assertTrue(c['title'])
        self.assertTrue(c['hashtags'])
        # Hashtags must come from the chosen title, not from unrelated words.
        for tag in c['hashtags'].split():
            self.assertIn(tag.lstrip('#').lower(), c['title'].lower().replace('…', ''))

    def test_empty_text_needs_audio(self):
        c = editorial({'text': ''})
        self.assertEqual(c['editorial_status'], 'needs_audio')
        self.assertEqual(c['title'], 'Título pendiente de análisis de voz')

    def test_too_short_text_needs_audio(self):
        c = editorial({'text': 'Hola, ¿qué tal?'})
        self.assertEqual(c['editorial_status'], 'needs_audio')

    def test_used_titles_are_not_repeated_when_alternative_exists(self):
        first = editorial({'text': TEXT})
        used = {first['title']}
        second = editorial({'text': TEXT}, used=used)
        self.assertEqual(second['editorial_status'], 'ready')
        self.assertNotEqual(second['title'], first['title'])

    def test_sentences_split_on_punctuation(self):
        self.assertEqual(len(sentences('Primera frase. Segunda frase! Tercera?')), 3)

    def test_terms_drop_stopwords(self):
        words = [w for _, w in terms('el equipo y la afición del partido')]
        self.assertNotIn('el', [w.lower() for w in words])
        self.assertIn('equipo', [w.lower() for w in words])


if __name__ == '__main__':
    unittest.main()
