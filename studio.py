import json
from pathlib import Path
from engine import OUT, run
from editorial_history import overlay

def library():
    result=[]
    for p in sorted(OUT.glob('*/metadata.json'),key=lambda p:p.stat().st_mtime,reverse=True):
        try:
            for i,c in enumerate(json.loads(p.read_text(encoding='utf-8'))):
                f=p.parent/c['file']
                if f.is_file(): result.append((f,overlay(f,c),str(p.parent.name)+'-'+str(i)))
        except (OSError,ValueError,KeyError): continue
    return result

def _remove_clip(f):
    """Delete a clip and its thumbnail. True when the clip is gone."""
    ok = True
    for target in (f, f.with_suffix('.jpg')):
        try:
            target.unlink(missing_ok=True)
        except OSError:
            ok = False
    return ok and not f.exists()


def expire_clips(now=None):
    """Remove generated MP4 files and their thumbnails after 24 hours.

    Returns (deleted, failed): how many clips were removed and how
    many could not be removed (e.g. locked by another program on
    Windows — those are retried on the next run, never silently
    forgotten). Also sweeps orphan MP4s with no metadata entry and
    removes the leftover metadata/sidecars of emptied job folders.
    """
    import time
    now = time.time() if now is None else now
    deleted, failed = 0, 0
    known = set()
    for meta in OUT.glob('*/metadata.json'):
        try:
            if meta.parent.is_symlink():
                continue
            rows = json.loads(meta.read_text(encoding='utf-8'))
        except (OSError, ValueError, TypeError, KeyError):
            continue
        files = {}
        for row in rows:
            try:
                name = row.get('file', '')
                if not name or Path(name).name != name or not name.lower().endswith('.mp4'):
                    continue
                f = meta.parent / name
                if f.is_symlink() or not f.is_file():
                    continue
                # A row with an unreadable date is skipped here and
                # falls through to the orphan sweep below, which ages
                # it by file date instead of protecting it forever.
                created = float(row.get('created_at', f.stat().st_mtime))
                known.add(f.resolve())
                files[f] = max(files.get(f, 0), created)
            except (OSError, ValueError, TypeError, KeyError):
                continue
        for f, created in files.items():
            if now - created >= 86400:
                if _remove_clip(f):
                    deleted += 1
                else:
                    failed += 1
        # Remove leftovers of an emptied job folder.
        try:
            remaining = [p for p in meta.parent.iterdir()
                         if p.suffix.lower() == '.mp4' and p.is_file()]
            if not remaining:
                for leftover in meta.parent.glob('*.json'):
                    try:
                        leftover.unlink(missing_ok=True)
                    except OSError:
                        pass
                try:
                    meta.parent.rmdir()
                except OSError:
                    pass
        except OSError:
            pass
    # Orphans: MP4s with no metadata entry at all (crashed export,
    # manual copy). Their file date is the only age available.
    for f in list(OUT.glob('*.mp4')) + list(OUT.glob('*/*.mp4')):
        try:
            if f.is_symlink() or not f.is_file() or f.resolve() in known:
                continue
            if now - f.stat().st_mtime >= 86400:
                if _remove_clip(f):
                    deleted += 1
                else:
                    failed += 1
        except OSError:
            continue
    return deleted, failed


def moment_key(f, m):
    return (f.parent.name, m.get('start'), m.get('end'))

def notification_state(rows, previous=None, unread=()):
    groups={}
    for f,m,k in rows:
        groups.setdefault(moment_key(f,m), []).append((f,m,k))
    current=set(groups)
    new=set() if previous is None else current-set(previous)
    pending=(set(unread)|new)&current
    return groups,current,new,pending

def moment_time(group):
    return min(float(m.get('created_at',f.stat().st_mtime)) for f,m,_ in group)

def best_frame_time(f, start=None, end=None, sample_fps=2):
    """Time of the most thumbnail-worthy frame, or None.

    Samples the clip (or the [start, end) range of it, times returned
    in the file's own clock) at low resolution and scores each frame
    by detail (pixel spread), exposure (not too dark, not blown out)
    and motion against the previous frame. Black leader, white
    flashes and static frames score ~0, so the pick lands on a
    frame with actual content. Pure visual signals, no new models.
    """
    import numpy as np
    import subprocess
    try:
        dur = float(run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                         '-of', 'default=noprint_wrappers=1:nokey=1', str(f)]).strip())
    except Exception:
        return None
    if dur <= 0:
        return None
    offset = float(start or 0)
    args = ['ffmpeg', '-v', 'error', '-threads', '1']
    if start is not None:
        args += ['-ss', str(start)]
    args += ['-i', str(f)]
    if end is not None:
        args += ['-t', str(float(end) - offset)]
    args += ['-an', '-vf', f'fps={sample_fps},scale=96:54,format=gray',
             '-f', 'rawvideo', '-pix_fmt', 'gray', 'pipe:1']
    best_t, best_score, prev = None, -1.0, None
    try:
        with subprocess.Popen(args, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as p:
            idx = 0
            while True:
                raw = p.stdout.read(96 * 54)
                if len(raw) != 96 * 54:
                    break
                frame = np.frombuffer(raw, dtype=np.uint8).astype(np.float32)
                mean = float(frame.mean())
                detail = float(frame.std())
                motion = float(np.mean(np.abs(frame - prev))) if prev is not None else 0.0
                prev = frame
                if mean < 12 or mean > 245:
                    score = 0.0
                else:
                    if mean < 40:
                        exposure = (mean - 12) / 28
                    elif mean > 200:
                        exposure = (245 - mean) / 45
                    else:
                        exposure = 1.0
                    score = detail * exposure + 0.3 * min(motion, 50)
                if score > best_score:
                    best_score, best_t = score, offset + idx / sample_fps
                idx += 1
    except Exception:
        return None
    return best_t


def thumbnail(f):
    target = f.with_suffix('.jpg')
    if not target.exists():
        try:
            t = best_frame_time(f)
            ss = str(t) if t is not None else '1'
            run(['ffmpeg', '-v', 'error', '-y', '-ss', ss, '-i', f, '-frames:v', '1', '-vf', 'scale=320:320:force_original_aspect_ratio=decrease,pad=320:320:(ow-iw)/2:(oh-ih)/2', target])
        except Exception:
            return None
    return target if target.is_file() else None
