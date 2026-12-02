"""Lightweight audiovisual signals, not semantic activity recognition."""
import subprocess, math, shutil
import numpy as np
import psutil
from pathlib import Path
MODES={'Inteligente':(1,1080,2,75),'Económico':(.5,480,1,65),'Equilibrado':(1,720,2,80),'Alto rendimiento':(2,1080,4,90)}
def resources():
    return dict(cpu=psutil.cpu_percent(),ram=psutil.virtual_memory().percent,free=round(shutil.disk_usage(Path(__file__).parent).free/1024**3,1))
def scan(path,total,cfg):
    fps=MODES[cfg.get('performance','Inteligente')][0]
    if cfg.get('performance')=='Inteligente' and resources()['cpu']>75: fps=.5
    # One small grayscale frame at a time; audio in 1-second blocks.
    args=['ffmpeg','-v','error','-threads','1','-i',str(path),'-an','-vf',f'fps={fps},scale=96:54,format=gray','-f','rawvideo','-pix_fmt','gray','pipe:1']
    visual=[]; prev=None
    with subprocess.Popen(args,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as p:
        while True:
            raw=p.stdout.read(96*54)
            if len(raw)!=96*54: break
            frame=np.frombuffer(raw,dtype=np.uint8).astype(np.int16)
            diff=float(np.mean(np.abs(frame-prev))) if prev is not None else 0
            # Suppress abrupt camera cuts as isolated evidence.
            visual.append(min(100,diff*10) if diff<45 else 15); prev=frame
    audio=[]
    with subprocess.Popen(['ffmpeg','-v','error','-i',str(path),'-vn','-ac','1','-ar','8000','-f','s16le','pipe:1'],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as p:
        while True:
            raw=p.stdout.read(16000)
            if len(raw)<2: break
            a=np.frombuffer(raw[:len(raw)//2*2],dtype='<i2').astype(np.float32)/32768
            rms=float(np.sqrt(np.mean(a*a))); audio.append(max(0,min(100,(20*math.log10(max(rms,1e-6))+55)*2)))
    return visual,audio,fps

def peak_start(pick, signals, lead=0.5, min_len=15):
    """Move a pick's start to its highest-energy second.

    The first 1-3 seconds decide whether someone keeps watching, so
    the clip starts at the peak of audio + motion (minus a short
    lead-in so it does not start mid-action). Returns the new start;
    unchanged when the peak is already at the start or the remaining
    clip would be shorter than `min_len` seconds.
    """
    v, a, fps = signals
    start, end = float(pick['start']), float(pick['end'])
    best_s, best_score = None, -1.0
    for s in range(int(start), int(math.ceil(end))):
        vs = v[int(s * fps):int((s + 1) * fps)]
        motion = max(vs) if vs else 0
        audio = a[s] if 0 <= s < len(a) else 0
        if audio + motion > best_score:
            best_score, best_s = audio + motion, s
    if best_s is None:
        return start
    ns = max(start, best_s - lead)
    return ns if end - ns >= min_len else start


def trim_silence(pick, signals, pad=0.5, min_len=15):
    """Cut leading/trailing dead air from a pick.

    A second counts as active when its audio reaches conversation
    level (>=25, the speech band used by events()) or its motion
    reaches the sustained threshold (>=20). The cut keeps `pad`
    seconds of context on each side so it never starts mid-word.
    Returns (start, end); unchanged when the whole window is dead
    (nothing to anchor on) or the trimmed clip would be shorter
    than `min_len` seconds.
    """
    v, a, fps = signals
    start, end = float(pick['start']), float(pick['end'])

    def active(s):
        if 0 <= s < len(a) and a[s] >= 25:
            return True
        vs = v[int(s * fps):int((s + 1) * fps)]
        return bool(vs) and max(vs) >= 20

    live = [s for s in range(int(start), int(math.ceil(end))) if active(s)]
    if not live:
        return start, end
    ns = max(start, live[0] - pad)
    ne = min(end, live[-1] + 1 + pad)
    if ne - ns < min_len:
        return start, end
    return ns, ne


def complete_idea(pick, segs, signals, total, max_extra=15, max_back=10,
                  max_len=60, gap=1.0, pad=0.3):
    """Snap a pick's edges to the boundaries of the idea it contains.

    A pick cut at a fixed second can start mid-sentence or end while
    someone is still talking, the music is still playing, or the action
    is still happening. This moves the edges to the nearest natural
    break instead:

    - Speech (Whisper segments in absolute file seconds): the end moves
      to the end of the phrase it cuts through, then keeps going while
      the next phrase starts within `gap` seconds — one idea flowing
      across a short pause. The start moves back to the beginning of
      the phrase it cuts through, when that is at most `max_back`
      seconds away.
    - What is seen or done (the scanned signals): when the words end
      but the moment has not, the end follows visible action or a
      sudden sound (laughter, applause, an exclamation) — a constant
      music bed does not count. With no speech at all, the signals
      are the only context: the edges follow the activity itself,
      stopping at a lull.

    The edges only ever move outward — the start back to a phrase
    beginning, the end forward to a phrase or action end — so there
    is no minimum-length guard: the clip never shrinks.
    """
    start, end = float(pick['start']), float(pick['end'])
    ns, ne = start, end
    segs = sorted((s for s in (segs or []) if s.get('end', 0) > s.get('start', 0)),
                  key=lambda s: s['start'])
    if segs:
        # Start: back to the beginning of the phrase we cut into.
        for s in segs:
            if s['start'] <= start < s['end']:
                if start - s['start'] <= max_back:
                    ns = max(0.0, s['start'] - pad)
                break
        # End: finish the phrase, then follow it across short pauses.
        idx = None
        for i, s in enumerate(segs):
            if s['start'] <= end:
                idx = i
            else:
                break
        cur = end
        if idx is not None and segs[idx]['end'] > end:
            cur = min(segs[idx]['end'], start + max_len, end + max_extra)
            idx += 1
        elif idx is not None:
            idx += 1
        else:
            idx = 0
        while idx < len(segs):
            s = segs[idx]
            if s['start'] - cur > gap:
                break
            if s['end'] - start > max_len or s['end'] - end > max_extra:
                break
            cur = s['end']
            idx += 1
        if cur > end:
            ne = min(float(total), cur + pad, ns + max_len)
    if signals is not None:
        v, a, fps = signals

        def active(s):
            if 0 <= s < len(a) and a[s] >= 25:
                return True
            vs = v[int(s * fps):int((s + 1) * fps)]
            return bool(vs) and max(vs) >= 20

        def intense(s):
            # Visible action, or a sudden sound: a constant music bed
            # does not count as the moment still happening.
            vs = v[int(s * fps):int((s + 1) * fps)]
            if vs and max(vs) >= 40:
                return True
            return s >= 1 and 0 <= s < len(a) and a[s] - a[s - 1] > 25

        def extend(pred, frm):
            # Follow `pred` forward from `frm`, bridging a single
            # quiet second, within the extra/length budgets.
            s = int(math.floor(frm))
            last, quiet = None, 0
            while s < total and s - end < max_extra and s + 1 - ns <= max_len:
                if pred(s):
                    last, quiet = s, 0
                else:
                    quiet += 1
                    if quiet > 1:
                        break
                s += 1
            return last

        if segs:
            # The words ended but the moment may not have: follow
            # visible action or sudden sound, not a constant bed.
            last = extend(intense, ne)
            if last is not None:
                ne = min(float(total), last + 1 + pad, ns + max_len)
            # Pull the start back over live seconds only when no
            # phrase anchored it.
            if ns == start:
                s = int(math.floor(ns)) - 1
                first = None
                while s >= 0 and start - s <= max_back and active(s):
                    first = s
                    s -= 1
                if first is not None:
                    ns = max(0.0, first - pad)
        else:
            # No speech at all: the signals are the only context.
            last = extend(active, end)
            if last is not None:
                ne = min(float(total), last + 1 + pad, ns + max_len)
            s = int(math.floor(ns)) - 1
            first = None
            while s >= 0 and start - s <= max_back and active(s):
                first = s
                s -= 1
            if first is not None:
                ns = max(0.0, first - pad)
    return ns, ne


def events(signals,total,cfg):
    v,a,fps=signals; lo,hi=cfg['lo'],cfg['hi']; hits=[]
    if total<lo: return hits
    profile=cfg.get('event_profile','Auto')
    if profile=='Auto':
        # Percentile 90, not 75: a loud moment that fills only a fifth
        # of a long quiet video must still count as sound-led, or its
        # windows get the motion-heavy General weights and score ~30.
        motion=float(np.percentile(v,90)) if v else 0
        sound=float(np.percentile(a,90)) if a else 0
        profile='Podcast' if motion<18 and sound>=30 else 'General'
    for start in range(0,max(1,int(total-lo)+1),max(5,lo//3)):
        end=min(total,start+hi); vs=v[int(start*fps):int(end*fps)]; aa=a[start:int(end)]
        motion=float(np.percentile(vs,75)) if vs else 0; sound=float(np.percentile(aa,75)) if aa else 0
        sustained=sum(x>20 for x in vs)/max(1,len(vs))*100
        # Speech-like audio: a large share of seconds at conversation
        # level (audible, not silence and not a constant loud bed), plus
        # sudden onsets (laughter, exclamations, applause). Both are
        # cheap signals from the 1-second RMS blocks already scanned;
        # they only ever add to the motion/sound score, capped at 100.
        speech=sum(25<=x<=85 for x in aa)/max(1,len(aa))*100 if aa else 0
        bursts=sum(1 for i in range(1,len(aa)) if aa[i]-aa[i-1]>25)
        weights=(.55,.30,.15) if profile!='Podcast' else (.20,.65,.15)
        value=min(100,round(weights[0]*motion+weights[1]*sound+weights[2]*sustained+min(10,speech*.1)+min(10,bursts*2)))
        if motion<15 and sound<35: continue
        category='Actividad visual' if motion>=sound*.65 else 'Actividad sonora'
        hits.append(dict(start=float(start),end=float(end),score=value,text='',category=category,title=category+' — momento destacado',hashtags='#Actividad #Momentos #Clips',description='Señales audiovisuales detectadas; verifica el acontecimiento antes de publicar.',metrics={'Movimiento':round(motion),'Sonido':round(sound),'Actividad sostenida':round(sustained),'Densidad de voz':round(speech),'Picos de audio':bursts},visual=True))
    return hits
