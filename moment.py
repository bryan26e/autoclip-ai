"""Content-based titles and hashtags for an exported clip.

The old titles only described motion numbers ("Movimiento intenso..."),
and the transcript-based title only existed when subtitles were on.
This module classifies what actually happens in the exported window
from its own evidence — the transcript when there is speech, plus the
audio/visual signals of the window — and turns that into a title,
hashtags and a description. It never invents a specific activity:
when there are no words, the title names the observable event
(reaction, music, action) and says so.
"""
import math

import numpy as np

from editorial import clean, editorial, terms

EVENT_TAGS = {
    'Conversación': ['#Conversación'],
    'Reacción': ['#Reacción', '#Risas'],
    'Música': ['#Música', '#Baile'],
    'Acción': ['#Acción', '#Momentos'],
    'Escena': ['#Momentos'],
}
EVENT_SENTENCE = {
    'Conversación': 'Conversación durante el directo.',
    'Reacción': 'Reacción con risas, aplausos o exclamaciones.',
    'Música': 'Música y baile durante el directo.',
    'Acción': 'Acción y movimiento durante el directo.',
    'Escena': 'Un momento tranquilo del directo.',
}
# Templates for moments without usable words. Rank 0 is the highest
# scored pick of the run, so it gets the superlative.
TITLES = {
    'Reacción': ('La mayor reacción del directo', 'Risas y aplausos en el directo'),
    'Música': ('El mejor momento de música del directo', 'Música y baile en el directo'),
    'Acción': ('La acción más intensa del directo', 'Acción y movimiento en el directo'),
    'Conversación': ('Conversación en el directo', 'Conversación en el directo'),
    'Escena': ('Un momento tranquilo del directo', 'Un momento tranquilo del directo'),
}


def _features(c, signals):
    """Audio/visual features of the window, from signals or metrics."""
    metrics = c.get('metrics', {}) or {}
    if signals is not None:
        v, a, fps = signals
        start, end = int(c.get('start', 0)), int(c.get('end', 0))
        aa = list(a[start:end])
        vs = list(v[int(start * fps):int(end * fps)])
        if aa or vs:
            motion = float(np.percentile(vs, 75)) if vs else 0
            loud = float(np.percentile(aa, 75)) if aa else 0
            sustained = sum(x > 20 for x in vs) / max(1, len(vs)) * 100 if vs else 0
            speech = sum(25 <= x <= 85 for x in aa) / max(1, len(aa)) * 100 if aa else 0
            bursts = sum(1 for i in range(1, len(aa)) if aa[i] - aa[i - 1] > 25)
            return dict(motion=motion, loud=loud, sustained=sustained,
                        speech=speech, bursts=bursts,
                        mean_a=float(np.mean(aa)) if aa else 0)
    return dict(motion=float(metrics.get('Movimiento', 0)),
                loud=float(metrics.get('Sonido', 0)),
                sustained=float(metrics.get('Actividad sostenida', 0)),
                speech=float(metrics.get('Densidad de voz', 0)),
                bursts=int(metrics.get('Picos de audio', 0)),
                mean_a=float(metrics.get('Sonido', 0)))


def _classify(text, f):
    has_speech = len(terms(text)) >= 4
    if has_speech and f['bursts'] >= 3 and f['loud'] >= 70:
        return 'Reacción', has_speech
    if has_speech:
        return 'Conversación', has_speech
    if f['bursts'] >= 3 and f['loud'] >= 70:
        return 'Reacción', has_speech
    if f['mean_a'] >= 55 and f['motion'] >= 40:
        return 'Música', has_speech
    if f['motion'] >= 40:
        return 'Acción', has_speech
    return 'Escena', has_speech


def _mmss(seconds):
    seconds = int(seconds or 0)
    return f'{seconds // 60:02d}:{seconds % 60:02d}'


def describe_moment(c, signals, source='', used=None, rank=0, live=True):
    """Fill title/hashtags/description of `c` from what happens in it.

    `c` is the pick dict (transcript in `text`, metrics, start/end).
    `signals` is the scanned (visual, audio, fps) of the source, or
    None to fall back to the pick's metrics. Returns the same dict.
    """
    used = used if used is not None else set()
    text = clean(c.get('text', ''))
    f = _features(c, signals)
    event, has_speech = _classify(text, f)
    where = 'del directo' if live else 'del video'
    sentence = ''
    title_source = 'event'
    if has_speech:
        probe = dict(c)
        editorial(probe, source, used)
        if probe.get('editorial_status') == 'ready':
            sentence = probe.get('description', '')
            c.update(title=probe['title'], hashtags=probe.get('hashtags', ''),
                     description=probe.get('description', ''),
                     editorial_version=probe.get('editorial_version'),
                     editorial_status='ready')
            title_source = 'transcription'
        elif len(text) >= 4:
            # Short spoken fragments: use the words themselves, not a template.
            sentence = text[:90].rsplit(' ', 1)[0] if len(text) > 90 else text
            c.update(title=sentence[0].upper() + sentence[1:],
                     description=sentence, editorial_status='ready')
            title_source = 'transcription'
    if title_source == 'event':
        top, other = TITLES[event]
        title = (top if rank == 0 else other).replace('del directo', where)
        if title in used:
            title = f'{title} · {_mmss(c.get("start", 0))}'
        used.add(title)
        c.update(title=title, editorial_status='ready')
    # Hashtags: transcript keywords first, then the event tags.
    tags = []
    for tag in (c.get('hashtags') or '').split():
        if tag.casefold() not in {t.casefold() for t in tags}:
            tags.append(tag)
    for tag in EVENT_TAGS[event] + (['#EnVivo'] if live else []):
        if tag.casefold() not in {t.casefold() for t in tags}:
            tags.append(tag)
    c['hashtags'] = ' '.join(tags[:8])
    if title_source == 'event' or not c.get('description'):
        detail = sentence or f"Sonido {round(f['loud'])}, movimiento {round(f['motion'])}."
        c['description'] = (EVENT_SENTENCE[event].replace('del directo', where) + ' ' + detail).strip()[:200]
    evidence = (f"sonido {round(f['loud'])}, {f['bursts']} picos de audio, "
                f"movimiento {round(f['motion'])}, densidad de voz {round(f['speech'])}%")
    c.update(moment_event=event, title_source=title_source,
             classification=f'{event}: {evidence}')
    return c
