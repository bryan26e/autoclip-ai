"""Build the day's Facebook publishing queue for the user's Facebook page.

The app prepares the queue; scheduling itself is done with the
Facebook connector from the manifest this module writes. Clips are
real recordings, not AI-generated, so no AI-content label applies.

Rules: Reels, one short question per caption, ~90 minutes between
posts, the best clip of the day in the evening slot (~21:00).
"""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

# America/Santo_Domingo is UTC-4 all year (no daylight saving).
AST = timezone(timedelta(hours=-4))
PAGE = 'Facebook'
FIRST_SLOT = (9, 0)       # first Reel of the day
GAP_MINUTES = 90          # ~90 minutes between Reels
BEST_HOUR = 21            # best clip of the day goes to the evening slot
SLOTS_PER_DAY = 8         # 09:00, 10:30, 12:00, 13:30, 15:00, 16:30, 18:00, 19:30

EVENT_QUESTIONS = {
    'Conversación': 'What do you think they are saying?',
    'Reacción': 'Have you ever reacted like this?',
    'Música': 'Would you add this song to your playlist?',
    'Acción': 'Could you do this?',
    'Escena': 'What would you do in this moment?',
}
DEFAULT_QUESTION = 'What do you think of this moment?'


def _tags(value):
    if isinstance(value, (list, tuple)):
        return [str(t) for t in value]
    return str(value or '').split()


def _slots(day):
    base = datetime(day.year, day.month, day.day, FIRST_SLOT[0], FIRST_SLOT[1], tzinfo=AST)
    return [base + timedelta(minutes=GAP_MINUTES * i) for i in range(SLOTS_PER_DAY)]


def _question(row):
    return EVENT_QUESTIONS.get(row.get('moment_event'), DEFAULT_QUESTION)


def _item(row, at, best):
    tags = _tags(row.get('hashtags'))
    question = _question(row)
    description = (row.get('description') or '').strip()
    parts = [p for p in (description, question, ' '.join(tags)) if p]
    return {'file': str(row.get('file')), 'filename': Path(str(row.get('file'))).name,
            'title': row.get('title'), 'description': description,
            'question': question, 'hashtags': tags,
            'post_text': '\n\n'.join(parts),
            'best': best, 'score': row.get('score', 0),
            'scheduled_local': at.isoformat() if at else None,
            'scheduled_unix': int(at.timestamp()) if at else None}


def build_queue(rows, day=None, now=None):
    """Build the day's queue from library rows (dicts with file, title,
    description, hashtags, editorial_status, score, created_at,
    moment_event).

    Only clips from today with a ready title and hashtags are queued;
    they expire after 24 hours anyway. Returns a manifest dict with
    'items' (scheduled, in time order) and 'pending' (ready clips
    that did not fit today). The best clip (highest score) goes to
    21:00 when that slot is still ahead, otherwise to the earliest
    free slot; the rest fill the 90-minute slots from 09:00 in score
    order. Slots already past (less than 10 minutes away, the minimum
    Facebook allows for a scheduled post) are skipped.
    """
    now = datetime.now(AST) if now is None else now
    day = now.date() if day is None else day
    ready = []
    for row in rows:
        f = row.get('file')
        if not f or not Path(str(f)).is_file():
            continue
        if row.get('editorial_status') != 'ready' or not row.get('title') or not _tags(row.get('hashtags')):
            continue
        try:
            when = datetime.fromtimestamp(float(row.get('created_at')), AST).date()
        except (TypeError, ValueError, OSError):
            continue
        if when != day:
            continue
        ready.append(row)
    ready.sort(key=lambda r: r.get('score', 0), reverse=True)
    soon = now + timedelta(minutes=10)
    best_at = datetime(day.year, day.month, day.day, BEST_HOUR, 0, tzinfo=AST)
    times = sorted(t for t in _slots(day) + [best_at] if t > soon)
    items, pending = [], []
    used = set()
    for i, row in enumerate(ready):
        if i == 0:
            at = best_at if best_at in times else (times[0] if times else None)
            best = True
        else:
            free = [t for t in times if t not in used]
            at = free[0] if free else None
            best = False
        if at is None:
            pending.append(_item(row, None, False))
        else:
            used.add(at)
            items.append(_item(row, at, best))
    items.sort(key=lambda x: x['scheduled_unix'])
    return {'page': PAGE, 'day': day.isoformat(), 'timezone': 'America/Santo_Domingo (UTC-4)',
            'generated_at': now.isoformat(), 'items': items, 'pending': pending}


def save_manifest(manifest, out_dir):
    """Write facebook-queue-<day>.json next to the clips. Returns the path."""
    path = Path(out_dir) / ('facebook-queue-' + manifest['day'] + '.json')
    path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
    return path
