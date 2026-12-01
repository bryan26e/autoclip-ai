"""Published-video selection only. No changes to the live capture pipeline."""
import math
import numpy as np


def published_config(base, count, duration, fast):
    count, duration = int(count), int(duration)
    if not 1 <= count <= 30 or not 15 <= duration <= 180:
        raise ValueError('Selecciona entre 1 y 30 clips de 15 a 180 segundos.')
    return dict(base, published=True, limit=count, lo=duration, hi=duration,
                live_fast=bool(fast))


def choose_windows(signals, total, count, duration):
    """Rank fixed-length windows across the whole video and take the best.

    Previously one window was forced per equal partition, so a quiet
    stretch still produced a clip while a second great moment in a busy
    stretch was dropped. Now every candidate window competes globally
    and the winners are the highest-activity ones that do not overlap.
    No minimum activity score; return at most the number that fits.
    """
    v, a, fps = signals
    count = min(int(count), int(math.floor((total+1e-6)/duration)))
    if count <= 0: return []
    step = max(1, int(duration)//5)
    candidates = []
    for start in range(0, int(total - duration) + 1, step):
        end = start + duration
        vs = v[max(0, int(start*fps)):max(0, int(end*fps))]
        aa = a[max(0, int(start)):max(0, int(end))]
        motion = float(np.percentile(vs, 75)) if len(vs) else 0
        sound = float(np.percentile(aa, 75)) if len(aa) else 0
        sustained = float(np.mean(np.asarray(vs) > 20) * 100) if len(vs) else 0
        activity = .25*motion + .30*sound + .15*sustained + .20*(float(np.mean(aa)) if len(aa) else 0) + .10*(float(np.mean(vs)) if len(vs) else 0)
        candidates.append((activity, dict(start=float(start), end=float(end), score=round(activity), text='', category='Momento', title='Momento del video', hashtags='', description='', metrics={'Movimiento': round(motion), 'Sonido': round(sound), 'Actividad sostenida': round(sustained)}, visual=True)))
    result = []
    for _, candidate in sorted(candidates, key=lambda x: (-x[0], x[1]['start'])):
        if all(candidate['end'] <= x['start'] or candidate['start'] >= x['end'] for x in result):
            result.append(candidate)
            if len(result) >= count:
                break
    return sorted(result, key=lambda c: c['start'])
